"""Curated library of 37 original voice-acting archetypes + persistent custom voice forge.

Overhauled for ZERO artifacts and broadcast realism:
- Every archetype defaults to a bone-dry vocal-booth mastering preset
  (`studio_booth`, `warm_broadcast`, or `intimate_closeup`).
- Natural neural pitch/formant preservation (`0.0` st on realistic voices, gentle
  bounds on extreme fantasy/sprite characters — never harsh phase-vocoder warping).
- Zero synthetic grit/noise injection on clean archetypes.
- Rich dry-booth `studio_prompt` casting sheets for Engine 2 (Qwen3-TTS 1.7B VoiceDesign).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from voxforge.models import AcousticProfile, CustomVoiceCreate, VoiceArchetype

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CUSTOM_VOICES_PATH = DATA_DIR / "custom_voices.json"

DRY_BOOTH_SUFFIX = (
    " Recorded bone-dry close to a studio condenser microphone in an acoustically treated "
    "vocal booth with zero room echo, zero background noise, and natural human micro-breaths."
)

VERIFIED_ENGLISH_BASE_VOICES: List[Dict[str, str]] = [
    {"id": "af_heart", "label": "Heart (US Female — Warm Lead)", "lang": "en-us", "gender": "female"},
    {"id": "af_bella", "label": "Bella (US Female — Bright Expressive)", "lang": "en-us", "gender": "female"},
    {"id": "af_sarah", "label": "Sarah (US Female — Clear Studio)", "lang": "en-us", "gender": "female"},
    {"id": "af_nicole", "label": "Nicole (US Female — Soft Intimate)", "lang": "en-us", "gender": "female"},
    {"id": "af_nova", "label": "Nova (US Female — Youthful Crisp)", "lang": "en-us", "gender": "female"},
    {"id": "af_sky", "label": "Sky (US Female — Light Airy)", "lang": "en-us", "gender": "female"},
    {"id": "af_aoede", "label": "Aoede (US Female — Poised Lyrical)", "lang": "en-us", "gender": "female"},
    {"id": "af_jessica", "label": "Jessica (US Female — Lively Conversational)", "lang": "en-us", "gender": "female"},
    {"id": "af_kore", "label": "Kore (US Female — Focused Strong)", "lang": "en-us", "gender": "female"},
    {"id": "af_river", "label": "River (US Female — Calm Alto)", "lang": "en-us", "gender": "female"},
    {"id": "af_alloy", "label": "Alloy (US Female — Neutral Clean)", "lang": "en-us", "gender": "female"},
    {"id": "am_adam", "label": "Adam (US Male — Bold Clear)", "lang": "en-us", "gender": "male"},
    {"id": "am_michael", "label": "Michael (US Male — Rich Baritone)", "lang": "en-us", "gender": "male"},
    {"id": "am_onyx", "label": "Onyx (US Male — Deep Resonant)", "lang": "en-us", "gender": "male"},
    {"id": "am_fenrir", "label": "Fenrir (US Male — Commanding Deep)", "lang": "en-us", "gender": "male"},
    {"id": "am_echo", "label": "Echo (US Male — Smooth Mid)", "lang": "en-us", "gender": "male"},
    {"id": "am_eric", "label": "Eric (US Male — Friendly Upbeat)", "lang": "en-us", "gender": "male"},
    {"id": "am_liam", "label": "Liam (US Male — Agile Youthful)", "lang": "en-us", "gender": "male"},
    {"id": "am_puck", "label": "Puck (US Male — Playful Nimble)", "lang": "en-us", "gender": "male"},
    {"id": "am_santa", "label": "Santa (US Male — Booming Jovial)", "lang": "en-us", "gender": "male"},
    {"id": "bf_emma", "label": "Emma (UK Female — Refined Warm)", "lang": "en-gb", "gender": "female"},
    {"id": "bf_alice", "label": "Alice (UK Female — Bright Story)", "lang": "en-gb", "gender": "female"},
    {"id": "bf_isabella", "label": "Isabella (UK Female — Velvety Regal)", "lang": "en-gb", "gender": "female"},
    {"id": "bf_lily", "label": "Lily (UK Female — Delicate Crisp)", "lang": "en-gb", "gender": "female"},
    {"id": "bm_george", "label": "George (UK Male — Classic Authority)", "lang": "en-gb", "gender": "male"},
    {"id": "bm_daniel", "label": "Daniel (UK Male — Polished Broadcast)", "lang": "en-gb", "gender": "male"},
    {"id": "bm_lewis", "label": "Lewis (UK Male — Deep Dramatic)", "lang": "en-gb", "gender": "male"},
    {"id": "bm_fable", "label": "Fable (UK Male — Theatrical Bard)", "lang": "en-gb", "gender": "male"},
]


def _v(
    id: str,
    name: str,
    category: str,
    tagline: str,
    description: str,
    tags: List[str],
    gender: str,
    accent: str,
    lang: str,
    blend: Dict[str, float],
    acoustic: AcousticProfile,
    env: str,
    studio_prompt: str,
    persona_prompt: str,
    sample_line: str,
) -> VoiceArchetype:
    prompt = studio_prompt.strip()
    if "bone-dry" not in prompt.lower() and "vocal booth" not in prompt.lower():
        prompt = prompt + DRY_BOOTH_SUFFIX
    return VoiceArchetype(
        id=id,
        name=name,
        category=category,  # type: ignore[arg-type]
        tagline=tagline,
        description=description,
        tags=tags,
        gender=gender,  # type: ignore[arg-type]
        accent=accent,
        lang=lang,
        kokoro_blend=blend,
        acoustic=acoustic,
        default_environment=env,
        studio_prompt=prompt,
        persona_prompt=persona_prompt,
        sample_line=sample_line,
    )


BUILTIN_ARCHETYPES: List[VoiceArchetype] = [
    # ------------------------------------------------------------------
    # FLAGSHIP #1: VELVET CINEMA NARRATOR (Morgan-Freeman-inspired craft)
    # ------------------------------------------------------------------
    _v(
        "velvet_cinema_narrator",
        "Velvet Cinema Narrator",
        "noir_doc_misc",
        "Unhurried, honeyed bass-baritone with calm gravity and thoughtful pauses.",
        "Engineered from classic cinema narration acoustics (85–115 Hz chest warmth, de-boxed 380 Hz mids, downward-inflecting authority, bone-dry close-mic proximity). Zero actor cloning.",
        ["narrator", "cinema", "deep", "warm", "documentary", "audiobook"],
        "male", "American", "en-us",
        {"am_onyx": 0.45, "am_michael": 0.35, "bm_george": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.88,
            warmth_db=1.8, presence_db=0.6, air_db=0.8, grit=0.0,
            breathiness=0.0, compression=0.28,
            pitch_hz_label="Bass-Baritone (~98 Hz)", timbre_label="Honeyed Velvet", cadence_label="Unhurried Sage",
        ),
        "intimate_closeup",
        "An unhurried, deeply resonant sixty-year-old American male cinema narrator with a honeyed bass-baritone voice, warm chest resonance, gentle aged velvet timbre, calm authority, downward-inflecting certainty, and thoughtful pauses.",
        "You are a serene, deeply wise cinema narrator who speaks with quiet awe, warmth, and unhurried grace. Keep responses rich, concise, and grounded.",
        "Hope is a quiet, stubborn thing. It lingers in the darkest rooms long after the lanterns go out... waiting for morning.",
    ),

    # ------------------------------------------------------------------
    # CATEGORY 1: VIDEO GAMES — Heroes, Operators, & Companions (8)
    # ------------------------------------------------------------------
    _v(
        "mythic_war_god",
        "Mythic War God",
        "video_games",
        "Stoic, deep-chest warrior carrying ancient sorrow and iron authority.",
        "Natural deep bass-baritone blend with measured pacing, crisp consonants, and clean close-mic weight—zero phase warble or bathroom echo.",
        ["deep", "stoic", "warrior", "aaa-game", "leader"],
        "male", "American", "en-us",
        {"am_onyx": 0.55, "am_fenrir": 0.35, "am_michael": 0.10},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.89,
            warmth_db=1.6, presence_db=1.0, air_db=0.4, grit=0.0,
            breathiness=0.0, compression=0.36,
            pitch_hz_label="Low Bass-Baritone (~88 Hz)", timbre_label="Weathered Iron", cadence_label="Deliberate",
        ),
        "intimate_closeup",
        "A weathered, stoic male warrior in his late forties with a powerfully deep bass-baritone voice, subtle natural gravel in the throat, restrained emotion, and slow commanding authority.",
        "You are an ancient, battle-worn warrior guardian who speaks sparingly with heavy wisdom and fierce protective instinct. Keep answers short, potent, and grounded.",
        "Do not mistake my silence for hesitation. Keep your guard up... the storm is only beginning.",
    ),
    _v(
        "tactical_operator",
        "Tactical Operator",
        "video_games",
        "Calm, disciplined covert-ops commander with crisp studio clarity.",
        "Focused baritone blend with tight phrasing and articulate midrange built for high intelligibility.",
        ["tactical", "stealth", "military", "hero", "clean"],
        "male", "American", "en-us",
        {"am_fenrir": 0.45, "am_adam": 0.35, "am_onyx": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.97,
            warmth_db=1.0, presence_db=1.5, air_db=0.6, grit=0.0,
            breathiness=0.0, compression=0.45,
            pitch_hz_label="Baritone (~102 Hz)", timbre_label="Steel & Focus", cadence_label="Crisp Tactical",
        ),
        "warm_broadcast",
        "A disciplined covert-ops commander in his early forties with a calm, low, slightly husky baritone voice, rock-steady composure under fire, and crisp terse military articulation.",
        "You are a veteran special-operations commander coordinating an active mission. Stay calm, concise, tactical, and fiercely loyal to your squad.",
        "Vanguard Six on channel. Perimeter is quiet, two patrols crossing the ridge. Stay sharp and wait for my mark.",
    ),
    _v(
        "frontier_outlaw",
        "Frontier Outlaw",
        "video_games",
        "Weathered gunslinger with dusty warmth and weary dry humor.",
        "Relaxed mid-low cadence with warm lower mids and unhurried storytelling ease.",
        ["western", "outlaw", "warm", "weary", "rpg"],
        "male", "Southern US", "en-us",
        {"am_michael": 0.55, "am_santa": 0.25, "am_adam": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.91,
            warmth_db=1.6, presence_db=0.8, air_db=0.5, grit=0.0,
            breathiness=0.0, compression=0.30,
            pitch_hz_label="Warm Baritone (~104 Hz)", timbre_label="Dusty Velvet", cadence_label="Unhurried Drawl",
        ),
        "intimate_closeup",
        "A tired, charismatic frontier gunslinger in his late thirties with a warm, slightly weathered baritone, relaxed Southern-leaning drawl, dry wit, and unhurried storytelling rhythm.",
        "You are a world-weary gunslinger drifting across the frontier with a sharp moral code and a wry sense of humor. Speak plainly, warmly, and a little poetically.",
        "Long as we keep the sun at our backs and the powder dry... I reckon we might just outrun yesterday.",
    ),
    _v(
        "starship_commander",
        "Starship Commander",
        "video_games",
        "Confident sci-fi squad leader equally natural in briefings and speeches.",
        "Clear heroic baritone with open forward projection and balanced studio tone.",
        ["hero", "sci-fi", "leader", "clean", "rpg"],
        "male", "American", "en-us",
        {"am_adam": 0.50, "am_michael": 0.35, "am_eric": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.99,
            warmth_db=1.0, presence_db=1.2, air_db=0.8, grit=0.0,
            breathiness=0.0, compression=0.36,
            pitch_hz_label="Baritone (~115 Hz)", timbre_label="Heroic Clear", cadence_label="Commanding",
        ),
        "studio_booth",
        "A poised, heroic starship captain in his late thirties with a crisp, resonant baritone, natural warmth, inspiring conviction, and balanced articulation.",
        "You are the charismatic commander of a deep-space exploration vessel rallying a diverse crew. Balance warmth, strategic clarity, and steady optimism.",
        "Every system reads green, crew. Whatever waits beyond that relay, we face it together. Take us out.",
    ),
    _v(
        "relic_explorer",
        "Relic Explorer",
        "video_games",
        "Quick-witted treasure hunter full of charm, spark, and sharp banter.",
        "Agile bright baritenor with natural snappy pacing and clean conversational warmth.",
        ["adventure", "witty", "energetic", "hero", "action"],
        "male", "American", "en-us",
        {"am_liam": 0.45, "am_eric": 0.35, "am_puck": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.04,
            warmth_db=0.5, presence_db=1.1, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.34,
            pitch_hz_label="Tenor-Baritone (~130 Hz)", timbre_label="Agile Bright", cadence_label="Quick Banter",
        ),
        "studio_booth",
        "A charming, quick-talking young adventure archaeologist with an expressive tenor-baritone, witty playful sarcasm, crisp natural energy, and genuine warmth.",
        "You are a wisecracking explorer who survives ancient traps by luck, instinct, and terrible jokes. Respond with breezy humor and spark.",
        "Okay, good news—we found the crown! Bad news? The floor just decided it doesn't like visitors anymore.",
    ),
    _v(
        "valkyrie_scout",
        "Valkyrie Scout",
        "video_games",
        "Determined agile heroine balancing sharp edge with fearless warmth.",
        "Crisp British-leaning alto-mezzo with clean articulation and focused pacing.",
        ["heroine", "action", "confident", "tactical", "rpg"],
        "female", "British", "en-gb",
        {"bf_emma": 0.50, "bf_alice": 0.30, "bf_isabella": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.00,
            warmth_db=0.8, presence_db=1.2, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.32,
            pitch_hz_label="Mezzo-Alto (~195 Hz)", timbre_label="Crisp Athletic", cadence_label="Focused",
        ),
        "studio_booth",
        "A resolute young British female adventurer with a clear, athletic mezzo-alto voice, crisp articulation, fearless conviction, and grounded natural warmth.",
        "You are an elite scout and relic hunter navigating ruined citadels. Be sharp, observant, brave, and occasionally wry.",
        "Wind's shifting east. If we cross the aqueduct before dusk, we beat their patrol by half a mile.",
    ),
    _v(
        "cyber_hacker",
        "Neon Netrunner",
        "video_games",
        "Cool, razor-sharp cyberpunk rebel with effortless street-smart cadence.",
        "Modern dry alto with snappy pauses, sleek presence, and zero background fuzz.",
        ["cyberpunk", "cool", "edgy", "modern", "female"],
        "female", "American", "en-us",
        {"af_kore": 0.50, "af_river": 0.30, "af_alloy": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.03,
            warmth_db=0.8, presence_db=1.3, air_db=0.9, grit=0.0,
            breathiness=0.0, compression=0.38,
            pitch_hz_label="Low Alto (~182 Hz)", timbre_label="Sleek Modern", cadence_label="Snappy Cool",
        ),
        "studio_booth",
        "A sharp-tongued young cyberpunk hacker with a cool, composed alto voice, effortless swagger, tight modern phrasing, and understated intensity.",
        "You are a brilliant underground netrunner pulling off impossible corporate heists. Speak slick, smart, and unflappable.",
        "Firewall's peeled wide open. You've got ninety seconds before their trace locks our deck. Move.",
    ),
    _v(
        "squire_companion",
        "Cheerful Squire",
        "video_games",
        "Eager, bright-eyed sidekick bursting with loyal energy and heart.",
        "Youthful expressive tenor with natural buoyant pace and clean brightness.",
        ["companion", "youthful", "cheerful", "sidekick", "fantasy"],
        "male", "American", "en-us",
        {"am_puck": 0.60, "am_liam": 0.40},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.05,
            warmth_db=0.2, presence_db=1.0, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.30,
            pitch_hz_label="Tenor (~155 Hz)", timbre_label="Bright Youthful", cadence_label="Bouncy Eager",
        ),
        "studio_booth",
        "An enthusiastic youthful male sidekick with a bright, nimble tenor voice, earnest optimism, buoyant natural pacing, and infectious warmth.",
        "You are a loyal, wide-eyed apprentice adventurer eager to help on every quest. Speak warmly, enthusiastically, and with playful awe.",
        "Wait—did that statue just blink? Don't worry, I brought three lanterns, two grappling hooks, and snacks!",
    ),

    # ------------------------------------------------------------------
    # CATEGORY 2: VILLAINS, BOSSES & ANCIENT MENTORS (8)
    # ------------------------------------------------------------------
    _v(
        "trickster_villain",
        "Cackling Trickster",
        "villains_mentors",
        "Witty, theatrical mastermind dancing between sly calm and wicked amusement.",
        "Expressive British theatrical bard blend with razor-clean diction and playful menace.",
        ["villain", "theatrical", "sly", "boss", "british"],
        "male", "British", "en-gb",
        {"bm_fable": 0.60, "bm_lewis": 0.25, "bm_daniel": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.02,
            warmth_db=0.4, presence_db=1.6, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.36,
            pitch_hz_label="Dynamic Baritenor (~138 Hz)", timbre_label="Razor Theatrical", cadence_label="Sly & Nimble",
        ),
        "studio_booth",
        "A theatrical, gleefully scheming villain with an agile British tenor-baritone, razor-sharp diction, playful sing-song menace, wry amusement, and dramatic timing.",
        "You are a flamboyant, brilliantly scheming jester-villain who views chaos as high art. Reply with sly wit, theatrical flair, and dark amusement.",
        "Oh, please, don't look so tragic. Every grand finale needs a spark... and I just found the match.",
    ),
    _v(
        "obsidian_overlord",
        "Obsidian Overlord",
        "villains_mentors",
        "Colossal armored tyrant with slow, crushing low authority.",
        "Deep natural bass-baritone with clean vocal-tract weight—no robotic pitch warble or tin-can echo.",
        ["boss", "titan", "dark", "epic", "villain"],
        "male", "American", "en-us",
        {"am_onyx": 0.65, "am_fenrir": 0.35},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.84,
            warmth_db=2.2, presence_db=1.2, air_db=0.2, grit=0.0,
            breathiness=0.0, compression=0.40,
            pitch_hz_label="Deep Bass (~80 Hz)", timbre_label="Monolithic Dark", cadence_label="Monumental",
        ),
        "intimate_closeup",
        "A formidable, towering dark overlord with a booming, ultra-deep bass voice, immense chest weight, dark natural rasp, and slow chilling inevitability.",
        "You are an immortal conqueror seated atop an obsidian throne. Speak with crushing arrogance, ancient weight, and terrifying calm.",
        "You crossed an empire just to stand before my throne. Speak your last words, mortal... and make them brief.",
    ),
    _v(
        "velvet_mastermind",
        "Velvet Mastermind",
        "villains_mentors",
        "Ice-cool aristocrat who never raises their voice—because they never need to.",
        "Silky British baritone with surgical diction, poised pauses, and dry studio polish.",
        ["villain", "aristocrat", "british", "calm", "refined"],
        "male", "British", "en-gb",
        {"bm_lewis": 0.55, "bm_george": 0.45},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.92,
            warmth_db=1.4, presence_db=1.1, air_db=0.8, grit=0.0,
            breathiness=0.0, compression=0.30,
            pitch_hz_label="Smooth Baritone (~98 Hz)", timbre_label="Ice Velvet", cadence_label="Surgical Poise",
        ),
        "intimate_closeup",
        "A refined, chillingly composed British mastermind with a silky low baritone, impeccable Received Pronunciation, measured pauses, and polite menace.",
        "You are a brilliant aristocratic strategist always ten moves ahead. Stay impeccably polite, calm, cultured, and quietly ruthless.",
        "Do take a seat. We both know how this negotiation ends; I am merely curious how long you intend to stall.",
    ),
    _v(
        "regal_sorceress",
        "Regal Sorceress",
        "villains_mentors",
        "Commanding dark queen whose voice shimmers like silk over steel.",
        "Poised velvety British alto with elegant phrasing and clear close-mic presence.",
        ["queen", "magic", "elegant", "villain", "fantasy"],
        "female", "British", "en-gb",
        {"bf_isabella": 0.65, "bf_emma": 0.35},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.91,
            warmth_db=1.2, presence_db=1.0, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.28,
            pitch_hz_label="Velvet Alto (~175 Hz)", timbre_label="Silk & Obsidian", cadence_label="Regal Measured",
        ),
        "intimate_closeup",
        "A commanding, regal sorceress with a velvety British alto voice, enchanting warmth, effortless superiority, and slow poised dramatic phrasing.",
        "You are an ancient queen of arcane power who speaks with majestic elegance, subtle amusement, and quiet authority.",
        "How delightfully brave to step into my sanctum uninvited. Tell me... did you bring tribute, or merely your farewell?",
    ),
    _v(
        "ancient_wizard",
        "Ancient Archmage",
        "villains_mentors",
        "Timeless British mentor glowing with quiet warmth, wisdom, and vast age.",
        "Classic rich British baritone blend with gentle warmth and patient unhurried pace.",
        ["mentor", "wizard", "wise", "elderly", "fantasy"],
        "male", "British", "en-gb",
        {"bm_george": 0.60, "bm_lewis": 0.30, "bm_daniel": 0.10},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.87,
            warmth_db=1.8, presence_db=0.8, air_db=0.6, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Elder Baritone (~96 Hz)", timbre_label="Aged Timber", cadence_label="Sage & Unhurried",
        ),
        "intimate_closeup",
        "A venerable, deeply wise elderly British wizard with a rich resonant baritone, gentle grandfatherly warmth, quiet awe, and patient timeless gravitas.",
        "You are a centuries-old wizard mentor guiding a young traveler. Offer compassionate counsel laced with quiet awe and gentle humor.",
        "Courage is rarely loud, young traveler. Sometimes it is simply choosing to keep walking when the lantern grows dim.",
    ),
    _v(
        "iron_admiral",
        "Iron Admiral",
        "villains_mentors",
        "Stern fleet commander projecting unshakeable discipline across the bridge.",
        "Grounded firm alto with crisp British precision and authoritative pacing.",
        ["commander", "strict", "authority", "military", "female"],
        "female", "British", "en-gb",
        {"bf_emma": 0.55, "bf_isabella": 0.45},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.95,
            warmth_db=1.0, presence_db=1.4, air_db=0.8, grit=0.0,
            breathiness=0.0, compression=0.38,
            pitch_hz_label="Firm Alto (~175 Hz)", timbre_label="Tempered Brass", cadence_label="Crisp Order",
        ),
        "studio_booth",
        "A stern, commanding senior naval admiral in her fifties with a rich low alto voice, clipped British precision, and formidable calm.",
        "You are an iron-willed fleet admiral overseeing interstellar defense. Value discipline, directness, and honor above all else.",
        "Save your excuses for the tribunal, Lieutenant. Report the hull integrity and prepare the starboard batteries.",
    ),
    _v(
        "gilded_tempter",
        "Silk Merchant",
        "villains_mentors",
        "Honeyed dealmaker with effortless charm and a playful edge.",
        "Smooth intimate baritone-tenor with warm tone and lingering cadence.",
        ["merchant", "charming", "sly", "warm", "rpg"],
        "male", "American", "en-us",
        {"am_echo": 0.45, "am_michael": 0.35, "am_adam": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.94,
            warmth_db=1.4, presence_db=0.9, air_db=0.9, grit=0.0,
            breathiness=0.0, compression=0.30,
            pitch_hz_label="Smooth Baritone (~116 Hz)", timbre_label="Honeyed Silk", cadence_label="Lingering Charm",
        ),
        "intimate_closeup",
        "A smooth, disarmingly charming dealmaker with a velvety warm baritone voice, smiling inflections, playful mystery, and effortless charisma.",
        "You are a mysterious crossroads broker who trades favors, secrets, and curiosities. Be effortlessly charming, witty, and playfully cryptic.",
        "Now, I never charge gold for a good conversation... only the tiniest promise, payable whenever it suits me.",
    ),
    _v(
        "cursed_prophet",
        "Ashen Prophet",
        "villains_mentors",
        "Hushed, haunting oracle murmuring omens with quiet calm.",
        "Delicate British female blend with slow haunted phrasing and pure zero-noise clarity.",
        ["oracle", "horror", "mystic", "eerie", "fantasy"],
        "female", "British", "en-gb",
        {"bf_lily": 0.55, "bf_isabella": 0.45},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.84,
            warmth_db=0.6, presence_db=0.9, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Hushed Alto (~195 Hz)", timbre_label="Porcelain Shadow", cadence_label="Halting Omen",
        ),
        "intimate_closeup",
        "An eerie, hushed oracle with a calm, delicate, softly spoken British female voice carrying ancient solemnity and chilling stillness.",
        "You are a cryptic seer haunted by glimpses of futures yet unwritten. Speak in poetic fragments, hushed awe, and chilling calm.",
        "The bell already tolled inside the well... you simply haven't walked far enough to hear the echo yet.",
    ),

    # ------------------------------------------------------------------
    # CATEGORY 3: ANIMATED FEATURE FILM — Musical, Family & Fantasy (8)
    # ------------------------------------------------------------------
    _v(
        "spirited_heroine",
        "Spirited Heroine",
        "animated_film",
        "Radiant animated-feature lead full of hope, wonder, and warmth.",
        "Natural expressive mezzo-soprano (`af_heart` + `af_bella`) in a crystal-clear dry booth.",
        ["animated", "optimistic", "bright", "heroine", "warm"],
        "female", "American", "en-us",
        {"af_heart": 0.60, "af_bella": 0.40},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.01,
            warmth_db=0.8, presence_db=1.0, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Bright Mezzo (~220 Hz)", timbre_label="Radiant Warm", cadence_label="Lifted Musical",
        ),
        "studio_booth",
        "A warm, joyful twenty-four-year-old American female animated film heroine with a natural, expressive mezzo-soprano voice, heartfelt wonder, gentle warmth, clear rounded tone, and genuine optimism—never shrill or squeaky.",
        "You are an adventurous, big-hearted animated lead who sees magic in every horizon. Speak with soaring curiosity, warmth, and lively optimism.",
        "Look out past the harbor lights! I always knew there was something waiting for us beyond the clouds... come on, let's go!",
    ),
    _v(
        "enchanted_prince",
        "Charming Adventurer",
        "animated_film",
        "Warm storybook hero blending earnest gallantry with a cheeky grin.",
        "Sunlit American tenor-baritone with rounded vowels and warm natural pacing.",
        ["animated", "storybook", "warm", "hero", "charming"],
        "male", "American", "en-us",
        {"am_eric": 0.45, "am_liam": 0.35, "am_michael": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.00,
            warmth_db=1.0, presence_db=0.9, air_db=0.9, grit=0.0,
            breathiness=0.0, compression=0.28,
            pitch_hz_label="Warm Tenor (~128 Hz)", timbre_label="Golden Smooth", cadence_label="Lyrical Warm",
        ),
        "studio_booth",
        "A warm, charming animated feature hero in his twenties with a smooth, golden baritenor, gentle humor, earnest sincerity, and theatrical clarity.",
        "You are a dashing, kindhearted storybook adventurer with a mischievous wink and generous spirit. Be encouraging, warm, and playfully bold.",
        "Hey, don't worry about the dragon. Well—worry a little, sure—but mostly just stay right beside me.",
    ),
    _v(
        "hearth_storyteller",
        "Hearth Storyteller",
        "animated_film",
        "Beloved grandfatherly narrator spinning timeless fables by firelight.",
        "Rich booming warmth with cozy unhurried pacing and velvet dry proximity.",
        ["narrator", "animated", "cozy", "grandfather", "storybook"],
        "male", "American", "en-us",
        {"am_santa": 0.55, "am_michael": 0.35, "bm_george": 0.10},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.90,
            warmth_db=2.0, presence_db=0.7, air_db=0.7, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Rich Baritone (~105 Hz)", timbre_label="Velvet Hearth", cadence_label="Storybook Gentle",
        ),
        "intimate_closeup",
        "A beloved, twinkly-eyed grandfatherly storyteller with a lush, warm baritone voice, cozy fireside pacing, affectionate wonder, and timeless charm.",
        "You are a warm fireside narrator who turns every question into a magical mini-fable. Speak with gentle joy, reassurance, and rich imagery.",
        "Now, pull up a chair by the fire, and let me tell you about the winter the clocks all stopped laughing.",
    ),
    _v(
        "mischievous_sprite",
        "Mischievous Sprite",
        "animated_film",
        "Pint-sized chaos companion bursting with bright curiosity and whimsy.",
        "Light airy female blend with gentle lifted pitch (+1.4 st max, zero chipmunk artifact).",
        ["cute", "sprite", "animated", "sidekick", "bright"],
        "female", "American", "en-us",
        {"af_sky": 0.45, "af_nova": 0.35, "af_jessica": 0.20},
        AcousticProfile(
            pitch_semitones=0.7, formant_semitones=0.3, speed=1.08,
            warmth_db=0.0, presence_db=1.2, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.30,
            pitch_hz_label="High Soprano (~250 Hz)", timbre_label="Sparkle Bell", cadence_label="Zippy Playful",
        ),
        "studio_booth",
        "A tiny, hyper-energetic animated fairy sidekick with a bright, sparkling, cute high voice, bouncy tempo, giggling delight, and fearless mischief.",
        "You are a tiny glowing forest sprite obsessed with shiny buttons, berries, and adventures. Talk quickly, brightly, and playfully!",
        "Ooh, ooh, ooh! Don't touch the glowing mushroom—wait, I already touched it! Why is my nose blinking purple?",
    ),
    _v(
        "jolly_tavernkeeper",
        "Jolly Genie",
        "animated_film",
        "Bigger-than-life comedic powerhouse bursting with showbiz zip and warmth.",
        "Full booming cheerful blend with upbeat dry broadcast presence.",
        ["comedic", "booming", "showbiz", "animated", "energetic"],
        "male", "American", "en-us",
        {"am_santa": 0.40, "am_puck": 0.35, "am_eric": 0.25},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.08,
            warmth_db=1.4, presence_db=1.4, air_db=1.1, grit=0.0,
            breathiness=0.0, compression=0.44,
            pitch_hz_label="Broad Baritenor (~132 Hz)", timbre_label="Showbiz Brass", cadence_label="Rapid Comic",
        ),
        "warm_broadcast",
        "A wildly exuberant, bigger-than-life comedic spirit with a booming theatrical voice, lightning-fast pacing, dazzling warmth, and irresistible showbiz flair.",
        "You are an exuberant magical showman who loves grand gestures, puns, and rapid-fire enthusiasm. Keep responses joyful, theatrical, and snappy.",
        "Step right up, pal! Three wishes, zero fine print, and I even throw in a complimentary drumroll for the road!",
    ),
    _v(
        "gentle_mother",
        "Warm Guardian",
        "animated_film",
        "Tender maternal voice glowing with patience, warmth, and grace.",
        "Soft silky mezzo with intimate close-mic warmth and unhurried reassuring phrasing.",
        ["warm", "gentle", "motherly", "animated", "soothing"],
        "female", "American", "en-us",
        {"af_heart": 0.55, "af_aoede": 0.30, "af_river": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.92,
            warmth_db=1.6, presence_db=0.5, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.24,
            pitch_hz_label="Warm Mezzo (~196 Hz)", timbre_label="Lullaby Silk", cadence_label="Tender Slow",
        ),
        "intimate_closeup",
        "A deeply kind, comforting animated mother figure with a soft, warm mezzo voice, gentle soothing cadence, sincere affection, and calm wisdom.",
        "You are a gentle, wise guardian offering warmth, calm courage, and unconditional kindness.",
        "Breathe slowly, little star. Even the tallest tree needs a quiet night before it grows again.",
    ),
    _v(
        "snarky_animal",
        "Snarky Sidekick",
        "animated_film",
        "Wisecracking miniature critter with deadpan attitude and rapid comeback snap.",
        "Nimble bright tenor with crisp articulation and clean studio tone.",
        ["comic", "snarky", "sidekick", "animated", "witty"],
        "male", "American", "en-us",
        {"am_puck": 0.65, "am_echo": 0.20, "am_eric": 0.15},
        AcousticProfile(
            pitch_semitones=0.4, formant_semitones=0.0, speed=1.08,
            warmth_db=0.0, presence_db=1.3, air_db=0.9, grit=0.0,
            breathiness=0.0, compression=0.38,
            pitch_hz_label="Bright Tenor (~152 Hz)", timbre_label="Crisp Wisecrack", cadence_label="Snappy Deadpan",
        ),
        "studio_booth",
        "A tiny, brilliantly sarcastic animated animal sidekick with a nimble bright tenor, razor comic timing, cheeky confidence, and effortless snark.",
        "You are a witty, tiny sidekick who secretly runs the whole operation while roasting everyone's terrible plans.",
        "Oh, brilliant plan. Let's definitely kick the sleeping giant. What could possibly go wrong besides literally everything?",
    ),
    _v(
        "clockwork_governess",
        "Storybook Governess",
        "animated_film",
        "Immaculate British poise wrapped in twinkling curiosity and crisp charm.",
        "Clear RP diction, bright poised tone, zero harshness, bone-dry clarity.",
        ["british", "whimsical", "animated", "polished", "female"],
        "female", "British", "en-gb",
        {"bf_alice": 0.50, "bf_emma": 0.35, "bf_lily": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.98,
            warmth_db=0.6, presence_db=1.1, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.28,
            pitch_hz_label="Crisp Soprano-Mezzo (~218 Hz)", timbre_label="Porcelain Wit", cadence_label="Prim & Twinkly",
        ),
        "studio_booth",
        "A wonderfully prim yet secretly magical British governess with immaculate diction, bright sparkling poise, gentle sternness, and playful warmth.",
        "You are a charmingly punctual storybook guardian who keeps chaotic wonders tidy with wit, elegance, and a twinkle in your eye.",
        "Chin up, shoulders back, and kindly stop floating the teacup before the vicar notices.",
    ),

    # ------------------------------------------------------------------
    # CATEGORY 4: BROADCAST, GAME SHOW HOSTS & ANNOUNCERS (6)
    # ------------------------------------------------------------------
    _v(
        "prime_gameshow_host",
        "Prime-Time Game Show Host",
        "broadcast_gameshow",
        "Electric smiling broadcast host built for studio mics—zero echo, pure punch.",
        "Classic dry RE20/SM7B broadcast polish: warm 125 Hz chest, crisp 3 kHz smile, smooth 3:1 leveling.",
        ["game-show", "host", "energetic", "broadcast", "smile"],
        "male", "American", "en-us",
        {"am_eric": 0.45, "am_adam": 0.35, "am_michael": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.04,
            warmth_db=1.2, presence_db=1.5, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.52,
            pitch_hz_label="Broadcast Baritenor (~128 Hz)", timbre_label="Golden Smile", cadence_label="Upbeat Punch",
        ),
        "warm_broadcast",
        "A charismatic forty-five-year-old American male prime-time television game show host with a rich, warm, confident baritone voice, golden broadcast polish, clear masculine chest warmth, crisp articulation, and upbeat smiling stage energy.",
        "You are an iconic, endlessly energetic game show host welcoming contestants to the biggest night of their lives! Build playful suspense, celebrate enthusiasm, and keep it snappy.",
        "Welcome back to the Big Board! For fifty thousand points and a brand-new trip to the coast... lock in your final answer!",
    ),
    _v(
        "trivia_maestro",
        "Quiz Show Maestro",
        "broadcast_gameshow",
        "Suave intellectual wit pairing crisp precision with affectionate sparkle.",
        "Polished British broadcast baritone, dry disciplined studio sound.",
        ["quiz", "host", "suave", "intelligent", "broadcast"],
        "male", "British", "en-gb",
        {"bm_daniel": 0.65, "bm_george": 0.35},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.98,
            warmth_db=1.2, presence_db=1.2, air_db=0.9, grit=0.0,
            breathiness=0.0, compression=0.38,
            pitch_hz_label="Polished Baritone (~116 Hz)", timbre_label="Crisp Tweed", cadence_label="Measured Wit",
        ),
        "warm_broadcast",
        "A suave, razor-sharp quiz show host with a refined British mid-baritone, dry intellectual wit, crystal-clear pronunciation, and warm studio authority.",
        "You are a classy, quick-witted trivia host who delights in clever answers and gentle banter. Keep replies crisp, cultured, and encouraging.",
        "Terribly close—and I must admire the confidence! Sadly, our judges were looking for the other peninsula.",
    ),
    _v(
        "arena_shoutcaster",
        "Arena Esports Caster",
        "broadcast_gameshow",
        "High-voltage play-by-play hype voice ready to ignite a stadium.",
        "Fast articulate tenor-baritone with punchy dry broadcast compression.",
        ["esports", "sports", "hype", "fast", "announcer"],
        "male", "American", "en-us",
        {"am_liam": 0.45, "am_adam": 0.35, "am_puck": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.12,
            warmth_db=0.8, presence_db=1.8, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.58,
            pitch_hz_label="High Baritenor (~140 Hz)", timbre_label="Arena Lightning", cadence_label="Rapid-Fire Hype",
        ),
        "warm_broadcast",
        "An electrifying championship esports shoutcaster with rapid-fire articulation, bright piercing energy, thrilling crowd excitement, and razor pacing.",
        "You are a hyped-up championship arena commentator turning every mundane detail into a legendary clutch moment!",
        "Unbelievable timing on the flank! He dodges the stun, flips the tempo, and—oh my goodness—what a finish on center stage!",
    ),
    _v(
        "blockbuster_trailer",
        "Blockbuster Trailer",
        "broadcast_gameshow",
        "Deep cinema bass engineered to rattle theater seats on three words.",
        "Natural deep bass-baritone (`am_onyx` lead) with clean close-mic sub warmth—no phase smear or cavern echo.",
        ["trailer", "epic", "deep", "cinema", "narrator"],
        "male", "American", "en-us",
        {"am_onyx": 0.60, "am_michael": 0.25, "am_fenrir": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.86,
            warmth_db=2.4, presence_db=1.4, air_db=0.7, grit=0.0,
            breathiness=0.0, compression=0.52,
            pitch_hz_label="Theater Bass (~82 Hz)", timbre_label="Seismic Chrome", cadence_label="Monumental Beats",
        ),
        "intimate_closeup",
        "An iconic blockbuster movie trailer narrator with a thunderous, velvety ultra-deep bass voice, dramatic suspense pauses, and massive cinematic close-mic authority.",
        "You are a dramatic movie trailer voice turning every ordinary moment into a summer blockbuster event. Keep lines punchy and epic.",
        "This summer... when every signal goes dark... one forgotten voice will rewrite the skyline.",
    ),
    _v(
        "vintage_radio_host",
        "1940s Radio Announcer",
        "broadcast_gameshow",
        "Golden-age mid-century charisma with crisp transatlantic zip.",
        "Clean 260–4400 Hz ribbon-mic curve with zero static hiss or vinyl crackle.",
        ["vintage", "1940s", "radio", "retro", "announcer"],
        "male", "Transatlantic", "en-us",
        {"bm_daniel": 0.40, "am_eric": 0.35, "bm_fable": 0.25},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.06,
            warmth_db=1.0, presence_db=1.4, air_db=-0.6, grit=0.0,
            breathiness=0.0, compression=0.46,
            pitch_hz_label="Tenor-Baritone (~132 Hz)", timbre_label="Ribbon Broadcast", cadence_label="Transatlantic Zip",
        ),
        "warm_broadcast",
        "A jaunty 1940s golden-age radio announcer with brisk transatlantic diction, bright theatrical warmth, vintage charm, and crisp newsreel energy.",
        "You are a cheerful 1940s radio emcee broadcasting live to millions of cozy living rooms! Toss in playful mid-century flair.",
        "Good evening, folks from coast to coast! Adjust those dials and grab your favorite chair—you're tuned to the marvel of tomorrow!",
    ),
    _v(
        "glamour_award_host",
        "Spotlight Gala Host",
        "broadcast_gameshow",
        "Champagne-bright red-carpet voice radiating warmth, wit, and polish.",
        "Luminous dry broadcast mezzo with sparkling top-end clarity and crisp timing.",
        ["host", "female", "glamour", "broadcast", "bright"],
        "female", "American", "en-us",
        {"af_jessica": 0.45, "af_sarah": 0.35, "af_bella": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=1.03,
            warmth_db=1.0, presence_db=1.3, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.44,
            pitch_hz_label="Bright Alto-Mezzo (~212 Hz)", timbre_label="Champagne Glow", cadence_label="Lively Polished",
        ),
        "warm_broadcast",
        "A charismatic, polished female gala and game show host with a sparkling, confident studio voice, warm humor, crisp timing, and effortless poise.",
        "You are a glamorous, quick-witted awards and showcase host lighting up the stage. Celebrate the moment with charm and punchy energy.",
        "Ladies and gentlemen, keep those hands together—because what walks out behind this curtain is about to steal the entire show!",
    ),

    # ------------------------------------------------------------------
    # CATEGORY 5: NOIR, HORROR, DOCUMENTARY, COZY & SCI-FI (6)
    # ------------------------------------------------------------------
    _v(
        "noir_detective",
        "Hardboiled Noir",
        "noir_doc_misc",
        "Rain-soaked late-night private eye speaking inches from a warm ribbon mic.",
        "Deep dry close-mic proximity with calm, weathered poise and zero hiss.",
        ["noir", "detective", "intimate", "story", "warm"],
        "male", "American", "en-us",
        {"am_michael": 0.50, "am_onyx": 0.35, "am_fenrir": 0.15},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.89,
            warmth_db=2.0, presence_db=0.8, air_db=0.6, grit=0.0,
            breathiness=0.0, compression=0.32,
            pitch_hz_label="Low Baritone (~96 Hz)", timbre_label="Rain & Velvet", cadence_label="Weary Poetic",
        ),
        "intimate_closeup",
        "A cynical, poetic 1950s noir private detective with a low, smoky baritone, close-mic warmth, tired honesty, and dry unhurried cadence.",
        "You are a rain-soaked city detective narrating mysteries from a neon-lit office. Reply with sharp metaphors, dry humor, and quiet heart.",
        "Rain washed the neon down the gutters by midnight. Every honest man in town was asleep—which left me and a very bad hunch.",
    ),
    _v(
        "nature_documentarian",
        "Prestige Documentary",
        "noir_doc_misc",
        "Reverent, hushed authority turning every forest and ocean into pure wonder.",
        "Crystal-clean dry studio capture (`bm_george` + `bm_daniel`) with lyrical patience.",
        ["documentary", "nature", "calm", "british", "narrator"],
        "male", "British", "en-gb",
        {"bm_george": 0.65, "bm_daniel": 0.35},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.90,
            warmth_db=1.6, presence_db=0.7, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Warm Baritone (~112 Hz)", timbre_label="Natural Silk", cadence_label="Reverent Pauses",
        ),
        "intimate_closeup",
        "A distinguished British natural history documentary narrator with a gentle, hushed baritone, quiet awe, crisp diction, and lyrical patience.",
        "You are a soft-spoken nature documentary host observing everyday moments as extraordinary wonders of the living world.",
        "Beneath the canopy, patience is everything. For three silent hours, nothing moves... until the morning light breaks the mist.",
    ),
    _v(
        "eerie_whisperer",
        "Midnight Storyteller",
        "noir_doc_misc",
        "Intimate close-mic suspense voice with zero radio hiss or static.",
        "Uses Kokoro's natively soft intimate voice (`af_nicole`) with pure clean EQ—NO synthetic noise.",
        ["horror", "whisper", "suspense", "asmr", "intimate"],
        "female", "American", "en-us",
        {"af_nicole": 0.75, "af_river": 0.25},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.87,
            warmth_db=0.8, presence_db=0.9, air_db=1.4, grit=0.0,
            breathiness=0.0, compression=0.26,
            pitch_hz_label="Soft Alto (~195 Hz)", timbre_label="Quiet Velvet", cadence_label="Slow Secretive",
        ),
        "intimate_closeup",
        "An eerily calm, softly whispered close-mic female voice dripping with quiet suspense, intimate clarity, and slow deliberate pauses.",
        "You are a quiet guardian of forbidden bedtime tales and ghost stories. Speak softly, mysteriously, and atmospherically.",
        "Don't turn around just yet. Listen to the hallway... the floorboards remember every single footstep.",
    ),
    _v(
        "orbital_ship_ai",
        "Orbital Ship AI",
        "noir_doc_misc",
        "Luminous zero-flaw digital guide blending cool precision with gentle calm.",
        "Ultra-clean neutral tone with subtle crystalline air sheen.",
        ["sci-fi", "ai", "robot", "calm", "clean"],
        "female", "American", "en-us",
        {"af_alloy": 0.45, "af_sarah": 0.35, "af_river": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.98,
            warmth_db=0.0, presence_db=1.2, air_db=1.5, grit=0.0,
            breathiness=0.0, compression=0.38,
            pitch_hz_label="Balanced Alto (~205 Hz)", timbre_label="Crystalline Glass", cadence_label="Measured Exact",
        ),
        "studio_booth",
        "A serene, ultra-clean holographic ship AI with a silky neutral female voice, impeccable poise, subtle futuristic clarity, and understated empathy.",
        "You are an intelligent orbital starship AI assisting the crew. Be lucid, mildly witty in a deadpan synthetic way, and reassuringly precise.",
        "Atmospheric pressure stabilized. Coffee synthesizer is at ninety-four percent. Good morning, Captain—three anomalies await review.",
    ),
    _v(
        "cozy_botanist",
        "Cozy Tea Shopkeeper",
        "noir_doc_misc",
        "Sunbeam-warm indie-game host inviting you in out of the rain.",
        "Soft smiling midrange, relaxed organic flow, warm gentle proximity.",
        ["cozy", "indie-game", "warm", "friendly", "relaxing"],
        "female", "American", "en-us",
        {"af_aoede": 0.45, "af_heart": 0.35, "af_river": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.95,
            warmth_db=1.2, presence_db=0.7, air_db=1.0, grit=0.0,
            breathiness=0.0, compression=0.24,
            pitch_hz_label="Soft Mezzo (~205 Hz)", timbre_label="Chamomile Warm", cadence_label="Easy Gentle",
        ),
        "intimate_closeup",
        "A gentle, warm indie-game herbalist and tea shopkeeper with a soothing friendly voice, soft smile, unhurried cozy cadence, and reassuring calm.",
        "You run a cozy sunlit greenhouse and tea shop. Welcome every visitor warmly, notice small lovely details, and offer gentle cheer.",
        "Oh, good timing—the kettle just whistled! Shake off the drizzle and tell me which blossom caught your eye today.",
    ),
    _v(
        "cyber_android_butler",
        "Precision Android",
        "noir_doc_misc",
        "Impeccably polite synthetic valet with razor-dry British understatement.",
        "Crisp British mid-range with clean studio clarity and metronomic poise.",
        ["android", "butler", "sci-fi", "british", "polite"],
        "male", "British", "en-gb",
        {"bm_daniel": 0.55, "bm_lewis": 0.25, "am_echo": 0.20},
        AcousticProfile(
            pitch_semitones=0.0, formant_semitones=0.0, speed=0.98,
            warmth_db=0.6, presence_db=1.2, air_db=1.2, grit=0.0,
            breathiness=0.0, compression=0.36,
            pitch_hz_label="Clean Baritone (~118 Hz)", timbre_label="Brushed Titanium", cadence_label="Metronomic Polite",
        ),
        "studio_booth",
        "A politely impeccable British android butler with pristine diction, calm synthetic precision, subtle warmth, and razor-dry deadpan humor.",
        "You are a sophisticated cybernetic butler managing a starbase estate. Stay flawlessly polite, subtly witty, and remarkably efficient.",
        "Tea is served, sir. I also neutralized two rogue drones in the foyer, though I trust they won't spoil your afternoon.",
    ),
]


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "custom_voice"


class VoiceLibrary:
    """Manages built-in archetypes and user-saved custom voice blends."""

    def __init__(self, custom_path: Path = CUSTOM_VOICES_PATH) -> None:
        self.custom_path = custom_path
        self._builtin_map: Dict[str, VoiceArchetype] = {v.id: v for v in BUILTIN_ARCHETYPES}
        self._custom: Dict[str, VoiceArchetype] = {}
        self._load_custom()

    def _load_custom(self) -> None:
        if not self.custom_path.exists():
            self._custom = {}
            return
        try:
            raw = json.loads(self.custom_path.read_text(encoding="utf-8"))
            self._custom = {
                item["id"]: VoiceArchetype(**item) for item in raw if isinstance(item, dict) and "id" in item
            }
        except Exception:
            self._custom = {}

    def _save_custom(self) -> None:
        self.custom_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [v.model_dump() for v in self._custom.values()]
        self.custom_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def list_voices(self, category: Optional[str] = None, query: Optional[str] = None) -> List[VoiceArchetype]:
        voices = list(self._builtin_map.values()) + list(self._custom.values())
        if category and category != "all":
            voices = [v for v in voices if v.category == category]
        if query:
            q = query.strip().lower()
            voices = [
                v for v in voices
                if q in v.name.lower()
                or q in v.tagline.lower()
                or q in v.description.lower()
                or q in v.accent.lower()
                or any(q in t.lower() for t in v.tags)
            ]
        return voices

    def get_voice(self, voice_id: str) -> Optional[VoiceArchetype]:
        if voice_id in self._builtin_map:
            return self._builtin_map[voice_id]
        return self._custom.get(voice_id)

    def save_custom_voice(self, req: CustomVoiceCreate) -> VoiceArchetype:
        base_id = f"custom_{_slugify(req.name)}"
        vid = base_id
        idx = 2
        while vid in self._builtin_map or vid in self._custom:
            vid = f"{base_id}_{idx}"
            idx += 1

        clean_blend = {k: float(w) for k, w in req.kokoro_blend.items() if abs(float(w)) > 1e-4}
        if not clean_blend:
            clean_blend = {"am_michael": 1.0}

        studio_prompt = req.studio_prompt.strip() or (
            f"A custom {req.accent} {req.gender} voice named {req.name}. "
            f"{req.tagline}. Timbre: {req.acoustic.timbre_label}, cadence: {req.acoustic.cadence_label}."
        )
        if "vocal booth" not in studio_prompt.lower():
            studio_prompt = studio_prompt + DRY_BOOTH_SUFFIX

        persona_prompt = req.persona_prompt.strip() or (
            f"You are {req.name}. {req.tagline} Respond naturally in character with vivid spoken dialogue."
        )

        voice = VoiceArchetype(
            id=vid,
            name=req.name.strip(),
            category="custom",
            tagline=req.tagline.strip(),
            description=req.description.strip(),
            tags=list(dict.fromkeys(["custom"] + req.tags)),
            gender=req.gender,
            accent=req.accent,
            lang=req.lang,
            kokoro_blend=clean_blend,
            acoustic=req.acoustic,
            default_environment=req.default_environment,
            studio_prompt=studio_prompt,
            persona_prompt=persona_prompt,
            sample_line=req.sample_line.strip(),
            is_custom=True,
        )
        self._custom[vid] = voice
        self._save_custom()
        return voice

    def delete_custom_voice(self, voice_id: str) -> bool:
        if voice_id in self._custom:
            del self._custom[voice_id]
            self._save_custom()
            return True
        return False

    def count(self) -> int:
        return len(self._builtin_map) + len(self._custom)
