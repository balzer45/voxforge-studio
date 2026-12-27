"""Low-latency game bridge & LRU audio cache for live dynamic NPC speech.

Loads a cast map (default: integrations/tony-squawk/cast-map.json) so games can
call POST /api/game/speak with their own character keys (`nana`, `greg`, `x-rex`,
`tony`, etc.) and receive cached binary WAV/MP3 bytes in one round-trip.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from voxforge.archetypes import VoiceLibrary
from voxforge.dsp import resolve_environment
from voxforge.models import VoiceArchetype

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CAST_MAP = Path(
    os.environ.get(
        "VOXFORGE_CAST_MAP",
        str(PROJECT_ROOT / "integrations" / "tony-squawk" / "cast-map.json"),
    )
)
CACHE_DIR = PROJECT_ROOT / "outputs" / "game_cache"
RAM_CACHE_MAX = 512


@dataclass
class ResolvedGameSpeaker:
    speaker_key: str
    voice: VoiceArchetype
    emotion: str
    environment: str


class GameBridge:
    """Resolves game character keys to VoxForge voices and caches rendered audio."""

    def __init__(self, cast_map_path: Path = DEFAULT_CAST_MAP, cache_dir: Path = CACHE_DIR) -> None:
        self.cast_map_path = cast_map_path
        self.cache_dir = cache_dir
        self.aliases: Dict[str, str] = {}
        self.cast: Dict[str, Dict[str, object]] = {}
        self._ram_cache: "OrderedDict[str, Tuple[bytes, float, float, str]]" = OrderedDict()
        self._load_map()

    def _load_map(self) -> None:
        if not self.cast_map_path.exists():
            self.aliases = {}
            self.cast = {}
            return
        try:
            raw = json.loads(self.cast_map_path.read_text(encoding="utf-8"))
            self.aliases = {str(k): str(v) for k, v in (raw.get("aliases") or {}).items()}
            self.cast = {str(k): dict(v) for k, v in (raw.get("cast") or {}).items()}
        except Exception:
            self.aliases = {}
            self.cast = {}

    def list_cast(self, library: VoiceLibrary) -> List[Dict[str, object]]:
        items: List[Dict[str, object]] = []
        for key, entry in sorted(self.cast.items()):
            vid = str(entry.get("voice_id", "velvet_cinema_narrator"))
            base = library.get_voice(vid)
            items.append({
                "speaker": key,
                "name": entry.get("name") or (base.name if base else key),
                "voice_id": vid,
                "emotion": entry.get("emotion", "neutral"),
                "environment": resolve_environment(str(entry.get("environment") or (base.default_environment if base else "studio_booth"))),
                "has_custom_blend": bool(entry.get("kokoro_blend")),
            })
        return items

    def resolve_speaker(
        self,
        speaker_key: str,
        library: VoiceLibrary,
        emotion_override: Optional[str] = None,
        environment_override: Optional[str] = None,
    ) -> Optional[ResolvedGameSpeaker]:
        key = speaker_key.strip()
        canonical = self.aliases.get(key, key)
        entry = self.cast.get(canonical)

        if entry:
            vid = str(entry.get("voice_id", "velvet_cinema_narrator"))
            base = library.get_voice(vid)
            if not base:
                base = library.list_voices()[0]

            updates: Dict[str, object] = {}
            if entry.get("name"):
                updates["name"] = str(entry["name"])
            if entry.get("kokoro_blend"):
                updates["kokoro_blend"] = {str(k): float(w) for k, w in entry["kokoro_blend"].items()}  # type: ignore[union-attr]
            if entry.get("persona"):
                updates["persona_prompt"] = str(entry["persona"])
            if entry.get("speed") is not None:
                updates["acoustic"] = base.acoustic.model_copy(update={"speed": float(entry["speed"])})

            voice = base.model_copy(update=updates) if updates else base
            emo = emotion_override or str(entry.get("emotion", "neutral"))
            env = resolve_environment(environment_override or str(entry.get("environment") or base.default_environment))
            return ResolvedGameSpeaker(speaker_key=canonical, voice=voice, emotion=emo, environment=env)

        # Fall back to direct VoxForge voice_id lookup
        direct = library.get_voice(canonical)
        if not direct:
            return None
        return ResolvedGameSpeaker(
            speaker_key=canonical,
            voice=direct,
            emotion=emotion_override or "neutral",
            environment=resolve_environment(environment_override or direct.default_environment),
        )

    def make_cache_key(
        self,
        speaker_key: str,
        text: str,
        emotion: str,
        emotion_intensity: float,
        engine: str,
        environment: str,
        fmt: str,
    ) -> str:
        payload = json.dumps(
            [speaker_key, text.strip(), emotion, round(emotion_intensity, 2), engine, environment, fmt],
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

    def cache_get(self, key: str, fmt: str) -> Optional[Tuple[bytes, float, float, str]]:
        if key in self._ram_cache:
            self._ram_cache.move_to_end(key)
            return self._ram_cache[key]

        disk_path = self.cache_dir / f"{key}.{fmt}"
        meta_path = self.cache_dir / f"{key}.json"
        if disk_path.exists():
            data = disk_path.read_bytes()
            dur, rtf, vname = 0.0, 0.0, ""
            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    dur = float(meta.get("duration_s", 0.0))
                    rtf = float(meta.get("rtf", 0.0))
                    vname = str(meta.get("voice_name", ""))
                except Exception:
                    pass
            val = (data, dur, rtf, vname)
            self._store_ram(key, val)
            return val
        return None

    def _store_ram(self, key: str, val: Tuple[bytes, float, float, str]) -> None:
        self._ram_cache[key] = val
        self._ram_cache.move_to_end(key)
        while len(self._ram_cache) > RAM_CACHE_MAX:
            self._ram_cache.popitem(last=False)

    def cache_put(self, key: str, fmt: str, data: bytes, duration_s: float, rtf: float, voice_name: str) -> None:
        self._store_ram(key, (data, duration_s, rtf, voice_name))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / f"{key}.{fmt}").write_bytes(data)
        (self.cache_dir / f"{key}.json").write_text(
            json.dumps({"duration_s": duration_s, "rtf": rtf, "voice_name": voice_name}),
            encoding="utf-8",
        )
