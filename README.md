# VoxForge Studio v0.2.0

A **100% free, local, broadcast-clean AI voice-acting studio** with **37 original character archetypes**, **16 emotions + inline tags**, a **Multi-Speaker Scene Dialogue Builder**, a **Custom Voice Forge**, and **two local engines**—all engineered for bone-dry vocal-booth quality with zero static, zero clipping, and zero real-actor cloning.

## Documentation Hub

Choose the guide that matches your background:

- **New to AI voices / audio?** Start with the **[Everyday User Guide](docs/USER_GUIDE_BEGINNER.md)** — plain-English walkthrough, emotion tag examples, Voice Forge "paint mixing" guide, Scene Dialogue tutorial, and a quick Voice Recipe Cookbook.
- **Audio engineer, game dev, or ML tinkerer?** Jump into the **[Expert Audio & Engineering Guide](docs/EXPERT_AUDIO_AND_ENGINEER_GUIDE.md)** — full signal-flow diagram, Kokoro latent vector math, Qwen3-TTS prompt & seed engineering, spectral QA thresholds, REST/SSE API reference, and env var tuning.
- **Curious how the voices were modeled?** Read **[Acoustic Voice-Acting Analysis](docs/VOICE_ACTING_ANALYSIS.md)** — Morgan Freeman / broadcast vocal-booth breakdown and before/after DSP measurements.

## Engines & Status

| Engine | Speed (i7-8750H CPU) | Quality & Role |
| :--- | :---: | :--- |
| **Realtime Clean (`Kokoro-82M ONNX`)** | **~0.5× RTF** *(~2× faster than real time)* | Instant drafts, streaming playback, live scene prototyping (~770 MB RAM, 0 VRAM). All **37/37** archetypes verified broadcast-clean. |
| **Studio HQ (`Qwen3-TTS-12Hz-1.7B-VoiceDesign`)** | **~6.8–7.8× RTF** *(~35–65s per dramatic line)* | Installed & offline-ready. Free-form theatrical voice acting, genuine laughs/breaths/whispers, deterministic voice-seed locking, and multi-sentence continuity. |
| **Character Chat (Optional — Ollama)** | Local | Connects any voice to local Ollama so characters listen to text, reply with inline emotion tags, and speak back immediately. |

## What's New in v0.2.0
- **Transparent Dynamic De-Esser** (`6.0–9.8 kHz`) in [dsp.py](voxforge/dsp.py) keeping bright voices silky and U87-smooth.
- **Broadcast Cleanliness Guarantee**: Exhaustive automated test ([test_all_voices_quality.py](tests/test_all_voices_quality.py)) verifying all **37/37 built-in voices** pass SNR, noise floor, peak, and zero-clipping checks.
- **Live Cleanliness Badge** (`SNR • Floor • Clips`) directly in the Master Monitor UI.
- **Multi-Speaker Scene Dialogue Builder** (`🎬 Scene Dialogue` tab & `POST /api/scene`) for stitching multi-character cutscenes/podcasts into one seamless WAV/MP3.
- **Studio HQ Seed Lock & Paragraph Continuity**: Deterministic per-voice seeds for consistent takes + merged multi-sentence paragraphs for natural breath flow.
- **One-Click HQ RAM Unload** button in the top telemetry bar.
- **Full Packaging**: `.whl` & `.tar.gz` releases in `dist/`, `voxforge` CLI binary, app icon (`assets/voxforge-icon.png`), `.desktop` launcher, and portable installer scripts.

## Quick Start

### Clone & Run from GitHub (Linux / WSL2 / macOS)
```bash
git clone https://github.com/balzer45/voxforge-studio.git voxforge-studio
cd voxforge-studio
./scripts/install.sh                  # Installs Realtime Kokoro-ONNX + Web Studio (~340 MB)
./start.sh --open                     # Opens http://127.0.0.1:7860
```
Want the cinema-grade **Studio HQ (`Qwen3-TTS 1.7B`)** engine too? Pass `--with-studio-hq` to `./scripts/install.sh` (or run `./scripts/install_studio_hq.sh` later). Non-git users can download `voxforge-studio-0.2.0.tar.gz` from GitHub Releases!

### Launch an Already-Installed Copy
```bash
./start.sh --open
```
Opens **http://127.0.0.1:7860** automatically (runs 100% offline!).

### Install Desktop App Launcher & Global `voxforge` Command
```bash
./scripts/install_desktop_app.sh
```
Adds **VoxForge Studio** to your Linux application menu and symlinks `~/.local/bin/voxforge`.

### CLI Usage
```bash
voxforge list-voices
voxforge list-emotions
voxforge speak --voice velvet_cinema_narrator --emotion neutral --out narrator.wav
voxforge speak --voice trickster_villain --emotion sarcastic --engine studio_hq --out villain.wav
voxforge demo       # 5 clean Realtime Kokoro showcase clips
voxforge demo-hq    # 4 Studio HQ Qwen3-TTS 1.7B showcase clips
voxforge serve
```

### Enable Live Local Character Chat (Optional)
```bash
./scripts/setup_character_chat.sh qwen2.5:3b
```

### Fresh Machine Installer
```bash
./scripts/install.sh                 # Realtime engine + Web Studio
./scripts/install.sh --with-studio-hq  # Also install Qwen3-TTS 1.7B Studio HQ
```

### Rebuild Release Archives
```bash
./scripts/package_release.sh
```

### Run Tests & Waveform Audit
```bash
.venv/bin/python -m pytest -v tests/
.venv/bin/python scripts/analyze_audio.py outputs/samples/*.wav
```
