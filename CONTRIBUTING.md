# Contributing to VoxForge Studio

Thanks for helping improve **VoxForge Studio**! Everything here is 100% free, local, and Apache 2.0 licensed.

> **Ethics Rule:** Contributions must **never** include real-actor biometric voice clones, copyrighted voice samples, or scripts intended to impersonate specific living performers. All archetypes are original acoustic designs.

---

## Local Development Setup

```bash
git clone https://github.com/balzer45/voxforge-studio.git voxforge-studio
cd voxforge-studio
./scripts/install.sh                  # Installs Python 3.12 venv + Kokoro-82M ONNX
# Optional: ./scripts/install.sh --with-studio-hq   # Adds Qwen3-TTS 1.7B VoiceDesign
```

## Running Tests & Broadcast Cleanliness Audits

Every pull request that touches voices, emotions, DSP, or engines should pass:

```bash
# Full suite (includes all 37 built-in voices + Scene API + zero-noise DSP checks)
.venv/bin/python -m pytest -v tests/

# Waveform & spectral cleanliness report on any sample WAVs
.venv/bin/python scripts/analyze_audio.py outputs/samples/*.wav
```

## Adding a New Voice Archetype

1. Add a `_v(...)` entry to `BUILTIN_ARCHETYPES` in `voxforge/archetypes.py`.
2. Use **only** verified keys from `models/kokoro/voices-v1.0.bin` (check `/api/base-voices`).
3. Keep `default_environment` set to a bone-dry preset (`studio_booth`, `warm_broadcast`, or `intimate_closeup`).
4. Keep `grit=0.0`, `breathiness=0.0`, and `pitch_semitones=0.0` / `formant_semitones=0.0` for photorealistic voices.
5. Write a clear `studio_prompt` specifying **age, gender presentation, vocal register, and tone** (the dry-booth suffix is appended automatically).
6. Run `.venv/bin/python -m pytest -v tests/test_all_voices_quality.py` to confirm zero clipping, SNR ≥ 36 dB, and noise floor ≤ −52 dBFS.

## Packaging a Release

```bash
./scripts/package_release.sh
```
Builds `dist/voxforge_studio-<version>-py3-none-any.whl` and `dist/voxforge-studio-<version>.tar.gz`.
