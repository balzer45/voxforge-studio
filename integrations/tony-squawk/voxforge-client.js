// Drop-in live dynamic NPC voice client for Tony Squawk's GameAudio (src/audio/Audio.js).
// Zero dependencies. Routes audio directly through GameAudio's existing speech lane,
// auto-ducking (makeRoom / lips), radio filter (wire), loudness normalization, and hush/talking state.
// If VoxForge Studio is not running locally, every call returns false immediately so the game
// falls back seamlessly to its built-in chirping/babble with zero errors or lag.

const DEFAULT_BASE = 'http://127.0.0.1:7860';
const HEALTH_TTL_MS = 15000;
const MAX_CACHE = 48;

function defaultLoudness(d) {
  let peak = 0, sum = 0, n = 0;
  for (let i = 0; i < d.length; i++) {
    const a = Math.abs(d[i]);
    if (a > peak) peak = a;
    if (a > 0.01) { sum += a * a; n++; }
  }
  return n ? Math.min(4, 0.17 / Math.sqrt(sum / n), 1.25 / peak) : 1;
}

function base64ToArrayBuffer(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes.buffer;
}

/**
 * Create a live VoxForge bridge attached to a Tony Squawk GameAudio instance.
 * @param {object} gameAudio - Instance of GameAudio from src/audio/Audio.js
 * @param {object} [opts]
 * @param {string} [opts.baseUrl='http://127.0.0.1:7860'] - Local VoxForge server URL
 * @param {string} [opts.engine='realtime'] - 'realtime' (fast CPU ~2x RT) or 'studio_hq'
 * @param {number} [opts.timeoutMs=8000] - Request timeout before falling back to chirps
 * @param {function} [opts.loudnessFn] - Optional GameAudio loudness() helper
 */
export function createVoxForgeBridge(gameAudio, opts = {}) {
  const baseUrl = (opts.baseUrl ?? DEFAULT_BASE).replace(/\/+$/, '');
  const defaultEngine = opts.engine ?? 'realtime';
  const timeoutMs = opts.timeoutMs ?? 8000;
  const loudnessFn = opts.loudnessFn ?? defaultLoudness;

  let lastCheckAt = 0;
  let alive = false;
  let checking = null;
  const cache = new Map(); // key -> Promise<AudioBuffer|null>

  const keyFor = (speaker, text, emotion, engine, env) =>
    `${speaker}|${emotion ?? ''}|${engine}|${env ?? ''}|${text.trim()}`;

  async function isOnline(force = false) {
    const now = Date.now();
    if (!force && lastCheckAt && now - lastCheckAt < HEALTH_TTL_MS) return alive;
    if (checking) return checking;
    checking = (async () => {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 900);
        const r = await fetch(`${baseUrl}/api/health`, { signal: ctrl.signal });
        clearTimeout(timer);
        alive = r.ok;
      } catch {
        alive = false;
      } finally {
        lastCheckAt = Date.now();
        checking = null;
      }
      return alive;
    })();
    return checking;
  }

  function fetchBuffer(speaker, text, { emotion, engine = defaultEngine, environment, intensity = 0.75 } = {}) {
    if (!gameAudio?.ctx || !text?.trim()) return null;
    const key = keyFor(speaker, text, emotion, engine, environment);
    if (cache.has(key)) {
      const hit = cache.get(key);
      cache.delete(key);
      cache.set(key, hit);
      return hit;
    }

    const promise = (async () => {
      const ok = await isOnline();
      if (!ok) return null;
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), timeoutMs);
        const r = await fetch(`${baseUrl}/api/game/speak`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          signal: ctrl.signal,
          body: JSON.stringify({
            speaker,
            text,
            emotion: emotion ?? null,
            emotion_intensity: intensity,
            engine,
            environment: environment ?? null,
            output_format: 'wav',
            use_cache: true,
          }),
        });
        clearTimeout(timer);
        if (!r.ok) return null;
        const arr = await r.arrayBuffer();
        const buf = await gameAudio.ctx.decodeAudioData(arr);
        buf.level = loudnessFn(buf.getChannelData(0));
        return buf;
      } catch {
        return null;
      }
    })();

    cache.set(key, promise);
    if (cache.size > MAX_CACHE) cache.delete(cache.keys().next().value);
    return promise;
  }

  function playBuffer(bufPromise, { who = 'story', wire = false, then, after = false, rate = 1 } = {}) {
    if (!bufPromise || !gameAudio?.ctx) return false;
    const L = (gameAudio.lips ??= new Map());
    if (after && gameAudio.talking?.(who)) {
      L.get(who).nextBuf = [bufPromise, { who, wire, then, rate }];
      return true;
    }

    gameAudio.hush?.(who);
    const me = { on: true };
    L.set(who, me);

    bufPromise.then((buf) => {
      if (L.get(who) !== me) return;
      if (!buf) {
        me.on = false;
        then?.(0);
        return;
      }
      const x = gameAudio.ctx;
      const s = x.createBufferSource();
      const g = x.createGain();
      s.buffer = buf;
      g.gain.value = buf.level ?? 1;
      if (rate !== 1) s.playbackRate.value = rate;
      me.s = s;

      // Exact same radio bandpass chain as GameAudio.say({ wire: true })
      let to = s;
      if (wire) {
        for (const [type, f] of [['highpass', 420], ['lowpass', 3000]]) {
          const q = x.createBiquadFilter();
          q.type = type;
          q.frequency.value = f;
          to.connect(q);
          to = q;
        }
      }
      to.connect(g);
      g.connect(gameAudio.lanes.speech);

      s.onended = () => {
        me.on = false;
        if (L.get(who) === me && me.nextBuf) {
          const [nextP, nextOpts] = me.nextBuf;
          me.nextBuf = null;
          playBuffer(nextP, nextOpts);
        }
      };
      s.start();
      then?.(buf.duration / rate);
    });
    return true;
  }

  return {
    isOnline,
    /** Pre-generate and decode the next line into memory so playback starts instantly. */
    prefetch(speaker, text, options = {}) {
      return fetchBuffer(speaker, text, options);
    },
    /** Speak any dynamic line live using Tony Squawk cast keys (e.g., 'nana', 'greg', 'x-rex', 'tony'). */
    speak(speaker, text, options = {}) {
      if (gameAudio.spoken === false || !gameAudio.ctx || !text?.trim()) return false;
      const bufP = fetchBuffer(speaker, text, options);
      if (!bufP) return false;
      return playBuffer(bufP, options);
    },
    /** Send player text + live game context to an NPC, get an in-character reply, and speak it immediately. */
    async chat(speaker, message, { context = null, sessionId = 'tony-squawk', wire = false, who = 'story', engine = defaultEngine, then } = {}) {
      const ok = await isOnline();
      if (!ok || !gameAudio?.ctx) return null;
      try {
        const r = await fetch(`${baseUrl}/api/game/npc-reply`, {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({
            speaker,
            message,
            context,
            session_id: sessionId,
            engine,
            speak: true,
          }),
        });
        if (!r.ok) return null;
        const data = await r.json();
        if (data.audio_b64) {
          const buf = await gameAudio.ctx.decodeAudioData(base64ToArrayBuffer(data.audio_b64));
          buf.level = loudnessFn(buf.getChannelData(0));
          playBuffer(Promise.resolve(buf), { who, wire, then });
        }
        return data;
      } catch {
        return null;
      }
    },
  };
}

/**
 * Convenience helper: attach `speakLive`, `prefetchLive`, and `chatLive` onto a GameAudio instance.
 */
export function attachVoxForge(gameAudio, opts = {}) {
  const bridge = createVoxForgeBridge(gameAudio, opts);
  gameAudio.voxforge = bridge;
  gameAudio.speakLive = (speaker, text, options) => bridge.speak(speaker, text, options);
  gameAudio.prefetchLive = (speaker, text, options) => bridge.prefetch(speaker, text, options);
  gameAudio.chatLive = (speaker, message, options) => bridge.chat(speaker, message, options);
  return bridge;
}
