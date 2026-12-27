"""End-to-end automated tests for VoxForge Studio (bone-dry booth overhaul)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from voxforge.archetypes import BUILTIN_ARCHETYPES, VoiceLibrary
from voxforge.dsp import (
    ENVIRONMENT_IDS,
    SAMPLE_RATE,
    apply_breathiness_and_whisper,
    apply_dynamics,
    apply_environment,
    apply_parametric_eq,
    apply_vocal_grit,
    shift_pitch_and_formant,
)
from voxforge.emotions import EMOTIONS, parse_script_segments, split_into_chunks
from voxforge.engines.kokoro_engine import KokoroRealtimeEngine
from voxforge.server import app

ROOT = Path(__file__).resolve().parent.parent
VOICES_BIN = ROOT / "models" / "kokoro" / "voices-v1.0.bin"
DRY_DEFAULTS = {"studio_booth", "warm_broadcast", "intimate_closeup", "vintage_1940s"}


def _make_test_tone(duration_s: float = 0.6, sr: int = SAMPLE_RATE) -> np.ndarray:
    t = np.linspace(0.0, duration_s, int(sr * duration_s), endpoint=False)
    sig = 0.35 * np.sin(2.0 * math.pi * 165.0 * t) + 0.15 * np.sin(2.0 * math.pi * 330.0 * t)
    return sig.astype(np.float32)


def test_archetype_library_integrity():
    assert len(BUILTIN_ARCHETYPES) >= 37
    data = np.load(str(VOICES_BIN))
    valid_keys = set(data.keys())
    seen_ids = set()

    for v in BUILTIN_ARCHETYPES:
        assert v.id not in seen_ids, f"Duplicate voice id: {v.id}"
        seen_ids.add(v.id)
        assert v.default_environment in DRY_DEFAULTS, (
            f"Voice {v.id} must default to dry vocal booth, got {v.default_environment}"
        )
        assert v.acoustic.grit == 0.0, f"Voice {v.id} should not inject grit/distortion"
        assert v.acoustic.breathiness == 0.0, f"Voice {v.id} should not inject noise breathiness"
        assert v.studio_prompt.strip(), f"Empty studio_prompt on {v.id}"
        assert v.persona_prompt.strip(), f"Empty persona_prompt on {v.id}"
        assert v.sample_line.strip(), f"Empty sample_line on {v.id}"
        for key, weight in v.kokoro_blend.items():
            assert key in valid_keys, f"Voice {v.id} references unknown Kokoro key '{key}'"
            assert weight > 0.0


def test_script_parser_emotions_and_cues():
    script = (
        "[menacing] Turn back now! [pause 0.5s] [sigh] "
        "[whisper] Nobody leaves the crypt alive. [laugh] "
        "[excited] Actually, wait—welcome to the party!"
    )
    segs = parse_script_segments(script, default_emotion="neutral")
    kinds = [s.kind for s in segs]
    emotions = [s.emotion for s in segs if s.kind == "speech"]
    assert "pause" in kinds
    assert "breath" in kinds
    assert "menacing" in emotions
    assert "whisper" in emotions
    assert "joyful" in emotions
    assert "excited" in emotions

    long_text = " ".join(["This is a wonderfully expressive sentence for testing chunk splitting."] * 10)
    chunks = split_into_chunks(long_text, max_chars=260)
    assert len(chunks) >= 3
    assert all(len(c) <= 260 for c in chunks)


def test_emotions_catalog_clean():
    assert len(EMOTIONS) >= 16
    for eid, emo in EMOTIONS.items():
        assert emo.grit_add == 0.0, f"Emotion {eid} should not inject distortion"
        assert emo.breathiness_add == 0.0, f"Emotion {eid} should not inject white noise"
        assert abs(emo.pitch_semitones) <= 0.65, f"Emotion {eid} pitch shift too aggressive"
        assert emo.formant_semitones == 0.0, f"Emotion {eid} should not warp formants"


def test_dsp_rack_zero_noise_and_all_environments():
    src = _make_test_tone(0.8)

    # Zero-shift is exact no-op
    same = shift_pitch_and_formant(src, SAMPLE_RATE, pitch_semitones=0.0, formant_semitones=0.0)
    assert np.array_equal(same, src)

    # Verify silence stays completely silent (NO white-noise injection!)
    silence = np.zeros(int(SAMPLE_RATE * 0.5), dtype=np.float32)
    whisp_sil = apply_breathiness_and_whisper(silence, SAMPLE_RATE, breathiness=0.8, is_whisper=True)
    assert float(np.max(np.abs(whisp_sil))) == 0.0, "Whisper filter injected noise into silence!"
    grit_sil = apply_vocal_grit(silence, SAMPLE_RATE, grit=0.8)
    assert float(np.max(np.abs(grit_sil))) == 0.0

    eq = apply_parametric_eq(src, SAMPLE_RATE, warmth_db=2.0, boxiness_cut_db=-1.8, presence_db=1.0, air_db=1.0)
    grit = apply_vocal_grit(eq, SAMPLE_RATE, grit=0.4)
    whisp = apply_breathiness_and_whisper(grit, SAMPLE_RATE, breathiness=0.5, is_whisper=True)
    dyn = apply_dynamics(whisp, SAMPLE_RATE, compression=0.4)
    assert np.all(np.isfinite(dyn))
    assert float(np.max(np.abs(dyn))) <= 0.90

    for env_id in ENVIRONMENT_IDS:
        out = apply_environment(src, SAMPLE_RATE, env_id)
        assert out.dtype == np.float32
        assert np.all(np.isfinite(out))
        assert float(np.max(np.abs(out))) <= 0.90
        assert float(np.sqrt(np.mean(out ** 2))) > 0.01, f"Environment {env_id} produced silence"


@pytest.mark.parametrize(
    "voice_id,emotion,text",
    [
        ("velvet_cinema_narrator", "neutral", "Hope is a quiet, stubborn thing that waits patiently for morning."),
        ("prime_gameshow_host", "excited", "Welcome back to the showcase! Lock in your final answer now!"),
        ("spirited_heroine", "joyful", "Look at those lanterns glowing right above the harbor!"),
        ("eerie_whisperer", "whisper", "Listen closely. The house remembers every single step."),
    ],
)
def test_kokoro_realtime_clean_synthesis(voice_id: str, emotion: str, text: str):
    lib = VoiceLibrary()
    engine = KokoroRealtimeEngine()
    voice = lib.get_voice(voice_id)
    assert voice is not None

    wav, sr, gen_s = engine.synthesize(
        text=text,
        voice=voice,
        emotion=emotion,
        emotion_intensity=0.8,
        expressiveness=0.75,
    )
    dur_s = len(wav) / sr
    rms = float(np.sqrt(np.mean(wav ** 2)))
    peak = float(np.max(np.abs(wav)))
    rtf = gen_s / dur_s

    assert sr == 24000
    assert dur_s > 1.0
    assert rms > 0.02
    assert peak <= 0.90
    assert np.all(np.isfinite(wav))
    assert rtf < 2.2, f"Unexpectedly slow RTF={rtf:.2f} for {voice_id}"


def test_fastapi_endpoints():
    client = TestClient(app)

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["voices"] >= 37

    r = client.get("/api/voices")
    assert r.status_code == 200
    assert len(r.json()) >= 37

    r = client.get("/api/environments")
    assert r.status_code == 200
    assert r.json()[0]["id"] == "studio_booth"

    create_resp = client.post(
        "/api/voices/custom",
        json={
            "name": "Pytest Forge Voice",
            "tagline": "Automated test blend",
            "kokoro_blend": {"am_michael": 0.6, "am_adam": 0.4},
            "default_environment": "studio_booth",
        },
    )
    assert create_resp.status_code == 200
    custom_id = create_resp.json()["id"]
    assert client.get(f"/api/voices/{custom_id}").status_code == 200
    assert client.delete(f"/api/voices/custom/{custom_id}").status_code == 200

    synth = client.post(
        "/api/synthesize",
        json={
            "text": "Testing bone-dry studio synthesis end to end.",
            "voice_id": "velvet_cinema_narrator",
            "emotion": "neutral",
            "engine": "realtime",
            "output_format": "wav",
        },
    )
    assert synth.status_code == 200
    body = synth.json()
    assert body["duration_s"] > 1.0
    wav_path = ROOT / body["audio_url"].lstrip("/")
    assert wav_path.exists()
    data, sr = sf.read(str(wav_path))
    assert sr == 24000 and len(data) > 24000
    wav_path.unlink(missing_ok=True)
