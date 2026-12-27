"""FastAPI backend serving VoxForge Studio REST API, streaming TTS, and Web UI."""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque, Dict, Iterator, List, Optional

import numpy as np
import psutil
import soundfile as sf
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from voxforge import __version__
from voxforge.archetypes import VERIFIED_ENGLISH_BASE_VOICES, VoiceLibrary
from voxforge.chat_engine import CharacterChatEngine
from voxforge.dsp import (
    ENVIRONMENTS,
    SAMPLE_RATE,
    apply_environment,
    compute_audio_quality_metrics,
    compute_waveform_peaks,
    crossfade_concat,
    export_audio,
    resolve_environment,
)
from voxforge.emotions import list_emotions
from voxforge.engines.manager import EngineManager
from voxforge.game_bridge import GameBridge
from voxforge.models import (
    ChatRequest,
    ChatResponse,
    CustomVoiceCreate,
    GameNpcReplyRequest,
    GameSpeakRequest,
    SceneRequest,
    SynthesisRequest,
    SynthesisResult,
    VoiceArchetype,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
TAKES_DIR = OUTPUTS_DIR / "takes"
SAMPLES_DIR = OUTPUTS_DIR / "samples"

TAKES_DIR.mkdir(parents=True, exist_ok=True)
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="VoxForge Studio", version=__version__)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-VoxForge-Cache", "X-VoxForge-Duration", "X-VoxForge-RTF", "X-VoxForge-Voice"],
)

library = VoiceLibrary()
engines = EngineManager()
chat_engine = CharacterChatEngine()
game_bridge = GameBridge()
history: Deque[SynthesisResult] = deque(maxlen=40)


def _ram_mb() -> float:
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 1)


def _resolve_voice(req: SynthesisRequest) -> VoiceArchetype:
    base = library.get_voice(req.voice_id)
    if base is None:
        if req.custom_blend:
            base = library.list_voices()[0]
        else:
            raise HTTPException(status_code=404, detail=f"Voice '{req.voice_id}' not found.")

    if req.custom_blend or req.custom_acoustic or req.custom_studio_prompt or req.custom_lang:
        return base.model_copy(
            update={
                "kokoro_blend": req.custom_blend or base.kokoro_blend,
                "acoustic": req.custom_acoustic or base.acoustic,
                "studio_prompt": req.custom_studio_prompt or base.studio_prompt,
                "lang": req.custom_lang or base.lang,
            }
        )
    return base


def _run_synthesis(req: SynthesisRequest) -> SynthesisResult:
    voice = _resolve_voice(req)
    env = req.environment or voice.default_environment

    wav, sr, gen_s, engine_used, fallback_note = engines.synthesize(
        mode=req.engine,
        text=req.text,
        voice=voice,
        emotion=req.emotion,
        emotion_intensity=req.emotion_intensity,
        expressiveness=req.expressiveness,
        stability=req.stability,
        speed_override=req.speed_override,
        pitch_offset=req.pitch_offset,
        formant_offset=req.formant_offset,
        environment=env,
    )

    take_id = uuid.uuid4().hex[:10]
    ext = req.output_format if req.output_format in ("wav", "mp3") else "wav"
    filename = f"{voice.id}_{req.emotion}_{take_id}.{ext}"
    out_path = TAKES_DIR / filename
    export_audio(wav, sr, out_path, fmt=ext)

    dur_s = round(max(0.01, len(wav) / sr), 3)
    gen_r = round(gen_s, 3)
    rtf = round(gen_s / max(0.01, dur_s), 3)
    metrics = compute_audio_quality_metrics(wav, sr)
    preview = req.text.strip().replace("\n", " ")
    if len(preview) > 96:
        preview = preview[:93] + "..."

    result = SynthesisResult(
        id=take_id,
        audio_url=f"/outputs/takes/{filename}",
        filename=filename,
        format=ext,
        voice_id=voice.id,
        voice_name=voice.name,
        emotion=req.emotion,
        environment=env,
        engine_used=engine_used,
        fallback_note=fallback_note,
        sample_rate=sr,
        duration_s=dur_s,
        generation_s=gen_r,
        rtf=rtf,
        ram_mb=_ram_mb(),
        snr_db=float(metrics["snr_db"]),
        noise_floor_db=float(metrics["nf_db"]),
        crest_db=float(metrics["crest_db"]),
        clipped=int(metrics["clipped"]),
        peaks=compute_waveform_peaks(wav, num_bars=96),
        created_at=datetime.now(timezone.utc).isoformat(),
        text_preview=preview,
    )
    history.appendleft(result)
    return result


# ------------------------------------------------------------------
# REST API
# ------------------------------------------------------------------

@app.get("/api/health")
def api_health() -> Dict[str, object]:
    return {
        "status": "ok",
        "version": __version__,
        "voices": library.count(),
        "ram_mb": _ram_mb(),
    }


@app.get("/api/status")
def api_status() -> Dict[str, object]:
    return {
        "version": __version__,
        "voices_count": library.count(),
        "ram_mb": _ram_mb(),
        "engines": [e.model_dump() for e in engines.statuses()],
        "ollama": chat_engine.check_ollama(),
    }


@app.get("/api/voices")
def api_list_voices(
    category: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
) -> List[VoiceArchetype]:
    return library.list_voices(category=category, query=q)


@app.get("/api/voices/{voice_id}")
def api_get_voice(voice_id: str) -> VoiceArchetype:
    v = library.get_voice(voice_id)
    if not v:
        raise HTTPException(status_code=404, detail=f"Voice '{voice_id}' not found.")
    return v


@app.post("/api/voices/custom", response_model=VoiceArchetype)
def api_create_custom_voice(req: CustomVoiceCreate) -> VoiceArchetype:
    valid_keys = set(engines.realtime.available_base_voices())
    if valid_keys:
        bad = [k for k in req.kokoro_blend if k not in valid_keys]
        if bad:
            raise HTTPException(status_code=400, detail=f"Unknown base voice keys: {bad}")
    return library.save_custom_voice(req)


@app.delete("/api/voices/custom/{voice_id}")
def api_delete_custom_voice(voice_id: str) -> Dict[str, object]:
    deleted = library.delete_custom_voice(voice_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Custom voice '{voice_id}' not found.")
    return {"deleted": True, "id": voice_id}


@app.get("/api/base-voices")
def api_base_voices() -> Dict[str, object]:
    all_keys = engines.realtime.available_base_voices()
    english_ids = {v["id"] for v in VERIFIED_ENGLISH_BASE_VOICES}
    extras = [
        {"id": k, "label": f"{k} (Multilingual Blend)", "lang": "en-us", "gender": "unknown"}
        for k in all_keys
        if k not in english_ids
    ]
    return {"english": VERIFIED_ENGLISH_BASE_VOICES, "multilingual": extras, "all": all_keys}


@app.get("/api/emotions")
def api_emotions():
    return list_emotions()


@app.get("/api/environments")
def api_environments():
    return ENVIRONMENTS


@app.post("/api/synthesize", response_model=SynthesisResult)
def api_synthesize(req: SynthesisRequest) -> SynthesisResult:
    try:
        return _run_synthesis(req)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/synthesize/stream")
def api_synthesize_stream(req: SynthesisRequest) -> StreamingResponse:
    """Server-Sent Events streaming WAV chunks sentence-by-sentence for low latency."""
    voice = _resolve_voice(req)
    env = req.environment or voice.default_environment

    def event_gen() -> Iterator[str]:
        idx = 0
        for chunk_wav, sr, label in engines.synthesize_stream(
            text=req.text,
            voice=voice,
            emotion=req.emotion,
            emotion_intensity=req.emotion_intensity,
            expressiveness=req.expressiveness,
            stability=req.stability,
            speed_override=req.speed_override,
            pitch_offset=req.pitch_offset,
            formant_offset=req.formant_offset,
            environment=env,
        ):
            buf = io.BytesIO()
            sf.write(buf, chunk_wav, sr, format="WAV", subtype="PCM_16")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            payload = {
                "index": idx,
                "label": label,
                "sample_rate": sr,
                "duration_s": round(len(chunk_wav) / sr, 3),
                "wav_b64": b64,
            }
            yield f"data: {json.dumps(payload)}\n\n"
            idx += 1
        yield f"data: {json.dumps({'done': True, 'chunks': idx})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.get("/api/history", response_model=List[SynthesisResult])
def api_history() -> List[SynthesisResult]:
    return list(history)


@app.post("/api/engines/studio/unload")
def api_unload_studio() -> Dict[str, object]:
    engines.unload_studio()
    return {"unloaded": True, "ram_mb": _ram_mb()}


@app.get("/api/samples")
def api_samples() -> List[Dict[str, object]]:
    items: List[Dict[str, object]] = []
    for p in sorted(SAMPLES_DIR.glob("*.wav")):
        items.append({
            "filename": p.name,
            "url": f"/outputs/samples/{p.name}",
            "engine": "studio_hq" if p.name.startswith("hq_") else "realtime",
            "size_kb": round(p.stat().st_size / 1024.0, 1),
        })
    return items


@app.post("/api/scene", response_model=SynthesisResult)
def api_scene(req: SceneRequest) -> SynthesisResult:
    """Render a multi-speaker cutscene or dialogue stitched cleanly in a shared studio booth."""
    env = resolve_environment(req.environment or "studio_booth")
    chunks: List[np.ndarray] = []
    total_gen_s = 0.0
    out_sr = SAMPLE_RATE
    engine_used = req.engine
    fallback_note: Optional[str] = None
    names: List[str] = []

    for idx, line in enumerate(req.lines):
        voice = library.get_voice(line.voice_id)
        if not voice:
            raise HTTPException(status_code=404, detail=f"Voice '{line.voice_id}' not found.")
        if voice.name not in names:
            names.append(voice.name)

        wav, sr, gen_s, used, note = engines.synthesize(
            mode=req.engine,
            text=line.text,
            voice=voice,
            emotion=line.emotion,
            emotion_intensity=req.emotion_intensity,
            expressiveness=0.75,
            stability=0.75,
            environment="studio_booth",  # Render lines dry, then master unified scene once
        )
        out_sr = sr
        total_gen_s += gen_s
        engine_used = used
        if note:
            fallback_note = note
        chunks.append(wav)
        if idx < len(req.lines) - 1 and line.pause_after_s > 0.01:
            chunks.append(np.zeros(int(out_sr * line.pause_after_s), dtype=np.float32))

    stitched = crossfade_concat(chunks, out_sr, fade_ms=10.0)
    mastered = apply_environment(stitched, out_sr, env)

    scene_id = uuid.uuid4().hex[:10]
    ext = req.output_format if req.output_format in ("wav", "mp3") else "wav"
    filename = f"scene_{len(req.lines)}lines_{scene_id}.{ext}"
    out_path = TAKES_DIR / filename
    export_audio(mastered, out_sr, out_path, fmt=ext)

    dur_s = round(max(0.01, len(mastered) / out_sr), 3)
    metrics = compute_audio_quality_metrics(mastered, out_sr)
    summary = f"Scene ({len(req.lines)} lines): " + ", ".join(names[:3])
    if len(names) > 3:
        summary += f" +{len(names) - 3}"

    result = SynthesisResult(
        id=scene_id,
        audio_url=f"/outputs/takes/{filename}",
        filename=filename,
        format=ext,
        voice_id="scene",
        voice_name=f"Multi-Speaker Scene ({len(names)} cast)",
        emotion="mixed",
        environment=env,
        engine_used=engine_used,
        fallback_note=fallback_note,
        sample_rate=out_sr,
        duration_s=dur_s,
        generation_s=round(total_gen_s, 3),
        rtf=round(total_gen_s / max(0.01, dur_s), 3),
        ram_mb=_ram_mb(),
        snr_db=float(metrics["snr_db"]),
        noise_floor_db=float(metrics["nf_db"]),
        crest_db=float(metrics["crest_db"]),
        clipped=int(metrics["clipped"]),
        peaks=compute_waveform_peaks(mastered, num_bars=96),
        created_at=datetime.now(timezone.utc).isoformat(),
        text_preview=summary,
    )
    history.appendleft(result)
    return result


@app.post("/api/chat", response_model=ChatResponse)
def api_chat(req: ChatRequest) -> ChatResponse:
    voice = library.get_voice(req.voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail=f"Voice '{req.voice_id}' not found.")

    reply_text, display_text, detected_emotion, backend, model_used, hint = chat_engine.respond(
        user_message=req.message,
        voice=voice,
        session_id=req.session_id,
        ollama_model=req.ollama_model,
    )

    synth_result: Optional[SynthesisResult] = None
    if req.speak:
        synth_req = SynthesisRequest(
            text=reply_text,
            voice_id=voice.id,
            emotion=detected_emotion,
            emotion_intensity=req.emotion_intensity,
            expressiveness=0.75,
            stability=0.70,
            environment=req.environment or voice.default_environment,
            engine=req.engine,
            output_format="wav",
        )
        synth_result = _run_synthesis(synth_req)

    return ChatResponse(
        session_id=req.session_id,
        voice_id=voice.id,
        voice_name=voice.name,
        reply_text=reply_text,
        display_text=display_text,
        detected_emotion=detected_emotion,
        llm_backend=backend,
        model_used=model_used,
        ollama_hint=hint,
        synthesis=synth_result,
    )


@app.post("/api/chat/clear")
def api_chat_clear(session_id: str = "default") -> Dict[str, object]:
    chat_engine.clear_session(session_id)
    return {"cleared": True, "session_id": session_id}


# ------------------------------------------------------------------
# Live Dynamic Game Bridge (Tony Squawk & any browser/engine game)
# ------------------------------------------------------------------

@app.get("/api/game/cast")
def api_game_cast() -> Dict[str, object]:
    cast = game_bridge.list_cast(library)
    return {
        "cast_count": len(cast),
        "aliases": game_bridge.aliases,
        "cast": cast,
    }


@app.post("/api/game/speak")
def api_game_speak(req: GameSpeakRequest) -> Response:
    """Return raw binary WAV or MP3 bytes directly for Web Audio decodeAudioData()."""
    resolved = game_bridge.resolve_speaker(
        req.speaker,
        library,
        emotion_override=req.emotion,
        environment_override=req.environment,
    )
    if not resolved:
        raise HTTPException(status_code=404, detail=f"Unknown game speaker or voice '{req.speaker}'.")

    fmt = req.output_format if req.output_format in ("wav", "mp3") else "wav"
    media = "audio/mpeg" if fmt == "mp3" else "audio/wav"
    cache_key = game_bridge.make_cache_key(
        resolved.speaker_key,
        req.text,
        resolved.emotion,
        req.emotion_intensity,
        req.engine,
        resolved.environment,
        fmt,
    )

    if req.use_cache:
        hit = game_bridge.cache_get(cache_key, fmt)
        if hit is not None:
            data, dur_s, rtf, vname = hit
            return Response(
                content=data,
                media_type=media,
                headers={
                    "X-VoxForge-Cache": "HIT",
                    "X-VoxForge-Duration": f"{dur_s:.3f}",
                    "X-VoxForge-RTF": f"{rtf:.3f}",
                    "X-VoxForge-Voice": vname,
                },
            )

    wav, sr, gen_s, _used, _note = engines.synthesize(
        mode=req.engine,
        text=req.text,
        voice=resolved.voice,
        emotion=resolved.emotion,
        emotion_intensity=req.emotion_intensity,
        expressiveness=req.expressiveness,
        stability=req.stability,
        environment=resolved.environment,
    )
    dur_s = round(max(0.01, len(wav) / sr), 3)
    rtf = round(gen_s / max(0.01, dur_s), 3)

    if fmt == "wav":
        buf = io.BytesIO()
        sf.write(buf, wav, sr, format="WAV", subtype="PCM_16")
        audio_bytes = buf.getvalue()
    else:
        with tempfile.TemporaryDirectory(prefix="voxforge_g_") as tmpdir:
            out_p = Path(tmpdir) / "line.mp3"
            export_audio(wav, sr, out_p, fmt="mp3")
            audio_bytes = out_p.read_bytes()

    if req.use_cache:
        game_bridge.cache_put(cache_key, fmt, audio_bytes, dur_s, rtf, resolved.voice.name)

    return Response(
        content=audio_bytes,
        media_type=media,
        headers={
            "X-VoxForge-Cache": "MISS",
            "X-VoxForge-Duration": f"{dur_s:.3f}",
            "X-VoxForge-RTF": f"{rtf:.3f}",
            "X-VoxForge-Voice": resolved.voice.name,
        },
    )


@app.post("/api/game/npc-reply")
def api_game_npc_reply(req: GameNpcReplyRequest) -> Dict[str, object]:
    """Live dynamic NPC brain + instant voiced response with optional game world context."""
    resolved = game_bridge.resolve_speaker(req.speaker, library)
    if not resolved:
        raise HTTPException(status_code=404, detail=f"Unknown game speaker or voice '{req.speaker}'.")

    voice = resolved.voice
    if req.context:
        ctx_text = ", ".join(f"{k}={v}" for k, v in req.context.items())
        voice = voice.model_copy(
            update={"persona_prompt": f"{voice.persona_prompt} Current game state: {ctx_text}."}
        )

    reply_text, display_text, detected_emotion, backend, model_used, hint = chat_engine.respond(
        user_message=req.message,
        voice=voice,
        session_id=f"{req.session_id}::{resolved.speaker_key}",
        ollama_model=req.ollama_model,
    )

    audio_b64: Optional[str] = None
    dur_s = 0.0
    if req.speak:
        wav, sr, _gen_s, _used, _note = engines.synthesize(
            mode=req.engine,
            text=reply_text,
            voice=voice,
            emotion=detected_emotion,
            emotion_intensity=req.emotion_intensity,
            expressiveness=0.75,
            stability=0.75,
            environment=resolved.environment,
        )
        dur_s = round(max(0.01, len(wav) / sr), 3)
        buf = io.BytesIO()
        sf.write(buf, wav, sr, format="WAV", subtype="PCM_16")
        audio_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    return {
        "speaker": resolved.speaker_key,
        "voice_name": voice.name,
        "reply_text": reply_text,
        "display_text": display_text,
        "detected_emotion": detected_emotion,
        "llm_backend": backend,
        "model_used": model_used,
        "ollama_hint": hint,
        "duration_s": dur_s,
        "audio_b64": audio_b64,
    }


# Static mounts
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))
