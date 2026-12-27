"""Engine 2: Studio HQ Engine backed by Qwen3-TTS-12Hz-1.7B-VoiceDesign (Apache 2.0).

Optimized for Intel i7-8750H (6 physical cores, AVX2 FP32, 30 GiB RAM) to produce
bone-dry, ultra-natural, ElevenLabs-caliber theatrical voice acting with zero
static, zero echo, and zero real-actor cloning.
"""

from __future__ import annotations

import gc
import importlib.util
import os
import threading
import time
import zlib
from typing import List, Optional, Tuple

import numpy as np

from voxforge.dsp import (
    SAMPLE_RATE,
    apply_environment,
    crossfade_concat,
    resolve_environment,
    synthesize_breath_sound,
)
from voxforge.emotions import get_emotion, parse_script_segments
from voxforge.engines.base import TTSEngine
from voxforge.models import AcousticProfile, EngineStatus, VoiceArchetype

MODEL_ID = os.environ.get("VOXFORGE_STUDIO_MODEL", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")


class QwenStudioEngine(TTSEngine):
    id = "studio_hq"
    label = "Studio HQ (Qwen3-TTS 1.7B VoiceDesign)"

    def __init__(self, model_id: str = MODEL_ID) -> None:
        self.model_id = model_id
        self._model = None
        self._lock = threading.Lock()
        self._last_rtf: Optional[float] = None

    def is_available(self) -> bool:
        return (
            importlib.util.find_spec("qwen_tts") is not None
            and importlib.util.find_spec("torch") is not None
        )

    def load(self) -> None:
        if not self.is_available():
            raise RuntimeError(
                "Studio HQ engine (qwen-tts + torch) is not installed yet. "
                "Run ./scripts/install_studio_hq.sh to install Chunk 2."
            )
        with self._lock:
            if self._model is not None:
                return
            import torch
            from qwen_tts import Qwen3TTSModel

            # Use physical core count (6 on i7-8750H) to avoid hyperthread thrashing
            threads = int(os.environ.get("VOXFORGE_CPU_THREADS", "6"))
            torch.set_num_threads(max(1, threads))

            # FP32 is fastest on Intel Coffee Lake AVX2 (no native BF16 instruction set)
            dtype_name = os.environ.get("VOXFORGE_STUDIO_DTYPE", "float32").lower()
            dtype = torch.bfloat16 if dtype_name == "bfloat16" else torch.float32
            device = os.environ.get("VOXFORGE_STUDIO_DEVICE", "cpu")

            # Prefer resolved local snapshot path so AutoProcessor loads 100% offline
            # without triggering fix_mistral_regex hub lookups.
            model_source = self.model_id
            if not os.path.isdir(model_source):
                try:
                    from huggingface_hub import snapshot_download
                    model_source = snapshot_download(self.model_id, local_files_only=True)
                except Exception:
                    pass

            self._model = Qwen3TTSModel.from_pretrained(
                model_source,
                device_map=device,
                dtype=dtype,
            )

    def unload(self) -> None:
        with self._lock:
            self._model = None
        gc.collect()

    def status(self) -> EngineStatus:
        available = self.is_available()
        return EngineStatus(
            id=self.id,
            label=self.label,
            available=available,
            loaded=self._model is not None,
            description=(
                "ElevenLabs-caliber natural-language voice design (Apache 2.0, Qwen3-TTS 1.7B) "
                "running on CPU RAM with organic emotion, breathing, and bone-dry studio clarity."
            ),
            device=os.environ.get("VOXFORGE_STUDIO_DEVICE", "cpu (AVX2 float32)"),
            install_hint=(
                None if available else "Run: ./scripts/install_studio_hq.sh (~5 GB CPU PyTorch + Qwen3-TTS weights)"
            ),
            last_rtf=self._last_rtf,
        )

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
        assert self._model is not None

        env = resolve_environment(environment or voice.default_environment)
        raw_segments = parse_script_segments(text, default_emotion=emotion)
        # Merge consecutive speech segments with the same emotion (up to 420 chars)
        # so multi-sentence paragraphs flow in one natural human breath with consistent voice identity.
        segments = []
        for seg in raw_segments:
            if (
                seg.kind == "speech"
                and segments
                and segments[-1].kind == "speech"
                and segments[-1].emotion == seg.emotion
                and len(segments[-1].text) + 1 + len(seg.text) <= 420
            ):
                segments[-1].text = f"{segments[-1].text} {seg.text}".strip()
            else:
                segments.append(seg)

        rendered: List[np.ndarray] = []
        out_sr = SAMPLE_RATE
        lock_voice_seed = stability >= 0.5
        base_seed = zlib.crc32(voice.id.encode("utf-8")) & 0x7FFFFFFF

        intensity_word = (
            "deeply" if emotion_intensity >= 0.80
            else "clearly" if emotion_intensity >= 0.55
            else "moderately" if emotion_intensity >= 0.30
            else "subtly"
        )

        for idx, seg in enumerate(segments):
            if seg.kind == "pause":
                rendered.append(np.zeros(int(out_sr * seg.pause_s), dtype=np.float32))
                continue
            if seg.kind == "breath":
                rendered.append(synthesize_breath_sound(out_sr, seg.pause_s, style=seg.breath_style))
                continue

            emo = get_emotion(seg.emotion)
            gender_anchor = (
                "Adult male voice with natural masculine chest resonance. "
                if voice.gender == "male"
                else (
                    "Adult female voice with warm natural adult timbre, never shrill or childlike. "
                    if voice.gender == "female"
                    else "Androgynous adult voice with balanced natural timbre. "
                )
            )
            instruct = (
                f"{gender_anchor}{voice.studio_prompt} "
                f"Emotional direction ({intensity_word} expressive): {emo.studio_cue}"
            )
            with self._lock:
                if lock_voice_seed:
                    import torch
                    torch.manual_seed(base_seed)
                wavs, sr = self._model.generate_voice_design(
                    text=seg.text,
                    language="English",
                    instruct=instruct,
                )
            out_sr = int(sr)
            wav = np.asarray(wavs[0], dtype=np.float32).reshape(-1)
            rendered.append(wav)

            if idx < len(segments) - 1 and segments[idx + 1].kind == "speech":
                rendered.append(np.zeros(int(out_sr * 0.22), dtype=np.float32))

        full = crossfade_concat(rendered, out_sr, fade_ms=10.0)
        # Apply gentle dry vocal-booth mastering to preserve 100% of Qwen3-TTS organic timbre
        mastered = apply_environment(full, out_sr, env)
        gen_s = time.perf_counter() - t0
        dur_s = max(0.01, len(mastered) / out_sr)
        self._last_rtf = round(gen_s / dur_s, 3)
        return mastered, out_sr, gen_s
