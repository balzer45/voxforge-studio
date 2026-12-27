#!/usr/bin/env python3
"""Broadcast-grade acoustic & waveform audit tool for VoxForge Studio WAV files."""

from __future__ import annotations

import sys
from pathlib import Path

import soundfile as sf

# Support direct execution without package install
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from voxforge.dsp import compute_audio_quality_metrics  # noqa: E402


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]]
    if not paths:
        print("Usage: analyze_audio.py <file1.wav> [file2.wav ...]")
        sys.exit(1)

    header = (
        f"{'File':28s} | {'Dur':>5s} | {'RMS':>6s} | {'Peak':>5s} | {'Clip':>4s} | "
        f"{'Floor':>7s} | {'SNR':>6s} | {'Crest':>6s} | {'Warm%':>5s} | {'Boxy%':>5s} | {'Hiss%':>5s}"
    )
    print(header)
    print("-" * len(header))
    for p in paths:
        if not p.exists():
            continue
        wav, sr = sf.read(str(p), dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        m = compute_audio_quality_metrics(wav, sr)
        print(
            f"{p.name:28s} | {m['dur']:4.2f}s | {m['rms_db']:5.1f}d | {m['peak']:5.3f} | "
            f"{m['clipped']:4d} | {m['nf_db']:6.1f}d | {m['snr_db']:5.1f}d | {m['crest_db']:5.1f}d | "
            f"{m['warmth_pct']:5.1f} | {m['boxy_pct']:5.1f} | {m['hiss_pct']:5.2f}"
        )


if __name__ == "__main__":
    main()
