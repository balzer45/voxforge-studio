"""Coordinates Engine 1 (Realtime Kokoro-ONNX) and Engine 2 (Studio HQ Qwen3-TTS)."""

from __future__ import annotations

from typing import Iterator, List, Optional, Tuple

import numpy as np

from voxforge.engines.kokoro_engine import KokoroRealtimeEngine
from voxforge.engines.studio_engine import QwenStudioEngine
from voxforge.models import AcousticProfile, EngineMode, EngineStatus, VoiceArchetype


class EngineManager:
    def __init__(self) -> None:
        self.realtime = KokoroRealtimeEngine()
        self.studio = QwenStudioEngine()

    def statuses(self) -> List[EngineStatus]:
        return [
            self.realtime.status(),
            EngineStatus(
                id="enhanced",
                label="Enhanced Mastering (Kokoro + Studio DSP)",
                available=self.realtime.is_available(),
                loaded=self.realtime._kokoro is not None,
                description="Instant multi-stage prosody, presence, air, and dynamics boost on top of Kokoro-ONNX—available immediately with zero extra downloads.",
                device="cpu (onnxruntime + ffmpeg)",
                last_rtf=self.realtime._last_rtf,
            ),
            self.studio.status(),
        ]

    def unload_studio(self) -> None:
        self.studio.unload()

    def synthesize(
        self,
        mode: EngineMode,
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
    ) -> Tuple[np.ndarray, int, float, str, Optional[str]]:
        """Synthesize using the selected engine mode.

        Returns (audio, sr, gen_seconds, engine_used_label, fallback_note).
        """
        if mode == "studio_hq":
            if self.studio.is_available():
                wav, sr, gen_s = self.studio.synthesize(
                    text=text,
                    voice=voice,
                    emotion=emotion,
                    emotion_intensity=emotion_intensity,
                    expressiveness=expressiveness,
                    stability=stability,
                    speed_override=speed_override,
                    pitch_offset=pitch_offset,
                    formant_offset=formant_offset,
                    environment=environment,
                    acoustic_override=acoustic_override,
                )
                return wav, sr, gen_s, "studio_hq", None
            # Clean fallback to Enhanced Mastering with explicit note
            wav, sr, gen_s = self.realtime.synthesize(
                text=text,
                voice=voice,
                emotion=emotion,
                emotion_intensity=emotion_intensity,
                expressiveness=expressiveness,
                stability=stability,
                speed_override=speed_override,
                pitch_offset=pitch_offset,
                formant_offset=formant_offset,
                environment=environment,
                acoustic_override=acoustic_override,
                enhanced_mastering=True,
            )
            note = (
                "Studio HQ (Qwen3-TTS 1.7B) is not installed yet—rendered with Enhanced Mastering instead. "
                "Run ./scripts/install_studio_hq.sh to enable Chunk 2."
            )
            return wav, sr, gen_s, "enhanced", note

        enhanced = mode == "enhanced"
        wav, sr, gen_s = self.realtime.synthesize(
            text=text,
            voice=voice,
            emotion=emotion,
            emotion_intensity=emotion_intensity,
            expressiveness=expressiveness,
            stability=stability,
            speed_override=speed_override,
            pitch_offset=pitch_offset,
            formant_offset=formant_offset,
            environment=environment,
            acoustic_override=acoustic_override,
            enhanced_mastering=enhanced,
        )
        return wav, sr, gen_s, ("enhanced" if enhanced else "realtime"), None

    def synthesize_stream(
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
    ) -> Iterator[Tuple[np.ndarray, int, str]]:
        yield from self.realtime.synthesize_stream(
            text=text,
            voice=voice,
            emotion=emotion,
            emotion_intensity=emotion_intensity,
            expressiveness=expressiveness,
            stability=stability,
            speed_override=speed_override,
            pitch_offset=pitch_offset,
            formant_offset=formant_offset,
            environment=environment,
            acoustic_override=acoustic_override,
        )
