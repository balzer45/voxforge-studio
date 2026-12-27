"""Command-line interface for VoxForge Studio."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import psutil
import uvicorn

from voxforge.archetypes import VoiceLibrary
from voxforge.dsp import ENVIRONMENTS, export_audio
from voxforge.emotions import list_emotions
from voxforge.engines.manager import EngineManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = PROJECT_ROOT / "outputs" / "samples"


def _cmd_list_voices(args: argparse.Namespace) -> None:
    lib = VoiceLibrary()
    voices = lib.list_voices(category=args.category, query=args.query)
    print(f"VoxForge Studio — {len(voices)} voices:\n")
    for v in voices:
        print(f"  {v.id:24s} | {v.category:18s} | {v.default_environment:16s} | {v.name}")


def _cmd_list_emotions(_args: argparse.Namespace) -> None:
    print("Available Emotion Tags (use inline like [angry] or --emotion angry):\n")
    for e in list_emotions():
        print(f"  {e.id:12s} | {e.icon} {e.label:12s} — {e.description}")
    print("\nEnvironments:")
    for env in ENVIRONMENTS:
        print(f"  {env.id:18s} | {env.label} — {env.description}")


def _cmd_speak(args: argparse.Namespace) -> None:
    lib = VoiceLibrary()
    voice = lib.get_voice(args.voice)
    if not voice:
        raise SystemExit(f"Unknown voice id '{args.voice}'. Run `list-voices` to browse.")

    mgr = EngineManager()
    text = args.text if args.text else voice.sample_line
    env = args.env or voice.default_environment
    wav, sr, gen_s, used, note = mgr.synthesize(
        mode=args.engine,
        text=text,
        voice=voice,
        emotion=args.emotion,
        emotion_intensity=args.intensity,
        expressiveness=args.expressiveness,
        stability=args.stability,
        pitch_offset=args.pitch,
        formant_offset=args.formant,
        environment=env,
    )
    out = Path(args.out)
    fmt = "mp3" if out.suffix.lower() == ".mp3" else "wav"
    export_audio(wav, sr, out, fmt=fmt)
    dur = len(wav) / sr
    ram = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    print(f"Saved: {out} ({dur:.2f}s audio, {gen_s:.2f}s gen, RTF={gen_s/max(dur,0.01):.3f}, RAM={ram:.0f} MB, engine={used})")
    if note:
        print(f"Note: {note}")


def _cmd_demo(_args: argparse.Namespace) -> None:
    lib = VoiceLibrary()
    mgr = EngineManager()
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    showcase = [
        ("velvet_cinema_narrator", "neutral", "intimate_closeup", "01_velvet_narrator.wav",
         "Hope is a quiet, stubborn thing. It lingers in the darkest rooms long after the lanterns go out... waiting for morning."),
        ("prime_gameshow_host", "excited", "warm_broadcast", "02_gameshow_host.wav",
         "Welcome back to the Grand Showcase! [pause 0.3s] For fifty thousand points, lock in your final answer!"),
        ("spirited_heroine", "joyful", "studio_booth", "03_animated_heroine.wav",
         "Look out past the harbor lights! I always knew the lanterns would lead us somewhere magical!"),
        ("mythic_war_god", "commanding", "intimate_closeup", "04_mythic_war_god.wav",
         "Do not mistake my silence for hesitation. [pause 0.35s] Keep your guard up... the storm is only beginning."),
        ("noir_detective", "weary", "intimate_closeup", "05_noir_detective.wav",
         "Rain washed the neon down the gutters by midnight. Every honest man in town was asleep—which left me and a very bad hunch."),
    ]

    print(f"Generating {len(showcase)} bone-dry studio showcase clips (Realtime Kokoro-ONNX) in {SAMPLES_DIR}...\n")
    for vid, emo, env, fname, script in showcase:
        voice = lib.get_voice(vid)
        assert voice is not None
        wav, sr, gen_s, used, _ = mgr.synthesize(
            mode="realtime",
            text=script,
            voice=voice,
            emotion=emo,
            emotion_intensity=0.75,
            expressiveness=0.70,
            environment=env,
        )
        out = SAMPLES_DIR / fname
        export_audio(wav, sr, out, fmt="wav")
        dur = len(wav) / sr
        print(f"  {fname:26s} | {dur:5.2f}s | gen {gen_s:5.2f}s | RTF {gen_s/max(dur,0.01):.3f} | {voice.name}")

    ram = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    print(f"\nRealtime demo complete! Peak process RAM: {ram:.1f} MB")


def _cmd_demo_hq(_args: argparse.Namespace) -> None:
    lib = VoiceLibrary()
    mgr = EngineManager()
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

    showcase = [
        ("velvet_cinema_narrator", "neutral", "intimate_closeup", "hq_01_velvet_narrator.wav",
         "Hope is a quiet, stubborn thing. It lingers in the darkest rooms long after the lanterns go out, waiting for morning."),
        ("prime_gameshow_host", "excited", "warm_broadcast", "hq_02_gameshow_host.wav",
         "Welcome back to the Grand Showcase! For fifty thousand points, lock in your final answer!"),
        ("spirited_heroine", "joyful", "studio_booth", "hq_03_animated_heroine.wav",
         "Look out past the harbor lights! I always knew the lanterns would lead us somewhere magical!"),
        ("mythic_war_god", "commanding", "intimate_closeup", "hq_04_mythic_warrior.wav",
         "Do not mistake my silence for hesitation. Keep your guard up... the storm is only beginning."),
    ]

    print(f"Generating {len(showcase)} Studio HQ showcase clips (Qwen3-TTS 1.7B VoiceDesign on CPU) in {SAMPLES_DIR}...\n")
    for vid, emo, env, fname, script in showcase:
        voice = lib.get_voice(vid)
        assert voice is not None
        wav, sr, gen_s, used, note = mgr.synthesize(
            mode="studio_hq",
            text=script,
            voice=voice,
            emotion=emo,
            emotion_intensity=0.80,
            expressiveness=0.75,
            environment=env,
        )
        out = SAMPLES_DIR / fname
        export_audio(wav, sr, out, fmt="wav")
        dur = len(wav) / sr
        print(f"  {fname:26s} | {dur:5.2f}s | gen {gen_s:5.2f}s | RTF {gen_s/max(dur,0.01):.3f} | {used} | {voice.name}")
        if note:
            print(f"    Note: {note}")

    ram = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
    print(f"\nStudio HQ demo complete! Peak process RAM: {ram:.1f} MB")


def _cmd_serve(args: argparse.Namespace) -> None:
    uvicorn.run("voxforge.server:app", host=args.host, port=args.port, reload=args.reload)


def main() -> None:
    parser = argparse.ArgumentParser(prog="voxforge", description="VoxForge Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_lv = sub.add_parser("list-voices", help="List available voice archetypes")
    p_lv.add_argument("--category", default=None)
    p_lv.add_argument("--query", default=None)
    p_lv.set_defaults(func=_cmd_list_voices)

    p_le = sub.add_parser("list-emotions", help="List emotions and acoustic environments")
    p_le.set_defaults(func=_cmd_list_emotions)

    p_sp = sub.add_parser("speak", help="Synthesize speech to WAV/MP3")
    p_sp.add_argument("--voice", default="velvet_cinema_narrator")
    p_sp.add_argument("--text", default="")
    p_sp.add_argument("--emotion", default="neutral")
    p_sp.add_argument("--intensity", type=float, default=0.78)
    p_sp.add_argument("--expressiveness", type=float, default=0.70)
    p_sp.add_argument("--stability", type=float, default=0.75)
    p_sp.add_argument("--pitch", type=float, default=0.0)
    p_sp.add_argument("--formant", type=float, default=0.0)
    p_sp.add_argument("--env", default=None)
    p_sp.add_argument("--engine", choices=["realtime", "enhanced", "studio_hq"], default="realtime")
    p_sp.add_argument("--out", default="output.wav")
    p_sp.set_defaults(func=_cmd_speak)

    p_demo = sub.add_parser("demo", help="Generate 5 clean Realtime (Kokoro-ONNX) showcase samples")
    p_demo.set_defaults(func=_cmd_demo)

    p_demo_hq = sub.add_parser("demo-hq", help="Generate 4 Studio HQ (Qwen3-TTS 1.7B) showcase samples")
    p_demo_hq.set_defaults(func=_cmd_demo_hq)

    p_serve = sub.add_parser("serve", help="Start VoxForge Studio Web UI")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=7860)
    p_serve.add_argument("--reload", action="store_true")
    p_serve.set_defaults(func=_cmd_serve)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
