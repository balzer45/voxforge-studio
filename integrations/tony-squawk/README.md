# Tony Squawk — Live Dynamic NPC Voice Integration Guide

This folder gives you a **zero-breaking-change, $0 local live voice kit** built specifically for **Tony Squawk** (`src/audio/Audio.js` + all **100 cast keys** in `tools/cast.mjs` + `tony`/`radio` aliases).

> **Note:** Nothing inside the Tony Squawk folder was modified — this kit is cleanly packaged here so you can drop it in whenever you're ready!

---

## What's Included
- **`cast-map.json`** — Complete 100-character casting map (`nana`, `pickles`, `al`, `greg`, `joan`, `duke`, `contessa`, `phoenix`, `rita`, `homer`, `owl`, `lou`, `mae`, `chick`, `narrator`, `gill`, `p1`–`p4`, all hangout NPCs, trivia hosts `x-rex`/`x-pip2`, Murder Most Fowl cast, booth casters `x-hank`/`x-birdie`/`x-roz`/`x-horn`, `x-santa`, `s0`–`s3`, etc.) plus `tony` / `radio` / `wayward` / `crumple` aliases.
- **`voxforge-client.js`** — Zero-dependency browser ES module that plugs straight into Tony Squawk's `GameAudio` Web Audio graph (preserves the **Voices** volume slider, `loudness()`, `makeRoom()` music auto-ducking, `{ wire: true }` radio bandpass, `hush()`, `talking()`, and **falls back cleanly to chirping/babble** if VoxForge isn't running!).
- **`record-voices-free.mjs`** — Optional $0 replacement for `tools/voices.mjs` if you ever want to pre-record static `data/voice/*.mp3` files without ElevenLabs credits.

---

## 3-Step Drop-In for Live Dynamic NPC Voices

### Step 1: Run VoxForge Studio Alongside Tony Squawk
In one terminal (inside `Voice Generator`):
```bash
./start.sh
```
This serves the fast, bone-dry **Realtime Kokoro-ONNX** engine on `http://127.0.0.1:7860` with:
- **0 GPU VRAM**, ~770 MB RAM, **~2× faster than real time** on CPU
- **RAM + disk LRU caching** so repeated NPC lines return in **< 5 ms**
- **CORS pre-configured** for `http://localhost:5178`

In your second terminal (inside `tony-squawk-main`):
```bash
npm start
```

### Step 2: Drop `voxforge-client.js` into Tony Squawk (4-Line Hook)
Copy `voxforge-client.js` into Tony Squawk's `src/audio/voxforge-client.js`, then in `src/audio/Audio.js`:

```js
// Near top imports:
import { attachVoxForge } from './voxforge-client.js';

// Inside GameAudio.start(ctx), right after this.foley.warm(...):
attachVoxForge(this, { baseUrl: 'http://127.0.0.1:7860', engine: 'realtime', loudnessFn: loudness });
```

That's it! Existing tests and recordings keep working 100% unchanged.

### Step 3: Speak Any Dynamic Line Live!
Whenever Tony Squawk wants a live dynamic line (custom player bird names, dynamic commentary, race callouts, or AI hangout chat):

```js
// 1. Live line with real player name (no static recording needed!)
audio.speakLive('al', `Watch the hairpin turn, ${playerName}!`, {
  who: 'story',
  wire: true,       // automatically applies Tony Squawk's 420–3000 Hz radio bandpass!
  emotion: 'excited',
  then: (sec) => console.log(`Playing for ${sec.toFixed(1)}s`),
});

// 2. Pre-warm the next line while the current one plays (instant handoff!)
audio.prefetchLive('nana', 'There you are. Eat something. Champions eat.');

// 3. Full live AI NPC conversation (requires Ollama running locally for unscripted replies)
const reply = await audio.chatLive('pickles', 'Ready for the final race?', {
  context: { place: 'Apex', bosses_beaten: 4, player_name: playerName },
  who: 'story',
});
if (reply) console.log(reply.display_text, reply.detected_emotion);
```

And if a player launches Tony Squawk **without** VoxForge running, `audio.speakLive(...)` detects it in < 1s and gracefully falls back to Tony Squawk's built-in chirping/babble!

---

## Optional: Pre-Record Static `data/voice/*.mp3` for $0
If you also want zero-runtime MP3 files for friends who won't run VoxForge:

```bash
# Count lines (needs no key, costs $0)
node integrations/tony-squawk/record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --plan

# Record one sample per voice to audition
node integrations/tony-squawk/record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --sample

# Record specific lead characters in Studio HQ (Qwen3-TTS 1.7B)
node integrations/tony-squawk/record-voices-free.mjs --game-dir "/path/to/tony-squawk-main" --only=narrator,al,nana --engine=studio_hq --redo
```

---

## Direct HTTP Endpoints (If Calling from Anywhere Else)
- `GET http://127.0.0.1:7860/api/game/cast` — lists all 100 Tony Squawk speakers + aliases
- `POST http://127.0.0.1:7860/api/game/speak` — returns raw binary `audio/wav` (or `audio/mpeg`) bytes with `X-VoxForge-Cache: HIT|MISS`, `X-VoxForge-Duration`, `X-VoxForge-RTF`, `X-VoxForge-Voice`
- `POST http://127.0.0.1:7860/api/game/npc-reply` — returns `{ reply_text, display_text, detected_emotion, duration_s, audio_b64 }`
