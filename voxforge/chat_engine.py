"""Chunk 3: Conversational Character Response Engine.

Connects to local Ollama (http://127.0.0.1:11434) or an OpenAI-compatible local LLM
so any voice archetype listens to text input, replies in-character with dynamic
inline emotion tags ([excited], [whisper], [angry], etc.), and speaks immediately.
"""

from __future__ import annotations

import os
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

import httpx

from voxforge.emotions import extract_first_emotion, strip_inline_tags
from voxforge.models import VoiceArchetype

DEFAULT_OLLAMA_URL = os.environ.get("VOXFORGE_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_OLLAMA_MODEL = os.environ.get("VOXFORGE_OLLAMA_MODEL", "")


class CharacterChatEngine:
    def __init__(self, ollama_url: str = DEFAULT_OLLAMA_URL) -> None:
        self.ollama_url = ollama_url.rstrip("/")
        self._sessions: Dict[str, List[Dict[str, str]]] = defaultdict(list)

    def check_ollama(self) -> Dict[str, object]:
        try:
            with httpx.Client(timeout=1.5) as client:
                r = client.get(f"{self.ollama_url}/api/tags")
                if r.status_code == 200:
                    data = r.json()
                    models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
                    return {"running": True, "url": self.ollama_url, "models": models}
        except Exception:
            pass
        return {"running": False, "url": self.ollama_url, "models": []}

    def _pick_model(self, requested: Optional[str], available: List[str]) -> Optional[str]:
        if requested and requested in available:
            return requested
        if DEFAULT_OLLAMA_MODEL and DEFAULT_OLLAMA_MODEL in available:
            return DEFAULT_OLLAMA_MODEL
        if not available:
            return None
        # Prefer compact fast instruct models when available
        preferred = ["qwen2.5:3b", "llama3.2:3b", "qwen2.5:7b", "mistral", "gemma"]
        for pref in preferred:
            for m in available:
                if pref in m.lower():
                    return m
        return available[0]

    def _build_system_prompt(self, voice: VoiceArchetype) -> str:
        return (
            f"{voice.persona_prompt}\n\n"
            "STRICT PERFORMANCE RULES:\n"
            "1. Stay 100% in character as spoken dialogue—no stage directions in asterisks, no markdown.\n"
            "2. Keep your reply concise and punchy (1 to 3 sentences).\n"
            "3. Start with an inline emotion tag like [excited], [joyful], [angry], [menacing], "
            "[whisper], [sad], [heroic], [sarcastic], [playful], [mysterious], [commanding], [tender], "
            "[weary], or [dramatic]. You may switch emotion mid-reply and use [pause 0.5s] sparingly."
        )

    def _offline_preview_reply(self, user_message: str, voice: VoiceArchetype) -> str:
        msg = user_message.lower()
        if any(w in msg for w in ("hello", "hi", "hey", "greet")):
            emo = "joyful" if voice.category in ("animated_film", "broadcast_gameshow") else "commanding"
            return f"[{emo}] {voice.sample_line}"
        if any(w in msg for w in ("joke", "funny", "laugh")):
            return f"[playful] Ha! You want humor? [pause 0.3s] [sarcastic] Careful what you ask for when {voice.name} holds the microphone."
        if any(w in msg for w in ("secret", "whisper", "quiet")):
            return f"[whisper] Lean in close... [pause 0.3s] Start Ollama locally with a small model, and I'll tell you every secret in the realm."
        if any(w in msg for w in ("angry", "fight", "battle", "boss")):
            return f"[angry] Stand your ground! [pause 0.25s] {voice.sample_line}"
        if any(w in msg for w in ("sad", "sorry", "alone")):
            return f"[sad] Even the strongest voices carry quiet moments. [pause 0.4s] [tender] Don't worry—I'm right here."
        # Default expressive in-character preview reply
        preview_snippet = user_message.strip().rstrip(".!?")[:70]
        if voice.category == "broadcast_gameshow":
            return f"[excited] Oh, what a fantastic prompt—'{preview_snippet}'! [pause 0.3s] [joyful] Plug in a local Ollama model and let's really light up this stage!"
        if voice.category == "villains_mentors":
            return f"[menacing] '{preview_snippet}'... [pause 0.4s] An intriguing thought. Give me a local Ollama mind, and we shall converse properly."
        if voice.category == "animated_film":
            return f"[joyful]Ooh, I love that you asked about '{preview_snippet}'! [pause 0.25s] [playful] Connect Ollama anytime and I'll improvise whole adventures with you!"
        return f"[heroic] Heard loud and clear on '{preview_snippet}'. [pause 0.3s] Connect a local Ollama model whenever you want live unscripted dialogue."

    def respond(
        self,
        user_message: str,
        voice: VoiceArchetype,
        session_id: str = "default",
        ollama_model: Optional[str] = None,
    ) -> Tuple[str, str, str, str, Optional[str], Optional[str]]:
        """Generate an in-character emotionally-tagged reply.

        Returns (reply_text, display_text, detected_emotion, llm_backend, model_used, ollama_hint).
        """
        status = self.check_ollama()
        models: List[str] = list(status["models"])  # type: ignore[arg-type]
        chosen_model = self._pick_model(ollama_model, models)
        session_key = f"{session_id}::{voice.id}"

        if status["running"] and chosen_model:
            history = self._sessions[session_key][-8:]
            messages = [{"role": "system", "content": self._build_system_prompt(voice)}]
            messages.extend(history)
            messages.append({"role": "user", "content": user_message})

            try:
                with httpx.Client(timeout=45.0) as client:
                    r = client.post(
                        f"{self.ollama_url}/api/chat",
                        json={
                            "model": chosen_model,
                            "messages": messages,
                            "stream": False,
                            "options": {"temperature": 0.8, "num_predict": 140},
                        },
                    )
                    r.raise_for_status()
                    reply = r.json().get("message", {}).get("content", "").strip()
                    if reply:
                        self._sessions[session_key].append({"role": "user", "content": user_message})
                        self._sessions[session_key].append({"role": "assistant", "content": reply})
                        emo = extract_first_emotion(reply, fallback="neutral")
                        return reply, strip_inline_tags(reply), emo, "ollama", chosen_model, None
            except Exception as exc:
                hint = f"Ollama call failed ({exc}). Using offline preview reply."
                fallback = self._offline_preview_reply(user_message, voice)
                return fallback, strip_inline_tags(fallback), extract_first_emotion(fallback), "offline_preview", None, hint

        hint = (
            "Ollama is installed on this device! Run `ollama serve` and `ollama pull qwen2.5:3b` "
            "for live free local AI conversations."
            if not status["running"]
            else "Ollama is running, but no models are pulled yet. Run: `ollama pull qwen2.5:3b`"
        )
        fallback = self._offline_preview_reply(user_message, voice)
        return fallback, strip_inline_tags(fallback), extract_first_emotion(fallback), "offline_preview", None, hint

    def clear_session(self, session_id: str) -> None:
        keys = [k for k in self._sessions if k.startswith(f"{session_id}::")]
        for k in keys:
            del self._sessions[k]
