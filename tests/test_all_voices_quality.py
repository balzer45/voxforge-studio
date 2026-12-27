"""Exhaustive broadcast cleanliness verification across ALL 37 built-in voices + Scene API."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from voxforge.archetypes import BUILTIN_ARCHETYPES
from voxforge.dsp import compute_audio_quality_metrics
from voxforge.engines.kokoro_engine import KokoroRealtimeEngine
from voxforge.server import app

ROOT = Path(__file__).resolve().parent.parent


def test_all_37_voices_broadcast_clean():
    """Every single built-in archetype must synthesize cleanly with zero clipping and high SNR."""
    engine = KokoroRealtimeEngine()
    engine.load()
    failures = []

    for voice in BUILTIN_ARCHETYPES:
        wav, sr, gen_s = engine.synthesize(
            text=voice.sample_line,
            voice=voice,
            emotion="neutral",
            emotion_intensity=0.75,
            expressiveness=0.70,
            environment=voice.default_environment,
        )
        m = compute_audio_quality_metrics(wav, sr)
        issues = []
        if not np.all(np.isfinite(wav)):
            issues.append("non-finite")
        if m["dur"] <= 1.2:
            issues.append(f"short dur={m['dur']}")
        if m["clipped"] > 0:
            issues.append(f"clipped={m['clipped']}")
        if m["peak"] > 0.90:
            issues.append(f"peak={m['peak']}")
        if m["snr_db"] < 36.0:
            issues.append(f"low snr={m['snr_db']}dB")
        if m["nf_db"] > -52.0:
            issues.append(f"high floor={m['nf_db']}dB")
        if issues:
            failures.append(f"{voice.id}: {', '.join(issues)}")

    assert not failures, "Voices failed broadcast cleanliness audit:\n" + "\n".join(failures)


def test_scene_dialogue_endpoint():
    client = TestClient(app)
    resp = client.post(
        "/api/scene",
        json={
            "lines": [
                {"voice_id": "velvet_cinema_narrator", "emotion": "neutral", "text": "Two strangers met at dusk.", "pause_after_s": 0.3},
                {"voice_id": "spirited_heroine", "emotion": "joyful", "text": "The harbor lights are glowing!", "pause_after_s": 0.25},
                {"voice_id": "mythic_war_god", "emotion": "commanding", "text": "Stay ready.", "pause_after_s": 0.0},
            ],
            "engine": "realtime",
            "environment": "studio_booth",
            "output_format": "wav",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["duration_s"] > 3.0
    assert body["clipped"] == 0
    assert body["snr_db"] >= 38.0
    wav_path = ROOT / body["audio_url"].lstrip("/")
    assert wav_path.exists()
    data, sr = sf.read(str(wav_path))
    assert sr == 24000 and len(data) > 72000
    wav_path.unlink(missing_ok=True)
