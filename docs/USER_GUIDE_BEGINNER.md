# VoxForge Studio — Everyday User Guide (Beginner-Friendly)

Welcome! This guide explains how to use **VoxForge Studio** in plain English—no audio engineering, coding, or AI background needed.

VoxForge Studio is a **100% free, private, offline voice studio** that runs directly on your computer. You type words, pick a character voice and a mood, and it turns your words into clean, natural-sounding speech.

---

## 1. Opening the App

1. Open your terminal in the `Voice Generator` folder.
2. Run:
   ```bash
   ./start.sh --open
   ```
3. Your web browser will open automatically to **http://127.0.0.1:7860**.

> **Tip:** To stop the studio later, press `Ctrl + C` in the terminal window.

*(Optional)* If you want a clickable shortcut in your app menu, run `./scripts/install_desktop_app.sh` once.

---

## 2. Your First Voice Clip in 60 Seconds

Inside the **🎙️ Voice Studio** tab:

1. **Pick a voice** on the left side.
   - Use the search box or category buttons (**Games**, **Villains**, **Animated**, **Broadcast**, **Noir & Sci-Fi**, **Custom**).
   - Not sure where to start? Try **Velvet Cinema Narrator** (deep, calm movie narrator) or **Prime-Time Game Show Host** (big smiling TV host).
   - Click **▶ Audition** anytime to hear a quick sample line for that voice.
2. **Type what you want them to say** in the **Performance Script** box.
3. **Pick a Primary Emotion** (like *Neutral*, *Excited*, *Joyful*, *Angry*, *Whisper*, or *Sad*).
4. **Leave Acoustic Environment on its default** — every voice starts in a clean, echo-free studio booth so it sounds crisp right away.
5. **Click `Generate Voice`**.
   - In **2–4 seconds**, your clip appears in the **Master Monitor** with a waveform picture and plays automatically.
6. **Click `⬇ Download`** to save it as a `.wav` (best quality) or `.mp3` (smaller file for sharing).

---

## 3. Which Engine Should I Pick?

Think of the two engines like **rough sketching** vs **final painting**:

| Engine Mode | How Fast? | When to Use It |
| :--- | :--- | :--- |
| **Realtime (Kokoro-ONNX)** | **2–4 seconds** *(faster than real time)* | Testing scripts, drafting lines, quick everyday voiceovers, low memory (~770 MB RAM). |
| **Enhanced Mastering** | **2–4 seconds** | Same fast speed as Realtime, with a tiny extra studio polish boost. |
| **Studio HQ (Qwen3-TTS 1.7B)** | **35–65 seconds** per line | Final dramatic takes! Produces the most lifelike breathing, laughs, whispers, smiles, and movie-style acting. |

> **Save Memory When You're Done:** Studio HQ uses extra memory while it's loaded. When you switch back to Realtime, click the red **`Unload HQ`** button in the top-right bar to free that memory immediately.

---

## 4. Directing Emotion Like a Movie Director (Inline Tags)

You don't have to stick to just one mood for a whole paragraph. Click any tag chip above the script box—or type it right inside your sentence—to change the mood mid-line!

### Favorite Tags
- **Moods:** `[excited]` `[joyful]` `[angry]` `[menacing]` `[sad]` `[terrified]` `[whisper]` `[heroic]` `[sarcastic]` `[tender]` `[weary]` `[mysterious]` `[commanding]` `[playful]` `[dramatic]`
- **Pauses:** `[pause 0.5s]` (half-second beat), `[pause 1.0s]` (full dramatic beat)
- **Reactions:** `[laugh]` `[chuckle]` `[sigh]` `[breath]`

### Before vs. After Example

**Plain script (flat):**
> Welcome back to the show. You just won the grand prize. Actually wait, the vault is empty.

**Directed script (alive & expressive):**
> `[excited]` Welcome back to the show! `[pause 0.3s]` `[joyful]` You just won the grand prize! `[pause 0.6s]` `[whisper]` Actually wait... the vault is empty. `[chuckle]`

### Simple Slider Cheat Sheet
- **Emotion Intensity:** How strongly the voice commits to the mood (70–85% usually sounds best).
- **Expressiveness:** Higher = bigger energy swings; lower = calmer and steadier.
- **Stability:** Keep around **70–85%** so the voice sounds consistent from take to take. *(In Studio HQ, keeping Stability at 50% or higher locks the voice so it stays the same actor across lines!)*
- **Speed Multiplier:** Leave **Use archetype cadence** checked unless you specifically want the person to talk faster or slower.
- **Pitch / Formant:** Keep at **0.0** for the cleanest, most natural human sound. Only nudge slightly (`±0.5` to `±1.5`) when inventing stylized fantasy characters.

---

## 5. Creating a Brand-New Voice (**🧬 Voice Forge**)

Think of the **Voice Forge** tab like **mixing paint colors**:

1. **Name your voice** (e.g., *Cozy Lighthouse Keeper*) and add a short tagline.
2. **Blend 2 or 3 base voices** using the sliders:
   - *Voice 1* sets the main personality (e.g., **60%** *Michael — Rich Baritone*).
   - *Voice 2* adds flavor (e.g., **40%** *George — Classic Authority*).
   - *Voice 3* is optional seasoning (e.g., **10–15%** of another voice or accent).
3. **Shape the feel (gentle tweaks sound best!):**
   - **Warmth (160 Hz):** More = deeper, cozier chest voice.
   - **Presence (3 kHz):** More = crisper and clearer for announcers.
   - **Air (8.5 kHz):** More = brighter and silkier.
   - **Speed:** Lower (~`0.88×`) for wise storytellers; higher (~`1.06×`) for upbeat hosts.
   - **Leave Pitch, Formant, Grit, and Breathiness near 0** for the cleanest zero-static sound.
4. *(Optional for Studio HQ)* Type a plain-English casting note in **Studio HQ Prompt**, like:
   > *"A warm, friendly sixty-year-old lighthouse keeper with a gentle coastal laugh and calm storytelling pace. Recorded dry in a quiet vocal booth."*
5. Click **`▶ Audition Mix`** to test it immediately.
6. Love it? Click **`Save to Library`**. Your new voice now shows up under the **Custom** button in every tab!

---

## 6. Building Multi-Character Conversations (**🎬 Scene Dialogue**)

Want two or three characters talking back and forth in one audio file?

1. Open the **🎬 Scene Dialogue** tab.
2. Click **`+ Add Line`** to add a speaker row.
3. For each line, pick:
   - **Character voice**
   - **Emotion**
   - **Dialogue text**
   - **Pause after line** (e.g., `0.35` seconds feels like natural conversation; `0.8` feels dramatic)
4. Pick **Realtime** (fast) or **Studio HQ** (cinematic) and click **`Render Full Scene`**.
5. Press play and click **`⬇ Download Scene`** to save the stitched scene as one file!

---

## 7. Quick "Voice Recipe" Cookbook

| Want This Vibe... | Best Starting Voice | Best Emotion | Best Environment |
| :--- | :--- | :--- | :--- |
| **Classic Movie Narrator** *(calm, deep, warm)* | *Velvet Cinema Narrator* | Neutral | Intimate Close-Mic |
| **Prime-Time Game Show Host** | *Prime-Time Game Show Host* | Excited | Warm Broadcast |
| **Animated Heroine** *(Disney/Pixar feel)* | *Spirited Heroine* | Joyful | Studio Vocal Booth |
| **Epic Video Game Warrior** | *Mythic War God* | Commanding | Intimate Close-Mic |
| **Sly Theatrical Villain** | *Cackling Trickster* | Sarcastic | Studio Vocal Booth |
| **Late-Night Detective** | *Hardboiled Noir* | Weary | Intimate Close-Mic |
| **Spooky Bedtime Whisper** | *Midnight Storyteller* | Whisper | Intimate Close-Mic |

*(For the biggest emotional realism, switch Engine Mode to **Studio HQ (Qwen3-TTS 1.7B)** on any recipe above!)*

---

## 8. Talking Back with AI (**💬 Character Chat**)

Open the **💬 Character Chat** tab to type a message to any character and hear them reply in voice!
- Right out of the box, it works in **Preview Mode** so you can test the flow immediately.
- To turn on **full free local AI conversations** powered by Ollama, run this once in your terminal:
  ```bash
  ./scripts/setup_character_chat.sh qwen2.5:3b
  ```
  Then refresh the page—the badge in the top corner will turn green (**Ollama Live**).

---

## 9. Quick Troubleshooting

- **I hear an echo or radio effect:** Check the **Acoustic Environment** dropdown and switch back to **Studio Vocal Booth (Dry)**, **Warm Broadcast**, or **Intimate Close-Mic**. The other presets (*Cinema Hall*, *Dark Hall*, *Tactical Radio*, *Vintage 1940s*) are optional special effects.
- **Voice sounds slightly unnatural or warbly:** Click **`Reset Controls`** so Pitch and Formant return to **`0.0 st`**.
- **Studio HQ feels slow on my laptop:** That's normal on CPU—Studio HQ generates movie-grade acting line-by-line (~35–65s). Draft fast in **Realtime** (2–4s), then re-render your favorite final lines in **Studio HQ**!
- **My computer feels low on memory after using Studio HQ:** Click **`Unload HQ`** in the top-right bar to free RAM immediately.
- **The browser didn't open automatically:** Just open [http://127.0.0.1:7860](http://127.0.0.1:7860) manually while `./start.sh` is running.
