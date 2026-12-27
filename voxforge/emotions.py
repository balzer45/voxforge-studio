"""Clean ElevenLabs-style emotion profiles & inline script performance parser.

Overhauled to preserve 100% natural voice fidelity:
- ZERO synthetic noise/grit/breathiness injection.
- ZERO automatic formant warping.
- Gentle pitch nuance capped to ±0.6 st max on Kokoro Realtime.
- Expressive acting driven through natural cadence, strategic pauses, clean EQ,
  and rich natural-language acting cues (`studio_cue`) on Qwen3-TTS Studio HQ.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional

from voxforge.models import EmotionProfile


EMOTIONS: Dict[str, EmotionProfile] = {
    "neutral": EmotionProfile(
        id="neutral", label="Neutral", icon="🎙️",
        description="Clean, balanced, natural studio delivery.",
        speed_mult=1.0, pitch_semitones=0.0, formant_semitones=0.0,
        studio_cue="Speak naturally with authentic human pacing, relaxed clarity, and warm realism.",
    ),
    "joyful": EmotionProfile(
        id="joyful", label="Joyful", icon="😄",
        description="Bright, smiling, warm lifted inflection.",
        speed_mult=1.04, pitch_semitones=0.45, formant_semitones=0.0,
        warmth_db=0.2, presence_db=0.9, air_db=0.9, compression_add=0.05,
        pause_scale=0.92, gain_db=0.4,
        studio_cue="Speak with radiant joy, genuine warmth, lifted inflection, and an unmistakable smile in your voice.",
    ),
    "excited": EmotionProfile(
        id="excited", label="Excited", icon="⚡",
        description="High-energy lively cadence with sparkling clarity.",
        speed_mult=1.09, pitch_semitones=0.60, formant_semitones=0.0,
        presence_db=1.3, air_db=1.0, compression_add=0.10,
        pause_scale=0.80, gain_db=0.8,
        studio_cue="Speak with breathless excitement, electric enthusiasm, rising energy, and lively brisk momentum.",
    ),
    "angry": EmotionProfile(
        id="angry", label="Angry", icon="🔥",
        description="Forceful, clipped, intense conviction.",
        speed_mult=1.04, pitch_semitones=-0.35, formant_semitones=0.0,
        warmth_db=1.0, presence_db=1.4, compression_add=0.14,
        pause_scale=0.82, gain_db=1.0,
        studio_cue="Speak with fierce, burning anger, tight vocal tension, forceful projection, and sharp cutting emphasis.",
    ),
    "menacing": EmotionProfile(
        id="menacing", label="Menacing", icon="🌑",
        description="Slow, lowered chest authority dripping with quiet dread.",
        speed_mult=0.88, pitch_semitones=-0.55, formant_semitones=0.0,
        warmth_db=1.5, presence_db=0.8,
        compression_add=0.08, pause_scale=1.30, gain_db=0.2,
        studio_cue="Speak slowly in a low, chilled, deeply menacing voice full of restrained threat and dark quiet calm.",
    ),
    "sad": EmotionProfile(
        id="sad", label="Sad", icon="💧",
        description="Heavy, gentle, unhurried vulnerability.",
        speed_mult=0.88, pitch_semitones=-0.35, formant_semitones=0.0,
        warmth_db=0.8, presence_db=-0.8, air_db=0.4,
        pause_scale=1.32, gain_db=-1.2,
        studio_cue="Speak softly with genuine sorrow, aching vulnerability, slightly trembling breath, and slow quiet pauses.",
    ),
    "terrified": EmotionProfile(
        id="terrified", label="Terrified", icon="😱",
        description="Urgent, breathless tension with brisk pace.",
        speed_mult=1.10, pitch_semitones=0.55, formant_semitones=0.0,
        warmth_db=-0.8, presence_db=1.0, air_db=0.8,
        pause_scale=0.82, gain_db=0.0,
        studio_cue="Speak urgently with trembling fear, breathless hurried cadence, and heightened panicked tension.",
    ),
    "whisper": EmotionProfile(
        id="whisper", label="Whisper", icon="🤫",
        description="Close, soft, intimate hush—zero static noise.",
        speed_mult=0.90, pitch_semitones=0.0, formant_semitones=0.0,
        warmth_db=-1.0, presence_db=0.8, air_db=1.2,
        pause_scale=1.22, gain_db=-1.8, is_whisper=True,
        studio_cue="Whisper intimately and very softly right next to the microphone, hushed, secretive, and completely natural.",
    ),
    "heroic": EmotionProfile(
        id="heroic", label="Heroic", icon="🛡️",
        description="Open, inspiring projection with commanding poise.",
        speed_mult=0.94, pitch_semitones=-0.25, formant_semitones=0.0,
        warmth_db=1.2, presence_db=1.2, air_db=0.8,
        compression_add=0.10, pause_scale=1.18, gain_db=0.8,
        studio_cue="Speak boldly with sweeping heroic conviction, proud open resonance, and stirring cinematic sincerity.",
    ),
    "sarcastic": EmotionProfile(
        id="sarcastic", label="Sarcastic", icon="😏",
        description="Dry, amused deadpan timing with razor wit.",
        speed_mult=0.96, pitch_semitones=0.15, formant_semitones=0.0,
        presence_db=1.0, air_db=0.6, pause_scale=1.14, gain_db=0.0,
        studio_cue="Speak with dry, dripping sarcasm, wry raised-eyebrow amusement, and razor-sharp deadpan timing.",
    ),
    "tender": EmotionProfile(
        id="tender", label="Tender", icon="🤍",
        description="Warm close-mic affection and comforting calm.",
        speed_mult=0.90, pitch_semitones=-0.15, formant_semitones=0.0,
        warmth_db=1.4, presence_db=-0.4, air_db=0.9,
        pause_scale=1.20, gain_db=-0.8,
        studio_cue="Speak with deep affection, gentle softness, comforting warmth, and intimate unhurried tenderness.",
    ),
    "weary": EmotionProfile(
        id="weary", label="Weary", icon="😮‍💨",
        description="Tired, understated resignation with slow pauses.",
        speed_mult=0.86, pitch_semitones=-0.45, formant_semitones=0.0,
        warmth_db=1.2, presence_db=-0.5,
        pause_scale=1.34, gain_db=-0.8,
        studio_cue="Speak with exhausted world-weariness, slow heavy pauses, understated gravity, and quiet resignation.",
    ),
    "mysterious": EmotionProfile(
        id="mysterious", label="Mysterious", icon="🔮",
        description="Quiet, intriguing poise wrapped in deliberate pauses.",
        speed_mult=0.88, pitch_semitones=-0.30, formant_semitones=0.0,
        warmth_db=1.2, presence_db=0.6, air_db=0.9,
        pause_scale=1.28, gain_db=-0.4,
        studio_cue="Speak slowly with cryptic intrigue, velvet hush, captivating curiosity, and knowing restraint.",
    ),
    "commanding": EmotionProfile(
        id="commanding", label="Commanding", icon="👑",
        description="Firm, assured authority with zero hesitation.",
        speed_mult=0.93, pitch_semitones=-0.40, formant_semitones=0.0,
        warmth_db=1.4, presence_db=1.3,
        compression_add=0.12, pause_scale=1.18, gain_db=0.8,
        studio_cue="Speak with unwavering authority, crisp projection, calm certainty, and commanding presence.",
    ),
    "playful": EmotionProfile(
        id="playful", label="Playful", icon="🎭",
        description="Light-footed teasing sparkle with cheeky bounce.",
        speed_mult=1.06, pitch_semitones=0.45, formant_semitones=0.0,
        presence_db=0.9, air_db=1.0, pause_scale=0.90, gain_db=0.3,
        studio_cue="Speak playfully with cheeky mischief, nimble bouncing rhythm, warm amusement, and a teasing grin.",
    ),
    "dramatic": EmotionProfile(
        id="dramatic", label="Dramatic", icon="🎬",
        description="High-stakes cinema gravitas with weighty pauses.",
        speed_mult=0.88, pitch_semitones=-0.35, formant_semitones=0.0,
        warmth_db=1.5, presence_db=1.1, air_db=0.7,
        compression_add=0.08, pause_scale=1.34, gain_db=0.5,
        studio_cue="Speak with rich theatrical drama, weighty suspenseful pauses, and deeply compelling cinematic gravitas.",
    ),
}


def get_emotion(emotion_id: Optional[str]) -> EmotionProfile:
    if not emotion_id:
        return EMOTIONS["neutral"]
    return EMOTIONS.get(emotion_id.lower().strip(), EMOTIONS["neutral"])


def list_emotions() -> List[EmotionProfile]:
    return list(EMOTIONS.values())


@dataclass
class ScriptSegment:
    kind: str  # "speech" | "pause" | "breath"
    text: str = ""
    emotion: str = "neutral"
    pause_s: float = 0.0
    breath_style: str = "breath"


_TAG_PATTERN = re.compile(r"\[([^\[\]]+)\]")
_PAUSE_RE = re.compile(r"^pause(?:\s+([0-9]*\.?[0-9]+)\s*s?)?$", re.IGNORECASE)
_EMOTION_ALIASES: Dict[str, str] = {
    "happy": "joyful",
    "cheerful": "joyful",
    "furious": "angry",
    "rage": "angry",
    "evil": "menacing",
    "dark": "menacing",
    "sinister": "menacing",
    "crying": "sad",
    "grief": "sad",
    "scared": "terrified",
    "fear": "terrified",
    "panic": "terrified",
    "hushed": "whisper",
    "quiet": "whisper",
    "bold": "heroic",
    "epic": "dramatic",
    "snarky": "sarcastic",
    "warm": "tender",
    "gentle": "tender",
    "tired": "weary",
    "exhausted": "weary",
    "eerie": "mysterious",
    "bossy": "commanding",
    "cheeky": "playful",
    "calm": "neutral",
}


def split_into_chunks(text: str, max_chars: int = 260) -> List[str]:
    """Split text cleanly along sentence/clause boundaries under Kokoro's phoneme limit."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?…])\s+", cleaned)
    chunks: List[str] = []
    current = ""

    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            parts = re.split(r"(?<=[,;:])\s+", sent)
            sub = ""
            for p in parts:
                if len(p) > max_chars:
                    if sub:
                        chunks.append(sub)
                        sub = ""
                    words = p.split(" ")
                    wbuf = ""
                    for w in words:
                        candidate = f"{wbuf} {w}".strip()
                        if len(candidate) <= max_chars:
                            wbuf = candidate
                        else:
                            if wbuf:
                                chunks.append(wbuf)
                            wbuf = w
                    if wbuf:
                        chunks.append(wbuf)
                elif len(f"{sub} {p}".strip()) <= max_chars:
                    sub = f"{sub} {p}".strip()
                else:
                    if sub:
                        chunks.append(sub)
                    sub = p
            if sub:
                chunks.append(sub)
        elif len(f"{current} {sent}".strip()) <= max_chars:
            current = f"{current} {sent}".strip()
        else:
            if current:
                chunks.append(current)
            current = sent

    if current:
        chunks.append(current)
    return chunks


def parse_script_segments(text: str, default_emotion: str = "neutral") -> List[ScriptSegment]:
    """Parse inline emotion tags ([angry], [whisper], ...), [pause 0.8s], [sigh], [laugh]."""
    current_emotion = get_emotion(default_emotion).id
    segments: List[ScriptSegment] = []
    cursor = 0

    for match in _TAG_PATTERN.finditer(text):
        before = text[cursor:match.start()].strip()
        if before:
            for chunk in split_into_chunks(before):
                segments.append(ScriptSegment(kind="speech", text=chunk, emotion=current_emotion))

        raw_tag = match.group(1).strip().lower()
        pause_m = _PAUSE_RE.match(raw_tag)
        if pause_m:
            dur = float(pause_m.group(1)) if pause_m.group(1) else 0.5
            dur = max(0.08, min(dur, 4.0))
            segments.append(ScriptSegment(kind="pause", emotion=current_emotion, pause_s=dur))
        elif raw_tag in ("breath", "inhale"):
            segments.append(ScriptSegment(kind="breath", emotion=current_emotion, breath_style="breath", pause_s=0.22))
        elif raw_tag in ("sigh", "exhale"):
            segments.append(ScriptSegment(kind="breath", emotion=current_emotion, breath_style="sigh", pause_s=0.40))
        elif raw_tag in ("gasp",):
            segments.append(ScriptSegment(kind="breath", emotion=current_emotion, breath_style="gasp", pause_s=0.25))
        elif raw_tag in ("laugh", "laughs", "chuckle", "chuckles"):
            laugh_text = "Ha, ha!" if "chuckle" not in raw_tag else "Heh."
            laugh_emotion = "playful" if "chuckle" in raw_tag else "joyful"
            segments.append(ScriptSegment(kind="speech", text=laugh_text, emotion=laugh_emotion))
        else:
            canonical = _EMOTION_ALIASES.get(raw_tag, raw_tag)
            if canonical in EMOTIONS:
                current_emotion = canonical
        cursor = match.end()

    tail = text[cursor:].strip()
    if tail:
        for chunk in split_into_chunks(tail):
            segments.append(ScriptSegment(kind="speech", text=chunk, emotion=current_emotion))

    if not segments:
        segments.append(ScriptSegment(kind="pause", emotion=current_emotion, pause_s=0.15))

    return segments


def strip_inline_tags(text: str) -> str:
    cleaned = _TAG_PATTERN.sub("", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_first_emotion(text: str, fallback: str = "neutral") -> str:
    for match in _TAG_PATTERN.finditer(text):
        raw_tag = match.group(1).strip().lower()
        canonical = _EMOTION_ALIASES.get(raw_tag, raw_tag)
        if canonical in EMOTIONS:
            return canonical
    return fallback
