# VoxForge Studio v0.2.0 — Expert Audio Engineering & Developer Guide

This manual covers the acoustic DSP pipeline, Kokoro-82M latent style-vector blending, Qwen3-TTS-12Hz-1.7B-VoiceDesign prompt & seed engineering, spectral QA methodology, REST/SSE/CLI integration, and runtime tuning.

For non-technical usage, see [USER_GUIDE_BEGINNER.md](USER_GUIDE_BEGINNER.md). For genre acoustics and before/after measurements, see [VOICE_ACTING_ANALYSIS.md](VOICE_ACTING_ANALYSIS.md).

---

## 1. End-to-End Architecture & Signal Flow

Internal canonical format across both engines and mastering stages: **24,000 Hz, mono, `float32` linear PCM in `[-1.0, 1.0]`**.

```text
Script + Inline Tags ([angry], [pause 0.5s], [sigh], [laugh])
        │
        ▼
voxforge/emotions.py :: parse_script_segments()
  • Splits segments by emotion/non-speech cues
  • Sentence/clause chunks ≤ 260 chars (Kokoro 510-phoneme guard)
  • Studio HQ merges consecutive same-emotion speech up to 420 chars
        │
        ├── Engine 1: KokoroRealtimeEngine (kokoro-onnx, 82M params, CPU ORT)
        │     • Weighted float32 linear interpolation over 54 style vectors (510, 1, 256)
        │     • Whisper cue: soft blend up to 42% toward `af_nicole` (zero noise)
        │     • Optional subtle stability jitter (variance > 0.15 -> σ * 0.025)
        │     ▼
        │   Per-segment clean DSP (voxforge/dsp.py):
        │     • shift_pitch_and_formant() — NO-OP if |Δ| < 0.1 st; else ffmpeg+librubberband
        │     • apply_parametric_eq()     — 65 Hz 2nd-order HPF + shelf/peaking SOS biquads
        │     • apply_vocal_grit()        — artifact-free 180 Hz / 2.2 kHz peaking EQ (no clipping)
        │     • apply_breathiness_and_whisper() — spectral intimacy EQ only (zero noise injection)
        │     • crossfade_concat(fade_ms=10.0)
        │
        └── Engine 2: QwenStudioEngine (Qwen3-TTS-12Hz-1.7B-VoiceDesign, CPU AVX2 FP32)
              • Prepends explicit gender & vocal-register anchor
              • Appends dry-booth prompt + intensity-scaled emotion `studio_cue`
              • Deterministic CRC32 voice seed (`torch.manual_seed`) when stability ≥ 0.5
              • crossfade_concat(fade_ms=10.0)
        │
        ▼
Master Bus: voxforge/dsp.py :: apply_environment()
  • Default dry presets: `studio_booth`, `warm_broadcast`, `intimate_closeup`
  • 65 Hz HPF → anti-boxiness (-1.8 to -2.0 dB @ 380 Hz, Q=1.4) → warmth shelf (110–125 Hz)
    → presence bell (3.0 kHz) → silk air shelf (8.5–9.0 kHz)
  • apply_deesser(6.0–9.8 kHz, ratio-triggered vs 20 ms speech body RMS, strength 0.32–0.40)
  • apply_dynamics(): LA-2A optical RMS envelope (4 ms control blocks, 25 ms attack / 160 ms release),
    6 dB soft knee, ratio 1.0–3.2:1, active-frame RMS target (-16.5 to -18.0 dBFS),
    true-peak linear gain safety ceiling = 0.891 (-1.0 dBFS) — strictly zero clipping
        │
        ▼
export_audio() → WAV PCM_16 (soundfile) or MP3 VBR (ffmpeg libmp3lame -q:a 2)
```

---

## 2. Engineering New Voices in Kokoro Latent Space (`voxforge/engines/kokoro_engine.py`)

`models/kokoro/voices-v1.0.bin` stores **54 speaker embeddings** of shape `(510, 1, 256) float32` indexed by token length (`0..509`).

### A. Normalized Linear Blending
`build_style_vector()` computes:
$$\mathbf{s}_{\text{blend}} = \frac{\sum_i w_i \mathbf{s}_i}{\sum_i |w_i|}, \quad \mathbf{s}_{\text{blend}} \in \mathbb{R}^{510 \times 1 \times 256}\;(\texttt{float32})$$

- **Primary anchor (`0.50–0.65`)**: Defines fundamental register, accent, and vowel clarity.
- **Secondary modifier (`0.25–0.40`)**: Adds warmth, authority, brightness, or edge.
- **Tertiary infusion (`0.05–0.20`)**: Optional subtle texture shift. Keep cross-gender blends ≤ `0.20` unless targeting intentionally androgynous timbres, and keep English `lang` aligned (`en-us` vs `en-gb`) with your dominant vector.
- **Multilingual timbre infusions**: All 26 non-English embeddings (e.g., `ff_siwis`, `if_sara`, `im_nicola`, `em_alex`, `jm_kumo`, `zm_yunjian`, `hm_omega`) are valid keys in `voices-v1.0.bin`. Blending `5–15%` into an English anchor creates distinct international vocal coloration while retaining clean English phonemization (`espeak-ng`).

### B. Independent Pitch & Formant Shifting (`librubberband`)
When `|pitch_semitones| >= 0.1` or `|formant_semitones| >= 0.1`, `shift_pitch_and_formant()` invokes `ffmpeg` with ratio clamps `P ∈ [0.55, 1.85]` and `F ∈ [0.60, 1.70]`:

- Pitch-only (`|F - 1| < 0.006`):
  `rubberband=pitch=P:formant=preserved:pitchq=quality`
- Decoupled pitch + vocal-tract length (`F != 1`):
  `asetrate=sr*F, aresample=sr, rubberband=tempo=1/F:pitch=P/F:formant=preserved:pitchq=quality`

**Cleanliness guardrails:**
- Leave `pitch_semitones = 0.0` and `formant_semitones = 0.0` for all photorealistic human voices.
- Phase-vocoder harmonic smear becomes audible past **±1.5 st** formant shift or **±2.0 st** pitch shift on neural waveforms.
- Automatic emotion pitch deltas in `voxforge/emotions.py` are strictly capped to **`±0.60 st`** with `formant_semitones = 0.0`.

### C. Why Noise/Clipping Were Removed
- Envelope-modulated white/pink noise overlays (`apply_breathiness_and_whisper` v0.1) collapse perceived SNR on clean speech and read immediately as cheap radio hiss.
- Asymmetric `tanh` clipping (`apply_vocal_grit` v0.1) generates intermodulation distortion against neural vocoder harmonics.
- **Current contract (enforced in `tests/test_voxforge.py`):** passing pure silence through `apply_vocal_grit()` or `apply_breathiness_and_whisper(..., is_whisper=True)` MUST return exact `0.0` peak.

---

## 3. Prompt & Seed Engineering for `Qwen3-TTS-12Hz-1.7B-VoiceDesign`

`studio_engine.py` composes the final `instruct` string as:

```text
{gender_anchor}{voice.studio_prompt} Emotional direction ({intensity_word} expressive): {emo.studio_cue}
```

### Prompt Structure That Consistently Works
1. **Explicit gender & vocal-register anchor (mandatory):**
   - `studio_engine.py` automatically prepends:
     - male: `"Adult male voice with natural masculine chest resonance. "`
     - female: `"Adult female voice with warm natural adult timbre, never shrill or childlike. "`
     - androgynous: `"Androgynous adult voice with balanced natural timbre. "`
   - Without this, high-energy cues like *"excited"* + *"bright"* can shift a male prompt up an octave into a teen/female register (empirically observed and fixed during the `hq_02_gameshow_host.wav` audit).
2. **Age + accent + voice type + acoustic texture:**
   - Example (narrator): *"An unhurried, deeply resonant sixty-year-old American male cinema narrator with a honeyed bass-baritone voice, warm chest resonance, gentle aged velvet timbre, calm authority, downward-inflecting certainty, and thoughtful pauses."*
3. **Negative guardrails on bright female/animated roles:**
   - Append *"never shrill or squeaky"* to prevent high-energy overshoots.
4. **Acoustic capture anchor (`DRY_BOOTH_SUFFIX`):**
   - Always include *"Recorded bone-dry close to a studio condenser microphone in an acoustically treated vocal booth with zero room echo, zero background noise, and natural human micro-breaths."*
   - `VoiceLibrary.save_custom_voice()` appends this automatically if omitted.

### Deterministic Voice Identity & Continuity
- **CRC32 Seed Locking:** When `stability >= 0.5`, `studio_engine.py` computes `base_seed = zlib.crc32(voice.id.encode("utf-8")) & 0x7FFFFFFF` and calls `torch.manual_seed(base_seed)` before every generation. Lower `stability < 0.5` intentionally allows fresh creative takes per render.
- **Paragraph Merging:** Consecutive `speech` segments sharing the same emotion are merged up to **420 characters** before calling `generate_voice_design()`, ensuring seamless breath phrasing and zero inter-sentence speaker drift.

### Hardware & Environment Tuning

| Environment Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VOXFORGE_STUDIO_MODEL` | `Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign` | Override HF repo ID or local snapshot directory |
| `VOXFORGE_STUDIO_DEVICE` | `cpu` | Set `cuda:0` (RTX 8–12 GB+ VRAM) or `mps` (Apple Silicon) |
| `VOXFORGE_STUDIO_DTYPE` | `float32` | Use `float32` on AVX2 CPUs (Coffee Lake has no native BF16); `bfloat16` on CUDA Ampere+/AVX-512 BF16 |
| `VOXFORGE_CPU_THREADS` | `6` | Match **physical** core count (not logical HT threads) |
| `HF_HUB_OFFLINE` | `1` (in `start.sh`) | Forces offline loading; `studio_engine.py` resolves local snapshot paths to avoid `fix_mistral_regex` hub calls |
| `VOXFORGE_OLLAMA_URL` | `http://127.0.0.1:11434` | Local Ollama endpoint for Character Chat |
| `VOXFORGE_OLLAMA_MODEL` | `""` (auto-detect) | Pin a specific Ollama model name |
| `VOXFORGE_HOST` / `VOXFORGE_PORT` | `127.0.0.1` / `7860` | Server bind address used by `start.sh` |

> **Hardware Note (Intel i7-8750H + GTX 1050 Ti Mobile 4 GB):** Pascal SM 6.1 lacks Tensor Cores, has 4 GB VRAM, and is unsupported by newer CUDA PyTorch wheels. Keep **CPU AVX2 `float32`** with `VOXFORGE_CPU_THREADS=6` (verified ~**6.8–7.8× RTF** on Qwen3-TTS 1.7B, ~**0.51–0.57× RTF** on Kokoro-ONNX).

---

## 4. Broadcast QA, Spectral Metrics & Regression Testing

Run the canonical audit on any WAV file(s):

```bash
.venv/bin/python scripts/analyze_audio.py outputs/samples/*.wav
```

Metrics computed by `voxforge.dsp.compute_audio_quality_metrics(audio, sr)`:

| Metric | Formula / Window | Clean Booth Target |
| :--- | :--- | :--- |
| `RMS` | Full-clip RMS (dBFS) | `-22` to `-16 dBFS` |
| `Peak` / `Clip` | Max `|x|`, samples `>= 0.999` | `Peak ≤ 0.891`, **`Clip = 0`** |
| `Floor` | Mean RMS of quietest 10% of 20 ms frames | `≤ -60 dBFS` *(test gate: `≤ -52 dBFS`)* |
| `SNR` | Top 35% active frame RMS − Floor | `≥ 45 dB` *(test gate: `≥ 36 dB`)* |
| `Crest` | `20 log10(peak / rms)` | `14–21 dB` (natural dynamic range) |
| `Warm%` | rFFT energy share in `90–200 Hz` | `25–58%` (male bass-baritone); lower for bright sopranos |
| `Boxy%` | rFFT energy share in `320–500 Hz` | `< 20%` on balanced male/alto reads |
| `Hiss%` | rFFT energy share in `8,000–12,000 Hz` | `< 1.2%` male; `< 2.5%` bright female / whisper |

### Full Verification Suite
```bash
.venv/bin/python -m pytest -v tests/
```
- `tests/test_all_voices_quality.py`: Synthesizes **all 37 built-in archetypes** end-to-end on Realtime Kokoro and asserts finiteness, duration, peak, zero clipping, SNR, and floor thresholds, plus tests `POST /api/scene`.
- `tests/test_voxforge.py`: Verifies archetype key integrity against `voices-v1.0.bin`, script parser, zero-noise DSP invariance, all 8 mastering environments, and REST endpoints.

---

## 5. REST API, Streaming SSE, CLI & Permanent Archetypes

### REST Endpoints (`voxforge/server.py`)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/health` | Liveness, version, voice count, process RSS MB |
| `GET /api/status` | Engine availability/loaded state, RTF, RAM, Ollama models |
| `GET /api/voices?category=&q=` | List/search built-in + custom voices |
| `GET /api/voices/{voice_id}` | Retrieve full archetype JSON (including `kokoro_blend`, `acoustic`, `studio_prompt`) |
| `POST /api/voices/custom` | Validate blend keys against `voices-v1.0.bin` and persist to `data/custom_voices.json` |
| `DELETE /api/voices/custom/{voice_id}` | Delete a custom voice |
| `GET /api/base-voices` | List all 54 verified Kokoro speaker keys (`english` + `multilingual`) |
| `GET /api/emotions` / `GET /api/environments` | Enumerate all 16 emotion profiles / 8 mastering presets |
| `GET /api/samples` | List bundled showcase WAVs in `outputs/samples/` |
| `POST /api/synthesize` | Render WAV/MP3 take; returns `audio_url`, `rtf`, `ram_mb`, `snr_db`, `noise_floor_db`, `crest_db`, `clipped`, `peaks[96]` |
| `POST /api/synthesize/stream` | SSE stream yielding base64 PCM-16 WAV chunks sentence-by-sentence (`data: {"index","label","wav_b64",...}`) |
| `POST /api/scene` | Render multi-speaker `SceneRequest` lines dry, stitch with `pause_after_s`, master once into unified booth |
| `POST /api/chat` / `POST /api/chat/clear` | Conversational LLM turn (Ollama or offline preview) + immediate TTS synthesis |
| `POST /api/engines/studio/unload` | Unload Qwen3-TTS weights + `gc.collect()` to reclaim RAM |

### Example: Programmatic Synthesis & Multi-Speaker Scene
```bash
# Single expressive take via REST
curl -s http://127.0.0.1:7860/api/synthesize \
  -H "Content-Type: application/json" \
  -d '{
    "voice_id": "velvet_cinema_narrator",
    "emotion": "mysterious",
    "engine": "studio_hq",
    "environment": "intimate_closeup",
    "text": "[mysterious] Every quiet harbor hides a story. [pause 0.5s] You just have to listen.",
    "output_format": "wav"
  }' | jq '{audio_url, duration_s, rtf, snr_db, noise_floor_db, clipped}'

# Multi-speaker cutscene
curl -s http://127.0.0.1:7860/api/scene \
  -H "Content-Type: application/json" \
  -d '{
    "engine": "realtime",
    "environment": "studio_booth",
    "lines": [
      {"voice_id": "velvet_cinema_narrator", "emotion": "neutral", "text": "The gate opened at midnight.", "pause_after_s": 0.4},
      {"voice_id": "trickster_villain", "emotion": "sarcastic", "text": "Oh, do come in! The trap is freshly polished.", "pause_after_s": 0.2}
    ]
  }' | jq '{audio_url, duration_s, snr_db, clipped}'
```

### Adding Permanent Voices
- **Runtime / User-local:** Save via the **Voice Forge** tab or `POST /api/voices/custom` (stored in `data/custom_voices.json`, gitignored).
- **Built-in Archetype:** Add a `_v(...)` entry to `BUILTIN_ARCHETYPES` in [voxforge/archetypes.py](../voxforge/archetypes.py) using only verified keys from `voices-v1.0.bin`, a dry `default_environment`, `grit=0.0`, `breathiness=0.0`, and an explicit age/register `studio_prompt`. Then run `.venv/bin/python -m pytest -v tests/test_all_voices_quality.py`.

### Packaging & Release Maintenance
- Editable dev install (offline): `uv pip install --python .venv/bin/python --no-deps --no-build-isolation -e .`
- Build `dist/voxforge_studio-0.2.0-py3-none-any.whl` and `dist/voxforge-studio-0.2.0.tar.gz`: `./scripts/package_release.sh`
- Cross-platform note: Python core & wheel run natively on Linux, macOS, and Windows (Python 3.12). `ffmpeg` is only required on `PATH` for MP3 export and non-zero Pitch/Formant shifting.
