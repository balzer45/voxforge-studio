"""Automated tests for Tony Squawk live dynamic NPC game bridge."""

from __future__ import annotations

import base64
import io
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from voxforge.dsp import ENVIRONMENT_IDS, compute_audio_quality_metrics
from voxforge.game_bridge import GameBridge
from voxforge.server import app, library

ROOT = Path(__file__).resolve().parent.parent
VOICES_BIN = ROOT / "models" / "kokoro" / "voices-v1.0.bin"

EXPECTED_CORE_KEYS = {
    "nana", "pickles", "al", "greg", "joan", "duke", "contessa", "phoenix",
    "rita", "homer", "owl", "lou", "mae", "chick", "narrator", "gill",
    "p1", "p2", "p3", "p4",
    "x-percival", "x-coral", "x-mire", "x-clementine", "x-solstice", "x-doug",
    "x-velma", "x-dibbs", "x-bolt", "x-gale", "x-chickling", "x-marge",
    "x-rigby", "x-dolores", "x-ilse", "x-olaf", "x-pim", "x-axle",
    "x-lorraine", "x-ninety", "x-dusty", "x-rivet", "x-coot", "x-gunther",
    "x-tweet", "x-ned", "x-trixie volt", "x-smokey", "x-bess",
    "x-rex", "x-pip2",
    "x-mortimer", "x-velvet", "x-pep", "x-ember", "x-lush", "x-silk",
    "x-index", "x-creak", "x-sugar", "x-ode", "x-slate", "x-wayward",
    "x-crumple", "x-quill", "x-baroness", "x-tuck",
    "x-mitzi",
    "x-wrench", "x-tower", "x-scoop", "x-gavel", "x-ada", "x-bea",
    "x-cleo", "x-abe", "x-buck", "x-cyrus",
    "x-hank", "x-birdie", "x-roz", "x-duke", "x-horn",
    "x-static", "x-moth", "n0", "n1", "n2", "n3", "n4", "n5", "n6", "n7",
    "x-santa", "b-host", "b-side", "s0", "s1", "s2", "s3",
}


def test_tony_squawk_cast_map_complete_and_valid():
    bridge = GameBridge()
    missing = EXPECTED_CORE_KEYS - set(bridge.cast.keys())
    assert not missing, f"Missing Tony Squawk cast keys: {sorted(missing)}"

    valid_keys = set(np.load(str(VOICES_BIN)).keys())
    for key in sorted(EXPECTED_CORE_KEYS | {"tony", "radio", "wayward", "crumple"}):
        res = bridge.resolve_speaker(key, library)
        assert res is not None, f"Failed to resolve speaker '{key}'"
        assert res.environment in ENVIRONMENT_IDS
        for k, w in res.voice.kokoro_blend.items():
            assert k in valid_keys, f"Speaker '{key}' uses invalid Kokoro key '{k}'"
            assert w > 0.0


def test_game_speak_binary_and_cache_and_npc_reply():
    client = TestClient(app)

    cast_resp = client.get("/api/game/cast")
    assert cast_resp.status_code == 200
    assert cast_resp.json()["cast_count"] >= 100

    # Test several contrasting Tony Squawk characters + alias ('tony' -> 'al')
    for spk, line in [
        ("greg", "I have been champion of this pond for thirty-one years."),
        ("pickles", "I drew us on it! In case."),
        ("x-rex", "For fifty thousand points, lock in your answer!"),
        ("nana", "There you are. Eat something. Champions eat."),
        ("tony", "Tie your laces, kid."),
    ]:
        r1 = client.post(
            "/api/game/speak",
            json={"speaker": spk, "text": line, "engine": "realtime", "output_format": "wav", "use_cache": True},
        )
        assert r1.status_code == 200, f"Failed for {spk}: {r1.text}"
        assert r1.headers["content-type"].startswith("audio/wav")
        wav, sr = sf.read(io.BytesIO(r1.content), dtype="float32")
        assert sr == 24000 and len(wav) > 12000
        m = compute_audio_quality_metrics(wav, sr)
        assert m["clipped"] == 0, f"Clipping on {spk}"
        assert m["snr_db"] >= 36.0, f"Low SNR on {spk}: {m['snr_db']}"

    # Verify cache HIT on repeated identical call
    payload = {"speaker": "narrator", "text": "Hope is a quiet pond at dawn.", "engine": "realtime", "output_format": "wav"}
    a = client.post("/api/game/speak", json=payload)
    b = client.post("/api/game/speak", json=payload)
    assert a.status_code == 200 and b.status_code == 200
    assert b.headers.get("x-voxforge-cache") == "HIT"
    assert a.content == b.content

    # Verify live NPC reply endpoint returns decodable inline WAV
    npc = client.post(
        "/api/game/npc-reply",
        json={
            "speaker": "pickles",
            "message": "Hello Pickles! Ready to race?",
            "context": {"place": "Pond", "player_name": "Coral"},
            "engine": "realtime",
            "speak": True,
        },
    )
    assert npc.status_code == 200
    nb = npc.json()
    assert nb["speaker"] == "pickles"
    assert nb["display_text"]
    assert nb["audio_b64"]
    raw_wav = base64.b64decode(nb["audio_b64"])
    nw, nsr = sf.read(io.BytesIO(raw_wav), dtype="float32")
    assert nsr == 24000 and len(nw) > 12000
