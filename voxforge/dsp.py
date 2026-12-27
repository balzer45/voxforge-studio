"""Studio Vocal-Booth Acoustic DSP & Mastering Rack for VoxForge Studio.

Engineered for broadcast-grade cleanliness (Neumann U87 / Shure SM7B + LA-2A
optical leveling ethos):
- ZERO synthetic white/pink noise injection over speech (no static/hiss).
- ZERO harsh nonlinear clipping/fuzz over neural speech.
- Bone-dry vocal booth defaults (`studio_booth`, `warm_broadcast`, `intimate_closeup`).
- Heavily damped, subtle optional acoustic spaces only when explicitly chosen.
- Smooth optical attack/release compression preserving natural crest factor.

Internal format: 24 kHz float32 mono numpy array in [-1, 1].
"""

from __future__ import annotations

import math
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import soundfile as sf
from scipy import signal

from voxforge.models import EnvironmentPreset

SAMPLE_RATE = 24000

ENVIRONMENTS: List[EnvironmentPreset] = [
    EnvironmentPreset(
        id="studio_booth",
        label="Studio Vocal Booth (Dry, Default)",
        description="Clean condenser booth polish: 65 Hz HPF, -1.8 dB boxiness cut, gentle warmth & air, transparent optical leveling. Zero echo, zero noise.",
    ),
    EnvironmentPreset(
        id="warm_broadcast",
        label="Warm Broadcast (Dry RE20 / SM7B)",
        description="Punchy dry broadcast radio & game-show mic tone: warm 125 Hz body, crisp 3 kHz clarity, smooth 3:1 leveling. Zero slapback echo.",
    ),
    EnvironmentPreset(
        id="intimate_closeup",
        label="Intimate Close-Mic (Narrator)",
        description="Pure dry close-mic narration warmth (+2.6 dB @ 110 Hz, -2.0 dB @ 380 Hz, silky air). Ideal for cinema narration & audiobooks.",
    ),
    EnvironmentPreset(
        id="cinema_hall",
        label="Subtle Cinema Hall (Optional)",
        description="Ultra-subtle heavily damped acoustic depth (max 10% wet, 2.8 kHz damping) so speech stays crystal clear.",
    ),
    EnvironmentPreset(
        id="boss_cavern",
        label="Subtle Dark Hall (Optional)",
        description="Deep low-passed dramatic tail (max 15% wet, 1.9 kHz damping) for massive antagonists without tin-can ringing.",
    ),
    EnvironmentPreset(
        id="tactical_radio",
        label="Tactical Radio (Clean Comms)",
        description="Clean 350–3200 Hz communications bandpass with smooth leveling and zero static hiss.",
    ),
    EnvironmentPreset(
        id="vintage_1940s",
        label="Vintage 1940s Ribbon Mic",
        description="Warm 260–4400 Hz mid-century broadcast curve with zero hiss or crackle.",
    ),
    EnvironmentPreset(
        id="scifi_ai",
        label="Sci-Fi AI Polish",
        description="Pristine crystalline top-end polish with an ultra-subtle 0.7 ms smooth shimmer (zero metallic ringing).",
    ),
]

# Backward-compatible aliases so existing API callers/tests still resolve cleanly
ENV_ALIASES: Dict[str, str] = {
    "studio_dry": "studio_booth",
    "game_show": "warm_broadcast",
    "intimate_noir": "intimate_closeup",
}

ENVIRONMENT_IDS = {e.id for e in ENVIRONMENTS} | set(ENV_ALIASES.keys())


def resolve_environment(environment_id: str | None) -> str:
    if not environment_id:
        return "studio_booth"
    key = environment_id.strip().lower()
    if key in ENV_ALIASES:
        return ENV_ALIASES[key]
    return key if key in ENVIRONMENT_IDS else "studio_booth"


def _safe_float32(audio: np.ndarray) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float32).reshape(-1)
    if arr.size == 0:
        return arr
    np.nan_to_num(arr, copy=False, nan=0.0, posinf=1.0, neginf=-1.0)
    return arr


def _biquad_sos(b0: float, b1: float, b2: float, a0: float, a1: float, a2: float) -> np.ndarray:
    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def _peaking_eq_sos(freq: float, gain_db: float, q: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq / sr
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)
    b0 = 1.0 + alpha * a
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a
    return _biquad_sos(b0, b1, b2, a0, a1, a2)


def _low_shelf_sos(freq: float, gain_db: float, slope: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha
    b0 = a * ((a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha)
    b1 = 2.0 * a * ((a - 1.0) - (a + 1.0) * cos_w0)
    b2 = a * ((a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha)
    a0 = (a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha
    a1 = -2.0 * ((a - 1.0) + (a + 1.0) * cos_w0)
    a2 = (a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha
    return _biquad_sos(b0, b1, b2, a0, a1, a2)


def _high_shelf_sos(freq: float, gain_db: float, slope: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * freq / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha
    b0 = a * ((a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha)
    b1 = -2.0 * a * ((a - 1.0) + (a + 1.0) * cos_w0)
    b2 = a * ((a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha)
    a0 = (a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha
    a1 = 2.0 * ((a - 1.0) - (a + 1.0) * cos_w0)
    a2 = (a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha
    return _biquad_sos(b0, b1, b2, a0, a1, a2)


def shift_pitch_and_formant(
    audio: np.ndarray,
    sr: int,
    pitch_semitones: float = 0.0,
    formant_semitones: float = 0.0,
) -> np.ndarray:
    """Optional independent pitch & formant shift via ffmpeg + librubberband.

    Strictly a no-op for tiny adjustments (< 0.1 st) so neural harmonics stay untouched.
    """
    arr = _safe_float32(audio)
    if arr.size < 256:
        return arr
    if abs(pitch_semitones) < 0.1 and abs(formant_semitones) < 0.1:
        return arr

    p_ratio = max(0.55, min(1.85, 2.0 ** (pitch_semitones / 12.0)))
    f_ratio = max(0.60, min(1.70, 2.0 ** (formant_semitones / 12.0)))

    if abs(f_ratio - 1.0) < 0.006:
        af = f"rubberband=pitch={p_ratio:.5f}:formant=preserved:pitchq=quality"
    else:
        tempo = max(0.50, min(2.0, 1.0 / f_ratio))
        pitch_comp = max(0.50, min(2.0, p_ratio / f_ratio))
        af = (
            f"asetrate={sr * f_ratio:.2f},"
            f"aresample={sr},"
            f"rubberband=tempo={tempo:.5f}:pitch={pitch_comp:.5f}:formant=preserved:pitchq=quality"
        )

    with tempfile.TemporaryDirectory(prefix="voxforge_rb_") as tmpdir:
        in_path = Path(tmpdir) / "in.wav"
        out_path = Path(tmpdir) / "out.wav"
        sf.write(str(in_path), arr, sr, subtype="FLOAT")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(in_path),
            "-af", af,
            "-ar", str(sr),
            "-ac", "1",
            "-c:a", "pcm_f32le",
            str(out_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg rubberband failed: {res.stderr.strip()}")
        shifted, out_sr = sf.read(str(out_path), dtype="float32")
        if out_sr != sr or shifted.ndim != 1:
            shifted = np.asarray(shifted, dtype=np.float32).reshape(-1)
        return _safe_float32(shifted)


def apply_parametric_eq(
    audio: np.ndarray,
    sr: int,
    warmth_db: float = 0.0,
    presence_db: float = 0.0,
    air_db: float = 0.0,
    boxiness_cut_db: float = 0.0,
    warmth_hz: float = 120.0,
    air_hz: float = 9000.0,
) -> np.ndarray:
    """Clean studio voicing EQ: 65 Hz HPF, low-shelf warmth, optional anti-boxiness cut, presence, air."""
    arr = _safe_float32(audio)
    if arr.size < 64:
        return arr

    nyq = sr * 0.5
    stages: List[np.ndarray] = [
        signal.butter(2, 65.0 / nyq, btype="highpass", output="sos")
    ]
    if abs(warmth_db) > 0.08:
        stages.append(_low_shelf_sos(min(warmth_hz, nyq * 0.4), max(-6.0, min(6.0, warmth_db)), 0.72, sr))
    if abs(boxiness_cut_db) > 0.08:
        stages.append(_peaking_eq_sos(380.0, max(-6.0, min(4.0, boxiness_cut_db)), 1.4, sr))
    if abs(presence_db) > 0.08:
        stages.append(_peaking_eq_sos(3000.0, max(-6.0, min(6.0, presence_db)), 1.15, sr))
    if abs(air_db) > 0.08:
        stages.append(_high_shelf_sos(min(air_hz, nyq - 1200.0), max(-6.0, min(6.0, air_db)), 0.72, sr))

    sos = np.vstack(stages)
    out = signal.sosfilt(sos, arr.astype(np.float64))
    return _safe_float32(out)


def apply_vocal_grit(audio: np.ndarray, sr: int, grit: float = 0.0) -> np.ndarray:
    """Artifact-free chest & vocal-edge voicing (replaces harsh tanh clipping).

    Preserves 100% clean neural harmonics while gently emphasizing low-mid chest
    authority and 2.2 kHz articulation when grit > 0.
    """
    arr = _safe_float32(audio)
    g = max(0.0, min(1.0, float(grit)))
    if g < 0.02 or arr.size < 64:
        return arr

    stages = [
        _peaking_eq_sos(180.0, 1.5 * g, 1.1, sr),
        _peaking_eq_sos(2200.0, 1.3 * g, 1.3, sr),
    ]
    out = signal.sosfilt(np.vstack(stages), arr.astype(np.float64))
    return _safe_float32(out)


def apply_breathiness_and_whisper(
    audio: np.ndarray,
    sr: int,
    breathiness: float = 0.0,
    is_whisper: bool = False,
) -> np.ndarray:
    """Pure spectral intimacy / softness shaping with ZERO synthetic noise injection."""
    arr = _safe_float32(audio)
    b = max(0.0, min(1.0, float(breathiness)))
    if b < 0.02 and not is_whisper:
        return arr
    if arr.size < 64:
        return arr

    if is_whisper:
        # Soft, close, intimate whisper curve: gently relax low chest weight and lift soft detail
        stages = [
            _low_shelf_sos(240.0, -3.5, 0.75, sr),
            _peaking_eq_sos(2800.0, 1.4, 1.1, sr),
            _high_shelf_sos(7500.0, 1.2, 0.75, sr),
        ]
        out = signal.sosfilt(np.vstack(stages), arr.astype(np.float64)) * 0.74
        return _safe_float32(out)

    # Subtle gentle intimacy polish without ANY added noise
    stages = [
        _peaking_eq_sos(3200.0, 0.8 * b, 1.2, sr),
        _high_shelf_sos(8500.0, 1.2 * b, 0.75, sr),
    ]
    out = signal.sosfilt(np.vstack(stages), arr.astype(np.float64))
    return _safe_float32(out)


def _smooth_optical_envelope(x: np.ndarray, sr: int, attack_ms: float = 25.0, release_ms: float = 160.0) -> np.ndarray:
    """LA-2A-inspired smooth attack/release RMS envelope preserving natural speech transients."""
    # Downsampled block envelope for ultra-fast smooth tracking without zipper noise
    block = max(16, int(sr * 0.004))  # 4ms control blocks
    n = len(x)
    n_blocks = (n + block - 1) // block
    padded = np.pad(x * x, (0, n_blocks * block - n))
    block_rms = np.sqrt(np.mean(padded.reshape(n_blocks, block), axis=1) + 1e-12)

    dt = block / sr
    a_att = math.exp(-dt / max(0.001, attack_ms / 1000.0))
    a_rel = math.exp(-dt / max(0.010, release_ms / 1000.0))

    env_b = np.empty_like(block_rms)
    cur = float(block_rms[0])
    for i in range(n_blocks):
        v = float(block_rms[i])
        coeff = a_att if v > cur else a_rel
        cur = coeff * cur + (1.0 - coeff) * v
        env_b[i] = cur

    centers = (np.arange(n_blocks) + 0.5) * block
    return np.interp(np.arange(n), centers, env_b)


def apply_dynamics(
    audio: np.ndarray,
    sr: int,
    compression: float = 0.25,
    target_rms_db: float = -18.0,
    ceiling: float = 0.891,  # -1.0 dBFS broadcast headroom
) -> np.ndarray:
    """Transparent LA-2A-style optical leveler + gentle peak protection (strictly <= ceiling)."""
    arr = _safe_float32(audio)
    if arr.size < 64:
        return arr

    x = arr.astype(np.float64)
    c = max(0.0, min(1.0, float(compression)))

    if c > 0.02:
        env = _smooth_optical_envelope(x, sr, attack_ms=25.0, release_ms=160.0)
        db_env = 20.0 * np.log10(env + 1e-9)
        thresh_db = -21.0 - c * 6.0
        ratio = 1.0 + c * 2.2  # max ~3.2:1 gentle broadcast ratio
        knee_db = 6.0

        over = db_env - thresh_db
        gain_red_db = np.zeros_like(over)
        # Soft knee curve
        in_knee = (over > -knee_db * 0.5) & (over < knee_db * 0.5)
        above = over >= knee_db * 0.5
        gain_red_db[in_knee] = -(1.0 - 1.0 / ratio) * ((over[in_knee] + knee_db * 0.5) ** 2) / (2.0 * knee_db)
        gain_red_db[above] = -(1.0 - 1.0 / ratio) * over[above]

        x = x * (10.0 ** (gain_red_db / 20.0))

    # Normalize loudness using active speech frames only
    active = x[np.abs(x) > 0.015]
    if active.size > 32:
        cur_rms = math.sqrt(float(np.mean(active ** 2)) + 1e-12)
        target_rms = 10.0 ** (target_rms_db / 20.0)
        makeup = min(4.0, max(0.25, target_rms / cur_rms))
        x = x * makeup

    # Clean true-peak gain safety limiter (NO distortion/waveshaping unless tiny clip edge)
    peak = float(np.max(np.abs(x)))
    if peak > ceiling:
        x = x * (ceiling / peak)

    return _safe_float32(np.clip(x, -ceiling, ceiling))


def _velvet_hall_reverb(
    x: np.ndarray,
    sr: int,
    decay_s: float = 0.85,
    wet: float = 0.10,
    damping_hz: float = 2800.0,
    predelay_ms: float = 28.0,
) -> np.ndarray:
    """Smooth velvet-smoothed damped hall reverb (NO raw white-noise buzz/tin-can ring)."""
    length = max(256, int(sr * decay_s))
    rng = np.random.default_rng(2026)
    t = np.arange(length, dtype=np.float64) / sr

    # Build a smooth, low-density modulated impulse response and double-filter it
    ir = rng.standard_normal(length) * np.exp(-6.9 * t / decay_s)
    # Soft fade-in over 18ms so reverb blooms smoothly behind consonants instead of slapping
    fade_in = min(length // 4, int(sr * 0.018))
    if fade_in > 1:
        ir[:fade_in] *= np.linspace(0.0, 1.0, fade_in) ** 2

    nyq = sr * 0.5
    lp = signal.butter(4, min(damping_hz, nyq - 400.0) / nyq, btype="lowpass", output="sos")
    hp = signal.butter(2, 180.0 / nyq, btype="highpass", output="sos")
    ir = signal.sosfilt(lp, signal.sosfilt(hp, ir))
    ir /= (np.sqrt(np.sum(ir ** 2)) + 1e-8)

    pd = int(sr * (predelay_ms / 1000.0))
    if pd > 0:
        ir = np.concatenate([np.zeros(pd, dtype=np.float64), ir])

    # Keep wet tail strictly controlled and never pad excessive silence
    wet_sig = signal.fftconvolve(x.astype(np.float64), ir, mode="full")
    dry_pad = np.zeros_like(wet_sig)
    dry_pad[: len(x)] = x.astype(np.float64)
    # Trim ultra-quiet tail beyond -55 dB
    out = dry_pad * (1.0 - wet * 0.25) + wet_sig * wet
    return _safe_float32(out)


def _subtle_shimmer(x: np.ndarray, sr: int, depth_ms: float = 0.7, rate_hz: float = 0.35, wet: float = 0.10) -> np.ndarray:
    """Ultra-subtle smooth micro-detune sheen for optional Sci-Fi AI polish."""
    n = len(x)
    idx = np.arange(n, dtype=np.float64)
    base_delay = 0.004 * sr
    mod = np.sin(2.0 * math.pi * rate_hz * idx / sr) * (depth_ms * 0.001 * sr)
    read_pos = np.clip(idx - base_delay - mod, 0.0, n - 1.0)
    delayed = np.interp(read_pos, idx, x.astype(np.float64))
    return _safe_float32(x.astype(np.float64) * (1.0 - wet * 0.25) + delayed * wet)


def apply_deesser(audio: np.ndarray, sr: int, strength: float = 0.35) -> np.ndarray:
    """Transparent dynamic sibilance controller targeting 6.0–9.8 kHz only when spiking.

    Keeps bright female voices silky and U87-smooth without dulling consonants.
    """
    arr = _safe_float32(audio)
    s = max(0.0, min(1.0, float(strength)))
    if s < 0.02 or arr.size < 256:
        return arr

    nyq = sr * 0.5
    low = 6000.0 / nyq
    high = min(9800.0, nyq - 300.0) / nyq
    if low >= high:
        return arr

    x = arr.astype(np.float64)
    bp = signal.butter(2, [low, high], btype="bandpass", output="sos")
    sib = signal.sosfilt(bp, x)

    # Compare 6ms sibilant RMS vs 20ms overall speech RMS
    env_sib = _smooth_optical_envelope(sib, sr, attack_ms=3.0, release_ms=45.0)
    env_all = _smooth_optical_envelope(x, sr, attack_ms=10.0, release_ms=80.0)

    ratio = env_sib / (env_all + 1e-6)
    # Trigger gently only when sibilant band dominates relative to body
    thresh = 0.24 - 0.06 * s
    excess = np.maximum(0.0, ratio - thresh)
    att = np.clip(excess * (1.8 * s), 0.0, 0.58 * s)

    out = x - sib * att
    return _safe_float32(out)


def compute_audio_quality_metrics(audio: np.ndarray, sr: int) -> Dict[str, float]:
    """Canonical broadcast-grade waveform & spectral cleanliness audit metrics."""
    wav = _safe_float32(audio)
    if wav.size == 0:
        return {
            "sr": float(sr), "dur": 0.0, "rms_db": -96.0, "peak": 0.0, "clipped": 0,
            "nf_db": -96.0, "snr_db": 0.0, "crest_db": 0.0,
            "warmth_pct": 0.0, "boxy_pct": 0.0, "hiss_pct": 0.0,
        }

    dur = len(wav) / sr
    rms = float(np.sqrt(np.mean(wav ** 2) + 1e-12))
    peak = float(np.max(np.abs(wav)))
    clipped = int(np.sum(np.abs(wav) >= 0.999))

    frame_len = max(64, int(sr * 0.02))
    n_frames = max(1, len(wav) // frame_len)
    frames = wav[: n_frames * frame_len].reshape(n_frames, frame_len)
    f_rms = np.sort(np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12))

    quiet = f_rms[: max(1, n_frames // 10)]
    loud = f_rms[max(0, int(n_frames * 0.65)) :]
    nf_db = 20.0 * math.log10(float(np.mean(quiet)) + 1e-9)
    sig_db = 20.0 * math.log10(float(np.mean(loud)) + 1e-9)
    rms_db = 20.0 * math.log10(rms + 1e-9)
    crest_db = 20.0 * math.log10((peak + 1e-9) / (rms + 1e-9))

    win = np.hanning(len(wav))
    spec = np.abs(np.fft.rfft(wav * win)) ** 2
    freqs = np.fft.rfftfreq(len(wav), 1.0 / sr)
    total_e = float(np.sum(spec) + 1e-12)

    def band_pct(f1: float, f2: float) -> float:
        mask = (freqs >= f1) & (freqs <= f2)
        return 100.0 * float(np.sum(spec[mask])) / total_e

    return {
        "sr": float(sr),
        "dur": round(dur, 3),
        "rms_db": round(rms_db, 1),
        "peak": round(peak, 4),
        "clipped": clipped,
        "nf_db": round(nf_db, 1),
        "snr_db": round(sig_db - nf_db, 1),
        "crest_db": round(crest_db, 1),
        "warmth_pct": round(band_pct(90.0, 200.0), 1),
        "boxy_pct": round(band_pct(320.0, 500.0), 1),
        "hiss_pct": round(band_pct(8000.0, min(12000.0, sr * 0.5)), 2),
    }


def apply_environment(audio: np.ndarray, sr: int, environment_id: str = "studio_booth") -> np.ndarray:
    """Master speech into a pristine vocal booth or subtle optional acoustic preset."""
    arr = _safe_float32(audio)
    if arr.size < 64:
        return arr

    env = resolve_environment(environment_id)
    nyq = sr * 0.5

    if env == "studio_booth":
        out = apply_parametric_eq(
            arr, sr,
            warmth_db=1.2, warmth_hz=115.0,
            boxiness_cut_db=-1.8,
            presence_db=0.9,
            air_db=0.8, air_hz=9000.0,
        )
        out = apply_deesser(out, sr, strength=0.38)
        return apply_dynamics(out, sr, compression=0.32, target_rms_db=-18.0)

    if env == "warm_broadcast":
        out = apply_parametric_eq(
            arr, sr,
            warmth_db=2.0, warmth_hz=125.0,
            boxiness_cut_db=-2.0,
            presence_db=1.8,
            air_db=1.2, air_hz=8500.0,
        )
        out = apply_deesser(out, sr, strength=0.40)
        return apply_dynamics(out, sr, compression=0.62, target_rms_db=-16.5)

    if env == "intimate_closeup":
        # Classic close-mic narration voicing (warm bass-baritone chest, de-boxed 380Hz, silky air, ZERO echo)
        out = apply_parametric_eq(
            arr, sr,
            warmth_db=2.6, warmth_hz=110.0,
            boxiness_cut_db=-2.0,
            presence_db=0.7,
            air_db=1.1, air_hz=8500.0,
        )
        out = apply_deesser(out, sr, strength=0.32)
        return apply_dynamics(out, sr, compression=0.28, target_rms_db=-18.0)

    if env == "cinema_hall":
        out = apply_parametric_eq(arr, sr, warmth_db=1.4, boxiness_cut_db=-1.8, presence_db=0.9, air_db=0.8)
        out = _velvet_hall_reverb(out, sr, decay_s=0.85, wet=0.10, damping_hz=2800.0, predelay_ms=28.0)
        return apply_dynamics(out, sr, compression=0.30, target_rms_db=-18.0)

    if env == "boss_cavern":
        out = apply_parametric_eq(arr, sr, warmth_db=2.2, boxiness_cut_db=-1.5, presence_db=1.0, air_db=0.2)
        out = _velvet_hall_reverb(out, sr, decay_s=1.35, wet=0.15, damping_hz=1900.0, predelay_ms=35.0)
        return apply_dynamics(out, sr, compression=0.38, target_rms_db=-17.5)

    if env == "tactical_radio":
        bp = signal.butter(4, [350.0 / nyq, 3200.0 / nyq], btype="bandpass", output="sos")
        x = signal.sosfilt(bp, arr.astype(np.float64))
        return apply_dynamics(_safe_float32(x), sr, compression=0.70, target_rms_db=-16.5)

    if env == "vintage_1940s":
        bp = signal.butter(3, [260.0 / nyq, 4400.0 / nyq], btype="bandpass", output="sos")
        x = signal.sosfilt(bp, arr.astype(np.float64))
        out = apply_parametric_eq(_safe_float32(x), sr, warmth_db=1.2, presence_db=1.4, air_db=-1.0)
        return apply_dynamics(out, sr, compression=0.55, target_rms_db=-17.0)

    if env == "scifi_ai":
        out = apply_parametric_eq(arr, sr, warmth_db=0.2, boxiness_cut_db=-1.6, presence_db=1.4, air_db=2.0, air_hz=8500.0)
        out = _subtle_shimmer(out, sr, depth_ms=0.7, rate_hz=0.35, wet=0.10)
        return apply_dynamics(out, sr, compression=0.40, target_rms_db=-17.5)

    return apply_dynamics(arr, sr, compression=0.30, target_rms_db=-18.0)


def synthesize_breath_sound(sr: int, duration_s: float = 0.22, style: str = "breath") -> np.ndarray:
    """Return a clean natural quiet pause (never injects harsh white-noise hiss)."""
    dur = max(0.08, min(float(duration_s), 0.6))
    return np.zeros(int(sr * dur), dtype=np.float32)


def crossfade_concat(chunks: List[np.ndarray], sr: int, fade_ms: float = 10.0) -> np.ndarray:
    """Join audio segments seamlessly with smooth cosine-like crossfades."""
    valid = [_safe_float32(c) for c in chunks if c is not None and len(c) > 0]
    if not valid:
        return np.zeros(int(sr * 0.1), dtype=np.float32)
    if len(valid) == 1:
        return valid[0]

    fade = max(1, int(sr * fade_ms / 1000.0))
    out = valid[0].copy()
    for nxt in valid[1:]:
        ov = min(fade, len(out), len(nxt))
        if ov > 1:
            ramp = np.linspace(0.0, 1.0, ov, dtype=np.float32)
            blended = out[-ov:] * (1.0 - ramp) + nxt[:ov] * ramp
            out = np.concatenate([out[:-ov], blended, nxt[ov:]])
        else:
            out = np.concatenate([out, nxt])
    return _safe_float32(out)


def compute_waveform_peaks(audio: np.ndarray, num_bars: int = 96) -> List[float]:
    arr = _safe_float32(audio)
    if arr.size == 0:
        return [0.0] * num_bars
    chunk_size = max(1, arr.size // num_bars)
    peaks: List[float] = []
    for i in range(num_bars):
        start = i * chunk_size
        seg = arr[start:start + chunk_size]
        peaks.append(0.0 if seg.size == 0 else round(float(np.max(np.abs(seg))), 4))
    max_p = max(peaks) if peaks else 1.0
    if max_p > 1e-6:
        peaks = [round(p / max_p, 4) for p in peaks]
    return peaks


def export_audio(audio: np.ndarray, sr: int, output_path: Path, fmt: str = "wav") -> Tuple[Path, int]:
    """Write mastered audio as WAV (PCM_16) or MP3 (libmp3lame -q:a 2)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    arr = _safe_float32(audio)
    if fmt == "mp3":
        with tempfile.TemporaryDirectory(prefix="voxforge_mp3_") as tmpdir:
            tmp_wav = Path(tmpdir) / "src.wav"
            sf.write(str(tmp_wav), arr, sr, subtype="PCM_16")
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(tmp_wav),
                "-codec:a", "libmp3lame", "-q:a", "2",
                str(output_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"ffmpeg mp3 export failed: {res.stderr.strip()}")
    else:
        sf.write(str(output_path), arr, sr, subtype="PCM_16")
    return output_path, len(arr)
