"""Engine 1: Clean Near-Real-Time CPU TTS using Kokoro-82M ONNX + Vocal-Booth Mastering."""

from __future__ import annotations

import gc
import threading
import time
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import numpy as np
from kokoro_onnx import Kokoro

from voxforge.dsp import (
    SAMPLE_RATE,
    apply_breathiness_and_whisper,
    apply_environment,
    apply_parametric_eq,
    apply_vocal_grit,
    crossfade_concat,
    resolve_environment,
    shift_pitch_and_formant,
    synthesize_breath_sound,
)
from voxforge.emotions import get_emotion, parse_script_segments
from voxforge.engines.base import TTSEngine
from voxforge.models import AcousticProfile, EngineStatus, VoiceArchetype

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "kokoro" / "kokoro-v1.0.onnx"
DEFAULT_VOICES_PATH = PROJECT_ROOT / "models" / "kokoro" / "voices-v1.0.bin"


class KokoroRealtimeEngine(TTSEngine):
    id = "realtime"
    label = "Realtime (Kokoro-ONNX 82M)"

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        voices_path: Path = DEFAULT_VOICES_PATH,
    ) -> None:
        self.model_path = model_path
        self.voices_path = voices_path
        self._kokoro: Optional[Kokoro] = None
        self._lock = threading.Lock()
        self._voice_cache: Dict[str, np.ndarray] = {}
        self._last_rtf: Optional[float] = None

    def is_available(self) -> bool:
        return self.model_path.exists() and self.voices_path.exists()

    def load(self) -> None:
        with self._lock:
            if self._kokoro is not None:
                return
            if not self.is_available():
                raise FileNotFoundError(
                    f"Kokoro model files not found at {self.model_path} and {self.voices_path}"
                )
            self._kokoro = Kokoro(str(self.model_path), str(self.voices_path))

    def unload(self) -> None:
        with self._lock:
            self._kokoro = None
            self._voice_cache.clear()
        gc.collect()

    def available_base_voices(self) -> List[str]:
        if not self.voices_path.exists():
            return []
        data = np.load(str(self.voices_path))
        return sorted(list(data.keys()))

    def status(self) -> EngineStatus:
        return EngineStatus(
            id=self.id,
            label=self.label,
            available=self.is_available(),
            loaded=self._kokoro is not None,
            description="Ultra-clean 82M ONNX engine running faster than real-time on CPU with 54 blendable style vectors & bone-dry studio vocal-booth mastering.",
            device="cpu (onnxruntime)",
            install_hint=None if self.is_available() else "Download kokoro-v1.0.onnx and voices-v1.0.bin into models/kokoro/",
            last_rtf=self._last_rtf,
        )

    def build_style_vector(
        self,
        blend: Dict[str, float],
        stability: float = 0.75,
        segment_seed: int = 0,
        soft_whisper_mix: float = 0.0,
    ) -> np.ndarray:
        self.load()
        assert self._kokoro is not None

        items = [(k, float(w)) for k, w in blend.items() if abs(float(w)) > 1e-4]
        if not items:
            items = [("am_michael", 1.0)]

        pos_sum = sum(abs(w) for _, w in items) or 1.0
        combined: Optional[np.ndarray] = None

        for key, weight in items:
            if key not in self._voice_cache:
                self._voice_cache[key] = np.asarray(
                    self._kokoro.get_voice_style(key), dtype=np.float32
                )
            vec = self._voice_cache[key]
            scaled = vec * (weight / pos_sum)
            combined = scaled if combined is None else (combined + scaled)

        assert combined is not None
        out = np.asarray(combined, dtype=np.float32)

        # For [whisper], softly blend toward Kokoro's natively soft voice (`af_nicole`)
        # instead of injecting static white noise.
        if soft_whisper_mix > 0.01:
            if "af_nicole" not in self._voice_cache:
                self._voice_cache["af_nicole"] = np.asarray(
                    self._kokoro.get_voice_style("af_nicole"), dtype=np.float32
                )
            m = min(0.42, float(soft_whisper_mix))
            out = out * (1.0 - m) + self._voice_cache["af_nicole"] * m

        # Keep jitter ultra-subtle to avoid unnatural artifacts
        variance = max(0.0, 1.0 - float(stability))
        if variance > 0.15:
            rng = np.random.default_rng(1000 + segment_seed)
            std = float(np.std(out)) + 1e-6
            jitter = rng.normal(0.0, std * variance * 0.025, size=out.shape).astype(np.float32)
            out = out + jitter

        return np.asarray(out, dtype=np.float32)

    def _compute_segment_params(
        self,
        base: AcousticProfile,
        emotion_id: str,
        emotion_intensity: float,
        expressiveness: float,
        speed_override: Optional[float],
        pitch_offset: float,
        formant_offset: float,
        enhanced_mastering: bool,
    ) -> Dict[str, float]:
        emo = get_emotion(emotion_id)
        ei = max(0.0, min(1.0, emotion_intensity))
        ex = max(0.0, min(1.0, expressiveness))
        scale = ei * (0.6 + 0.5 * ex)

        base_speed = speed_override if speed_override is not None else base.speed
        speed = base_speed * (1.0 + (emo.speed_mult - 1.0) * scale)
        speed = max(0.68, min(1.45, speed))

        # Keep automatic pitch/formant shifts ultra-clean to preserve natural vocal harmonics
        pitch = base.pitch_semitones + pitch_offset + max(-0.6, min(0.6, emo.pitch_semitones * scale))
        formant = base.formant_semitones + formant_offset
        pitch = max(-7.0, min(7.0, pitch))
        formant = max(-4.5, min(4.5, formant))

        warmth = max(-6.0, min(6.0, base.warmth_db + emo.warmth_db * ei))
        presence = max(-6.0, min(6.0, base.presence_db + emo.presence_db * ei))
        air = max(-6.0, min(6.0, base.air_db + emo.air_db * ei))
        if enhanced_mastering:
            presence = min(6.0, presence + 0.4)
            air = min(6.0, air + 0.5)

        return {
            "speed": speed,
            "pitch": pitch,
            "formant": formant,
            "warmth": warmth,
            "presence": presence,
            "air": air,
            "grit": max(0.0, min(1.0, base.grit)),
            "breathiness": max(0.0, min(1.0, base.breathiness)),
            "pause_scale": 1.0 + (emo.pause_scale - 1.0) * ei,
            "gain_db": emo.gain_db * ei,
            "is_whisper": 1.0 if (emo.is_whisper and ei >= 0.25) else 0.0,
            "whisper_mix": (0.40 * ei) if emo.is_whisper else 0.0,
        }

    def _process_segment_audio(
        self,
        raw: np.ndarray,
        sr: int,
        params: Dict[str, float],
    ) -> np.ndarray:
        wav = np.asarray(raw, dtype=np.float32)
        wav = shift_pitch_and_formant(wav, sr, params["pitch"], params["formant"])
        # Subtle per-segment voicing EQ only; final dynamics & booth polish happen once across the full take
        wav = apply_parametric_eq(wav, sr, params["warmth"], params["presence"], params["air"])
        wav = apply_vocal_grit(wav, sr, params["grit"])
        wav = apply_breathiness_and_whisper(
            wav, sr, params["breathiness"], is_whisper=bool(params["is_whisper"] > 0.5)
        )
        if abs(params["gain_db"]) > 0.05:
            gain = 10.0 ** (params["gain_db"] / 20.0)
            wav = (wav * gain).astype(np.float32)
        return wav

    def synthesize(
        self,
        text: str,
        voice: VoiceArchetype,
        emotion: str = "neutral",
        emotion_intensity: float = 0.75,
        expressiveness: float = 0.65,
        stability: float = 0.75,
        speed_override: Optional[float] = None,
        pitch_offset: float = 0.0,
        formant_offset: float = 0.0,
        environment: Optional[str] = None,
        acoustic_override: Optional[AcousticProfile] = None,
        enhanced_mastering: bool = False,
    ) -> Tuple[np.ndarray, int, float]:
        t0 = time.perf_counter()
        self.load()
        assert self._kokoro is not None

        acoustic = acoustic_override or voice.acoustic
        env = resolve_environment(environment or voice.default_environment)
        segments = parse_script_segments(text, default_emotion=emotion)
        rendered: List[np.ndarray] = []

        for idx, seg in enumerate(segments):
            if seg.kind == "pause":
                params = self._compute_segment_params(
                    acoustic, seg.emotion, emotion_intensity, expressiveness,
                    speed_override, pitch_offset, formant_offset, enhanced_mastering,
                )
                dur = max(0.08, seg.pause_s * params["pause_scale"])
                rendered.append(np.zeros(int(SAMPLE_RATE * dur), dtype=np.float32))
                continue

            if seg.kind == "breath":
                rendered.append(synthesize_breath_sound(SAMPLE_RATE, seg.pause_s, style=seg.breath_style))
                continue

            params = self._compute_segment_params(
                acoustic, seg.emotion, emotion_intensity, expressiveness,
                speed_override, pitch_offset, formant_offset, enhanced_mastering,
            )
            style = self.build_style_vector(
                voice.kokoro_blend,
                stability=stability,
                segment_seed=idx,
                soft_whisper_mix=params["whisper_mix"],
            )
            with self._lock:
                raw_wav, sr = self._kokoro.create(
                    seg.text,
                    voice=style,
                    speed=float(params["speed"]),
                    lang=voice.lang,
                )
            processed = self._process_segment_audio(raw_wav, sr, params)
            rendered.append(processed)

            if idx < len(segments) - 1 and segments[idx + 1].kind == "speech":
                gap_s = max(0.10, min(0.55, 0.20 * params["pause_scale"]))
                rendered.append(np.zeros(int(sr * gap_s), dtype=np.float32))

        full = crossfade_concat(rendered, SAMPLE_RATE, fade_ms=10.0)
        mastered = apply_environment(full, SAMPLE_RATE, env)
        gen_s = time.perf_counter() - t0
        dur_s = max(0.01, len(mastered) / SAMPLE_RATE)
        self._last_rtf = round(gen_s / dur_s, 3)
        return mastered, SAMPLE_RATE, gen_s

    def synthesize_stream(
        self,
        text: str,
        voice: VoiceArchetype,
        emotion: str = "neutral",
        emotion_intensity: float = 0.75,
        expressiveness: float = 0.65,
        stability: float = 0.75,
        speed_override: Optional[float] = None,
        pitch_offset: float = 0.0,
        formant_offset: float = 0.0,
        environment: Optional[str] = None,
        acoustic_override: Optional[AcousticProfile] = None,
    ) -> Iterator[Tuple[np.ndarray, int, str]]:
        self.load()
        assert self._kokoro is not None

        acoustic = acoustic_override or voice.acoustic
        env = resolve_environment(environment or voice.default_environment)
        segments = parse_script_segments(text, default_emotion=emotion)

        for idx, seg in enumerate(segments):
            if seg.kind == "pause":
                params = self._compute_segment_params(
                    acoustic, seg.emotion, emotion_intensity, expressiveness,
                    speed_override, pitch_offset, formant_offset, False,
                )
                yield np.zeros(int(SAMPLE_RATE * seg.pause_s * params["pause_scale"]), dtype=np.float32), SAMPLE_RATE, "pause"
                continue
            if seg.kind == "breath":
                yield synthesize_breath_sound(SAMPLE_RATE, seg.pause_s, style=seg.breath_style), SAMPLE_RATE, seg.breath_style
                continue

            params = self._compute_segment_params(
                acoustic, seg.emotion, emotion_intensity, expressiveness,
                speed_override, pitch_offset, formant_offset, False,
            )
            style = self.build_style_vector(
                voice.kokoro_blend,
                stability=stability,
                segment_seed=idx,
                soft_whisper_mix=params["whisper_mix"],
            )
            with self._lock:
                raw_wav, sr = self._kokoro.create(
                    seg.text, voice=style, speed=float(params["speed"]), lang=voice.lang
                )
            processed = self._process_segment_audio(raw_wav, sr, params)
            chunk_env = env if env in ("studio_booth", "warm_broadcast", "intimate_closeup", "tactical_radio", "vintage_1940s") else "studio_booth"
            mastered = apply_environment(processed, sr, chunk_env)
            yield mastered, sr, seg.emotion
