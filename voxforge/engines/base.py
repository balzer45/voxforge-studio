"""Abstract interface shared by Realtime (Kokoro-ONNX) and Studio HQ (Qwen3-TTS) engines."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator, Optional, Tuple

import numpy as np

from voxforge.models import AcousticProfile, EngineStatus, VoiceArchetype


class TTSEngine(ABC):
    id: str = "base"
    label: str = "Base Engine"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if dependencies/weights exist locally."""

    @abstractmethod
    def load(self) -> None:
        """Load model weights into memory."""

    @abstractmethod
    def unload(self) -> None:
        """Free model weights from memory."""

    @abstractmethod
    def status(self) -> EngineStatus:
        """Return current availability, load state, and performance metrics."""

    @abstractmethod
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
        """Synthesize full audio. Returns (float32_audio, sample_rate, generation_seconds)."""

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
        """Yield (chunk_audio, sr, label) segments progressively."""
        wav, sr, _ = self.synthesize(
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
        yield wav, sr, "complete"
