"""Pydantic schemas shared across VoxForge Studio modules and API."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


VoiceCategory = Literal[
    "video_games",
    "villains_mentors",
    "animated_film",
    "broadcast_gameshow",
    "noir_doc_misc",
    "custom",
]

EngineMode = Literal["realtime", "enhanced", "studio_hq"]


class AcousticProfile(BaseModel):
    pitch_semitones: float = Field(0.0, ge=-10.0, le=10.0)
    formant_semitones: float = Field(0.0, ge=-6.0, le=6.0)
    speed: float = Field(1.0, ge=0.6, le=1.6)
    warmth_db: float = Field(0.0, ge=-8.0, le=8.0)
    presence_db: float = Field(0.0, ge=-8.0, le=8.0)
    air_db: float = Field(0.0, ge=-8.0, le=8.0)
    grit: float = Field(0.0, ge=0.0, le=1.0)
    breathiness: float = Field(0.0, ge=0.0, le=1.0)
    compression: float = Field(0.25, ge=0.0, le=1.0)
    pitch_hz_label: str = "Mid (~140 Hz)"
    timbre_label: str = "Balanced"
    cadence_label: str = "Natural"


class VoiceArchetype(BaseModel):
    id: str
    name: str
    category: VoiceCategory
    tagline: str
    description: str
    tags: List[str] = Field(default_factory=list)
    gender: Literal["male", "female", "androgynous"] = "male"
    accent: str = "American"
    lang: str = "en-us"
    kokoro_blend: Dict[str, float]
    acoustic: AcousticProfile
    default_environment: str = "studio_dry"
    studio_prompt: str
    persona_prompt: str
    sample_line: str
    is_custom: bool = False


class CustomVoiceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=60)
    tagline: str = Field("Custom forged voice", max_length=120)
    description: str = Field("User-blended voice archetype.", max_length=400)
    gender: Literal["male", "female", "androgynous"] = "male"
    accent: str = "American"
    lang: str = "en-us"
    tags: List[str] = Field(default_factory=lambda: ["custom"])
    kokoro_blend: Dict[str, float]
    acoustic: AcousticProfile = Field(default_factory=AcousticProfile)
    default_environment: str = "studio_dry"
    studio_prompt: str = ""
    persona_prompt: str = ""
    sample_line: str = "This is my custom voice forged right here inside VoxForge Studio."


class EmotionProfile(BaseModel):
    id: str
    label: str
    icon: str
    description: str
    speed_mult: float = 1.0
    pitch_semitones: float = 0.0
    formant_semitones: float = 0.0
    warmth_db: float = 0.0
    presence_db: float = 0.0
    air_db: float = 0.0
    grit_add: float = 0.0
    breathiness_add: float = 0.0
    compression_add: float = 0.0
    pause_scale: float = 1.0
    gain_db: float = 0.0
    is_whisper: bool = False
    studio_cue: str = "Speak naturally."


class EnvironmentPreset(BaseModel):
    id: str
    label: str
    description: str


class SynthesisRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    voice_id: str = "mythic_war_god"
    emotion: str = "neutral"
    emotion_intensity: float = Field(0.75, ge=0.0, le=1.0)
    expressiveness: float = Field(0.65, ge=0.0, le=1.0)
    stability: float = Field(0.75, ge=0.0, le=1.0)
    speed_override: Optional[float] = Field(None, ge=0.6, le=1.6)
    pitch_offset: float = Field(0.0, ge=-8.0, le=8.0)
    formant_offset: float = Field(0.0, ge=-5.0, le=5.0)
    environment: Optional[str] = None
    engine: EngineMode = "realtime"
    output_format: Literal["wav", "mp3"] = "wav"
    # Optional ad-hoc voice override for Custom Voice Forge auditioning
    custom_blend: Optional[Dict[str, float]] = None
    custom_acoustic: Optional[AcousticProfile] = None
    custom_studio_prompt: Optional[str] = None
    custom_lang: Optional[str] = None


class SynthesisResult(BaseModel):
    id: str
    audio_url: str
    filename: str
    format: str
    voice_id: str
    voice_name: str
    emotion: str
    environment: str
    engine_used: str
    fallback_note: Optional[str] = None
    sample_rate: int
    duration_s: float
    generation_s: float
    rtf: float
    ram_mb: float
    snr_db: Optional[float] = None
    noise_floor_db: Optional[float] = None
    crest_db: Optional[float] = None
    clipped: int = 0
    peaks: List[float] = Field(default_factory=list)
    created_at: str
    text_preview: str


class SceneLine(BaseModel):
    voice_id: str
    text: str = Field(..., min_length=1, max_length=1200)
    emotion: str = "neutral"
    pause_after_s: float = Field(0.35, ge=0.0, le=3.0)


class SceneRequest(BaseModel):
    lines: List[SceneLine] = Field(..., min_length=1, max_length=24)
    engine: EngineMode = "realtime"
    environment: Optional[str] = "studio_booth"
    emotion_intensity: float = Field(0.78, ge=0.0, le=1.0)
    output_format: Literal["wav", "mp3"] = "wav"


class EngineStatus(BaseModel):
    id: str
    label: str
    available: bool
    loaded: bool
    description: str
    device: str = "cpu"
    install_hint: Optional[str] = None
    last_rtf: Optional[float] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    voice_id: str = "prime_gameshow_host"
    session_id: str = "default"
    ollama_model: Optional[str] = None
    engine: EngineMode = "realtime"
    environment: Optional[str] = None
    emotion_intensity: float = Field(0.8, ge=0.0, le=1.0)
    speak: bool = True


class ChatResponse(BaseModel):
    session_id: str
    voice_id: str
    voice_name: str
    reply_text: str
    display_text: str
    detected_emotion: str
    llm_backend: str
    model_used: Optional[str] = None
    ollama_hint: Optional[str] = None
    synthesis: Optional[SynthesisResult] = None


class GameSpeakRequest(BaseModel):
    speaker: str = Field(..., min_length=1, max_length=80)
    text: str = Field(..., min_length=1, max_length=1500)
    emotion: Optional[str] = None
    emotion_intensity: float = Field(0.75, ge=0.0, le=1.0)
    expressiveness: float = Field(0.70, ge=0.0, le=1.0)
    stability: float = Field(0.78, ge=0.0, le=1.0)
    environment: Optional[str] = None
    engine: EngineMode = "realtime"
    output_format: Literal["wav", "mp3"] = "wav"
    use_cache: bool = True


class GameNpcReplyRequest(BaseModel):
    speaker: str = Field(..., min_length=1, max_length=80)
    message: str = Field(..., min_length=1, max_length=1500)
    context: Optional[Dict[str, object]] = None
    session_id: str = "game"
    ollama_model: Optional[str] = None
    engine: EngineMode = "realtime"
    emotion_intensity: float = Field(0.78, ge=0.0, le=1.0)
    speak: bool = True
