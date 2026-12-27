const state = {
  voices: [],
  emotions: [],
  environments: [],
  baseVoices: [],
  selectedVoice: null,
  category: "all",
  history: [],
  chatSession: "session_" + Math.random().toString(36).slice(2, 9),
};

const $ = (id) => document.getElementById(id);

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try { const d = await res.json(); detail = d.detail || detail; } catch {}
    throw new Error(detail);
  }
  return res.json();
}

function drawWaveform(peaks = []) {
  const canvas = $("waveCanvas");
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!peaks.length) {
    ctx.strokeStyle = "#253046";
    ctx.beginPath();
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.stroke();
    return;
  }

  const bars = peaks.length;
  const step = w / bars;
  const mid = h / 2;
  const grad = ctx.createLinearGradient(0, 0, w, 0);
  grad.addColorStop(0, "#f59e0b");
  grad.addColorStop(1, "#22d3ee");
  ctx.fillStyle = grad;

  for (let i = 0; i < bars; i++) {
    const amp = Math.max(0.04, peaks[i]) * (h * 0.42);
    ctx.fillRect(i * step + 1, mid - amp, Math.max(2, step - 3), amp * 2);
  }
}

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    $("statVoices").textContent = `${s.voices_count} voices`;
    $("statRam").textContent = `RAM ${Math.round(s.ram_mb)} MB`;
    const studio = s.engines.find((e) => e.id === "studio_hq");
    const rt = s.engines.find((e) => e.id === "realtime");
    $("statEngine").textContent = studio?.available
      ? (studio?.loaded ? "Kokoro + Qwen3 (Loaded)" : "Kokoro + Qwen3-TTS 1.7B Ready")
      : (rt?.available ? "Kokoro Ready (Studio HQ optional)" : "Engine Missing");
    $("btnUnloadHq").classList.toggle("hidden", !studio?.loaded);

    const ollama = s.ollama || {};
    const badge = $("ollamaBadge");
    const modelSel = $("chatModelSelect");
    const hint = $("ollamaHint");
    if (ollama.running && (ollama.models || []).length > 0) {
      badge.textContent = `Ollama Live (${ollama.models.length} model${ollama.models.length > 1 ? "s" : ""})`;
      badge.classList.add("pill-accent");
      hint.classList.add("hidden");
      const current = modelSel.value;
      modelSel.innerHTML = `<option value="">Auto-pick best</option>` +
        ollama.models.map((m) => `<option value="${m}">${m}</option>`).join("");
      if (current) modelSel.value = current;
    } else {
      badge.textContent = ollama.running ? "Ollama: No Model Pulled" : "Ollama Offline (Preview Mode)";
      badge.classList.remove("pill-accent");
      hint.textContent = ollama.running
        ? "Pull a compact model to enable live character chat: ollama pull qwen2.5:3b"
        : "Offline preview mode active. For live local AI responses run: ollama serve && ollama pull qwen2.5:3b";
      hint.classList.remove("hidden");
    }
  } catch (e) {
    console.warn("status check failed", e);
  }
}

function renderVoiceList() {
  const q = $("voiceSearch").value.trim().toLowerCase();
  const list = $("voiceList");
  const filtered = state.voices.filter((v) => {
    if (state.category !== "all" && v.category !== state.category) return false;
    if (!q) return true;
    return (
      v.name.toLowerCase().includes(q) ||
      v.tagline.toLowerCase().includes(q) ||
      v.accent.toLowerCase().includes(q) ||
      (v.tags || []).some((t) => t.toLowerCase().includes(q))
    );
  });

  if (!filtered.length) {
    list.innerHTML = `<p class="muted small" style="padding:12px;">No matching voices.</p>`;
    return;
  }

  list.innerHTML = filtered.map((v) => `
    <div class="voice-card ${state.selectedVoice?.id === v.id ? "active" : ""}" data-id="${v.id}">
      <div class="voice-card-top">
        <h4>${v.name}</h4>
        <span class="mini-tag">${v.accent}</span>
      </div>
      <p>${v.tagline}</p>
      <div class="mini-tags">
        <span class="mini-tag">${v.acoustic.pitch_hz_label}</span>
        <span class="mini-tag">${v.acoustic.timbre_label}</span>
      </div>
    </div>
  `).join("");

  list.querySelectorAll(".voice-card").forEach((el) => {
    el.addEventListener("click", () => selectVoice(el.dataset.id));
  });
}

function prettyCat(cat) {
  return ({
    video_games: "Video Games",
    villains_mentors: "Villains & Mentors",
    animated_film: "Animated Film",
    broadcast_gameshow: "Broadcast & Game Show",
    noir_doc_misc: "Noir / Doc / Sci-Fi",
    custom: "Custom Forged",
  })[cat] || cat;
}

function selectVoice(id, loadSample = false) {
  const v = state.voices.find((x) => x.id === id);
  if (!v) return;
  state.selectedVoice = v;

  $("selCategory").textContent = prettyCat(v.category);
  $("selAccent").textContent = `${v.accent} • ${v.gender}`;
  $("selPitch").textContent = v.acoustic.pitch_hz_label;
  $("selTimbre").textContent = v.acoustic.timbre_label;
  $("selCadence").textContent = v.acoustic.cadence_label;
  $("selName").textContent = v.name;
  $("selTagline").textContent = v.tagline;
  $("envSelect").value = v.default_environment;
  $("btnDeleteCustom").classList.toggle("hidden", !v.is_custom);

  if (loadSample || !$("scriptInput").value.trim()) {
    $("scriptInput").value = v.sample_line;
  }
  renderVoiceList();
}

function populateSelects() {
  $("emotionSelect").innerHTML = state.emotions
    .map((e) => `<option value="${e.id}">${e.icon} ${e.label} — ${e.description}</option>`)
    .join("");

  const envHtml = state.environments
    .map((e) => `<option value="${e.id}">${e.label}</option>`)
    .join("");
  $("envSelect").innerHTML = envHtml;
  $("forgeEnv").innerHTML = envHtml;
  $("sceneEnvSelect").innerHTML = envHtml;

  const tags = [
    "[excited]", "[joyful]", "[angry]", "[menacing]", "[whisper]", "[sad]",
    "[heroic]", "[sarcastic]", "[playful]", "[mysterious]", "[commanding]",
    "[pause 0.5s]", "[sigh]", "[breath]", "[laugh]", "[chuckle]",
  ];
  $("inlineTagBar").innerHTML = tags
    .map((t) => `<button class="tag-chip" type="button" data-tag="${t}">${t}</button>`)
    .join("");
  $("inlineTagBar").querySelectorAll(".tag-chip").forEach((b) => {
    b.addEventListener("click", () => {
      const ta = $("scriptInput");
      const start = ta.selectionStart ?? ta.value.length;
      const end = ta.selectionEnd ?? ta.value.length;
      const ins = ` ${b.dataset.tag} `;
      ta.value = ta.value.slice(0, start) + ins + ta.value.slice(end);
      ta.focus();
    });
  });

  $("chatVoiceSelect").innerHTML = state.voices
    .map((v) => `<option value="${v.id}">${v.name} (${prettyCat(v.category)})</option>`)
    .join("");

  const bvHtml = state.baseVoices
    .map((b) => `<option value="${b.id}">${b.label}</option>`)
    .join("");
  $("mixV1").innerHTML = bvHtml;
  $("mixV2").innerHTML = bvHtml;
  $("mixV3").innerHTML = `<option value="">(None)</option>` + bvHtml;
  $("mixV1").value = "am_michael";
  $("mixV2").value = "am_adam";
}

function showResult(res) {
  $("audioPlayer").src = res.audio_url;
  $("audioPlayer").play().catch(() => {});
  $("downloadLink").href = res.audio_url;
  $("downloadLink").download = res.filename;
  $("downloadLink").classList.remove("hidden");
  $("playerMetrics").textContent =
    `${res.duration_s.toFixed(2)}s audio • ${res.generation_s.toFixed(2)}s gen • RTF ${res.rtf.toFixed(2)} • ${res.engine_used} • ${Math.round(res.ram_mb)} MB`;
  if (typeof res.snr_db === "number") {
    $("qualityBadge").textContent = `CLEAN • SNR ${res.snr_db.toFixed(1)} dB • Floor ${res.noise_floor_db?.toFixed(0)} dB • ${res.clipped || 0} Clips`;
    $("qualityBadge").classList.remove("hidden");
  }
  drawWaveform(res.peaks);

  if (res.fallback_note) {
    $("fallbackBanner").textContent = res.fallback_note;
    $("fallbackBanner").classList.remove("hidden");
  } else {
    $("fallbackBanner").classList.add("hidden");
  }
}

function renderHistory() {
  const el = $("historyList");
  if (!state.history.length) {
    el.innerHTML = `<p class="muted small">No takes generated yet in this session.</p>`;
    return;
  }
  el.innerHTML = state.history.slice(0, 12).map((h) => `
    <div class="hist-item">
      <div class="hist-info">
        <strong>${h.voice_name}</strong> &bull; <span class="mini-tag">${h.emotion}</span> <span class="mini-tag">${h.environment}</span>
        <p>${h.text_preview}</p>
      </div>
      <span class="tag-hint">${h.duration_s.toFixed(1)}s</span>
      <button class="btn btn-ghost" data-play="${h.id}">▶</button>
    </div>
  `).join("");
  el.querySelectorAll("[data-play]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const item = state.history.find((x) => x.id === btn.dataset.play);
      if (item) showResult(item);
    });
  });
}

async function generateVoice(textOverride = null) {
  if (!state.selectedVoice) return;
  const text = (textOverride ?? $("scriptInput").value).trim();
  if (!text) return;

  $("btnGenerate").disabled = true;
  $("btnStream").disabled = true;
  $("genStatus").textContent = "Synthesizing...";

  try {
    const payload = {
      text,
      voice_id: state.selectedVoice.id,
      emotion: $("emotionSelect").value,
      emotion_intensity: parseFloat($("slIntensity").value),
      expressiveness: parseFloat($("slExpr").value),
      stability: parseFloat($("slStability").value),
      speed_override: $("chkSpeedAuto").checked ? null : parseFloat($("slSpeed").value),
      pitch_offset: parseFloat($("slPitch").value),
      formant_offset: parseFloat($("slFormant").value),
      environment: $("envSelect").value,
      engine: $("engineSelect").value,
      output_format: $("formatSelect").value,
    };
    const res = await api("/api/synthesize", { method: "POST", body: JSON.stringify(payload) });
    showResult(res);
    state.history.unshift(res);
    renderHistory();
    $("genStatus").textContent = `Done in ${res.generation_s.toFixed(2)}s (RTF ${res.rtf.toFixed(2)})`;
    $("statRam").textContent = `RAM ${Math.round(res.ram_mb)} MB`;
  } catch (err) {
    $("genStatus").textContent = `Error: ${err.message}`;
  } finally {
    $("btnGenerate").disabled = false;
    $("btnStream").disabled = false;
  }
}

async function streamVoice() {
  if (!state.selectedVoice) return;
  const text = $("scriptInput").value.trim();
  if (!text) return;

  $("btnGenerate").disabled = true;
  $("btnStream").disabled = true;
  $("genStatus").textContent = "Streaming chunks...";
  $("fallbackBanner").classList.add("hidden");

  try {
    const payload = {
      text,
      voice_id: state.selectedVoice.id,
      emotion: $("emotionSelect").value,
      emotion_intensity: parseFloat($("slIntensity").value),
      expressiveness: parseFloat($("slExpr").value),
      stability: parseFloat($("slStability").value),
      speed_override: $("chkSpeedAuto").checked ? null : parseFloat($("slSpeed").value),
      pitch_offset: parseFloat($("slPitch").value),
      formant_offset: parseFloat($("slFormant").value),
      environment: $("envSelect").value,
      engine: "realtime",
    };

    const res = await fetch("/api/synthesize/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    let nextTime = audioCtx.currentTime + 0.05;
    let buf = "";
    let count = 0;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split("\n\n");
      buf = parts.pop() || "";
      for (const part of parts) {
        if (!part.startsWith("data: ")) continue;
        const evt = JSON.parse(part.slice(6));
        if (evt.done) {
          $("genStatus").textContent = `Streamed ${evt.chunks} chunks!`;
          continue;
        }
        const bytes = Uint8Array.from(atob(evt.wav_b64), (c) => c.charCodeAt(0));
        const decoded = await audioCtx.decodeAudioData(bytes.buffer.slice(0));
        const src = audioCtx.createBufferSource();
        src.buffer = decoded;
        src.connect(audioCtx.destination);
        const startAt = Math.max(audioCtx.currentTime + 0.02, nextTime);
        src.start(startAt);
        nextTime = startAt + decoded.duration;
        count++;
        $("genStatus").textContent = `Playing chunk ${count} (${evt.label})...`;
      }
    }
  } catch (err) {
    $("genStatus").textContent = `Stream error: ${err.message}`;
  } finally {
    $("btnGenerate").disabled = false;
    $("btnStream").disabled = false;
  }
}

function readForgeBlend() {
  const blend = {};
  const add = (selId, wId) => {
    const k = $(selId).value;
    const w = parseFloat($(wId).value);
    if (k && w > 0.001) blend[k] = (blend[k] || 0) + w;
  };
  add("mixV1", "mixW1");
  add("mixV2", "mixW2");
  add("mixV3", "mixW3");
  return Object.keys(blend).length ? blend : { am_michael: 1.0 };
}

function readForgeAcoustic() {
  const pitch = parseFloat($("fPitch").value);
  return {
    pitch_semitones: pitch,
    formant_semitones: parseFloat($("fFormant").value),
    speed: parseFloat($("fSpeed").value),
    warmth_db: parseFloat($("fWarmth").value),
    presence_db: parseFloat($("fPres").value),
    air_db: parseFloat($("fAir").value),
    grit: parseFloat($("fGrit").value),
    breathiness: parseFloat($("fBreath").value),
    compression: parseFloat($("fComp").value),
    pitch_hz_label: pitch <= -2 ? "Deep Custom" : (pitch >= 2 ? "High Custom" : "Mid Custom"),
    timbre_label: parseFloat($("fGrit").value) > 0.25 ? "Gritty Custom" : "Forged Blend",
    cadence_label: parseFloat($("fSpeed").value) < 0.92 ? "Measured" : "Agile",
  };
}

async function auditionForge() {
  $("forgeStatus").textContent = "Rendering mix...";
  try {
    const res = await api("/api/synthesize", {
      method: "POST",
      body: JSON.stringify({
        text: $("forgeSample").value.trim() || "Testing my custom voice.",
        voice_id: state.selectedVoice?.id || "mythic_war_god",
        emotion: "neutral",
        environment: $("forgeEnv").value,
        custom_blend: readForgeBlend(),
        custom_acoustic: readForgeAcoustic(),
        custom_lang: $("forgeLang").value,
      }),
    });
    $("forgePlayer").src = res.audio_url;
    $("forgePlayer").play().catch(() => {});
    $("forgeStatus").textContent = `Ready (${res.duration_s.toFixed(1)}s, RTF ${res.rtf.toFixed(2)})`;
  } catch (e) {
    $("forgeStatus").textContent = `Error: ${e.message}`;
  }
}

async function saveForgeVoice() {
  const name = $("forgeName").value.trim();
  if (name.length < 2) {
    $("forgeStatus").textContent = "Please enter a name for your custom voice.";
    return;
  }
  try {
    const saved = await api("/api/voices/custom", {
      method: "POST",
      body: JSON.stringify({
        name,
        tagline: $("forgeTagline").value.trim() || "Custom forged voice blend",
        gender: $("forgeGender").value,
        accent: $("forgeLang").value === "en-gb" ? "British" : "American",
        lang: $("forgeLang").value,
        kokoro_blend: readForgeBlend(),
        acoustic: readForgeAcoustic(),
        default_environment: $("forgeEnv").value,
        studio_prompt: $("forgePrompt").value.trim(),
        sample_line: $("forgeSample").value.trim(),
      }),
    });
    state.voices = await api("/api/voices");
    populateSelects();
    selectVoice(saved.id, true);
    $("forgeStatus").textContent = `Saved "${saved.name}" to library!`;
    refreshStatus();
  } catch (e) {
    $("forgeStatus").textContent = `Save error: ${e.message}`;
  }
}

function appendChat(role, text, meta = "", audioUrl = null) {
  const log = $("chatLog");
  const div = document.createElement("div");
  div.className = `chat-msg ${role === "user" ? "chat-user" : "chat-bot"}`;
  if (meta) {
    const m = document.createElement("div");
    m.className = "meta";
    m.textContent = meta;
    div.appendChild(m);
  }
  const body = document.createElement("div");
  body.textContent = text;
  div.appendChild(body);
  if (audioUrl) {
    const a = document.createElement("audio");
    a.controls = true;
    a.src = audioUrl;
    a.style.width = "100%";
    a.style.marginTop = "8px";
    a.style.height = "32px";
    div.appendChild(a);
    a.play().catch(() => {});
  }
  log.appendChild(div);
  log.scrollTop = log.scrollHeight;
}

async function sendChat() {
  const msg = $("chatInput").value.trim();
  if (!msg) return;
  $("chatInput").value = "";
  appendChat("user", msg);
  $("btnChatSend").disabled = true;

  try {
    const res = await api("/api/chat", {
      method: "POST",
      body: JSON.stringify({
        message: msg,
        voice_id: $("chatVoiceSelect").value,
        session_id: state.chatSession,
        ollama_model: $("chatModelSelect").value || null,
        engine: $("chatEngineSelect").value,
        speak: true,
      }),
    });
    const tag = `${res.voice_name} • [${res.detected_emotion}] • ${res.llm_backend}${res.model_used ? ` (${res.model_used})` : ""}`;
    appendChat("bot", res.display_text, tag, res.synthesis?.audio_url || null);
    if (res.ollama_hint) {
      $("ollamaHint").textContent = res.ollama_hint;
      $("ollamaHint").classList.remove("hidden");
    }
  } catch (e) {
    appendChat("bot", `Error: ${e.message}`, "System");
  } finally {
    $("btnChatSend").disabled = false;
  }
}

function wireEvents() {
  document.querySelectorAll(".tab").forEach((t) => {
    t.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((x) => x.classList.remove("active"));
      t.classList.add("active");
      $("tab-" + t.dataset.tab).classList.add("active");
    });
  });

  $("categoryPills").querySelectorAll(".cat-pill").forEach((p) => {
    p.addEventListener("click", () => {
      $("categoryPills").querySelectorAll(".cat-pill").forEach((x) => x.classList.remove("active"));
      p.classList.add("active");
      state.category = p.dataset.cat;
      renderVoiceList();
    });
  });

  $("voiceSearch").addEventListener("input", renderVoiceList);
  $("btnAudition").addEventListener("click", () => {
    if (state.selectedVoice) generateVoice(state.selectedVoice.sample_line);
  });
  $("btnDeleteCustom").addEventListener("click", async () => {
    if (!state.selectedVoice?.is_custom) return;
    await api(`/api/voices/custom/${state.selectedVoice.id}`, { method: "DELETE" });
    state.voices = await api("/api/voices");
    selectVoice(state.voices[0].id, true);
    populateSelects();
    refreshStatus();
  });

  const bindSlider = (id, outId, fmt) => {
    $(id).addEventListener("input", () => { $(outId).textContent = fmt($(id).value); });
  };
  bindSlider("slIntensity", "valIntensity", (v) => `${Math.round(v * 100)}%`);
  bindSlider("slExpr", "valExpr", (v) => `${Math.round(v * 100)}%`);
  bindSlider("slStability", "valStability", (v) => `${Math.round(v * 100)}%`);
  bindSlider("slPitch", "valPitch", (v) => `${parseFloat(v).toFixed(1)} st`);
  bindSlider("slFormant", "valFormant", (v) => `${parseFloat(v).toFixed(1)} st`);
  $("slSpeed").addEventListener("input", () => {
    $("chkSpeedAuto").checked = false;
    $("valSpeed").textContent = `${parseFloat($("slSpeed").value).toFixed(2)}×`;
  });
  $("chkSpeedAuto").addEventListener("change", () => {
    $("valSpeed").textContent = $("chkSpeedAuto").checked ? "Auto" : `${parseFloat($("slSpeed").value).toFixed(2)}×`;
  });

  $("btnGenerate").addEventListener("click", () => generateVoice());
  $("btnStream").addEventListener("click", streamVoice);
  $("btnResetSliders").addEventListener("click", () => {
    $("slIntensity").value = 0.78; $("valIntensity").textContent = "78%";
    $("slExpr").value = 0.70; $("valExpr").textContent = "70%";
    $("slStability").value = 0.75; $("valStability").textContent = "75%";
    $("slPitch").value = 0; $("valPitch").textContent = "0.0 st";
    $("slFormant").value = 0; $("valFormant").textContent = "0.0 st";
    $("slSpeed").value = 1.0; $("chkSpeedAuto").checked = true; $("valSpeed").textContent = "Auto";
  });

  // Forge sliders
  bindSlider("mixW1", "mixW1Val", (v) => `${Math.round(v * 100)}%`);
  bindSlider("mixW2", "mixW2Val", (v) => `${Math.round(v * 100)}%`);
  bindSlider("mixW3", "mixW3Val", (v) => `${Math.round(v * 100)}%`);
  bindSlider("fPitch", "fPitchV", (v) => `${parseFloat(v).toFixed(1)} st`);
  bindSlider("fFormant", "fFormantV", (v) => `${parseFloat(v).toFixed(1)} st`);
  bindSlider("fSpeed", "fSpeedV", (v) => `${parseFloat(v).toFixed(2)}×`);
  bindSlider("fWarmth", "fWarmthV", (v) => `${parseFloat(v).toFixed(1)} dB`);
  bindSlider("fPres", "fPresV", (v) => `${parseFloat(v).toFixed(1)} dB`);
  bindSlider("fAir", "fAirV", (v) => `${parseFloat(v).toFixed(1)} dB`);
  bindSlider("fGrit", "fGritV", (v) => `${Math.round(v * 100)}%`);
  bindSlider("fBreath", "fBreathV", (v) => `${Math.round(v * 100)}%`);
  bindSlider("fComp", "fCompV", (v) => `${Math.round(v * 100)}%`);

  $("btnForgeAudition").addEventListener("click", auditionForge);
  $("btnForgeSave").addEventListener("click", saveForgeVoice);

  $("btnChatSend").addEventListener("click", sendChat);
  $("chatInput").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });
  $("btnChatClear").addEventListener("click", async () => {
    await api(`/api/chat/clear?session_id=${state.chatSession}`, { method: "POST" });
    $("chatLog").innerHTML = "";
  });

  $("btnUnloadHq").addEventListener("click", async () => {
    const r = await api("/api/engines/studio/unload", { method: "POST" });
    $("statRam").textContent = `RAM ${Math.round(r.ram_mb)} MB`;
    refreshStatus();
  });

  $("btnAddSceneLine").addEventListener("click", () => addSceneRow());
  $("btnRenderScene").addEventListener("click", renderScene);
}

function addSceneRow(defaults = {}) {
  const wrap = $("sceneLines");
  const row = document.createElement("div");
  row.className = "scene-row";
  const vOpts = state.voices.map((v) => `<option value="${v.id}">${v.name}</option>`).join("");
  const eOpts = state.emotions.map((e) => `<option value="${e.id}">${e.icon} ${e.label}</option>`).join("");
  row.innerHTML = `
    <select class="sc-voice">${vOpts}</select>
    <select class="sc-emo">${eOpts}</select>
    <input class="sc-text" type="text" placeholder="Dialogue line..." value="${defaults.text || ""}" />
    <input class="sc-pause" type="number" min="0" max="3" step="0.05" value="${defaults.pause ?? 0.35}" title="Pause after line (s)" />
    <button type="button" class="btn btn-danger sc-del" style="padding:7px 9px;">✕</button>
  `;
  if (defaults.voice_id) row.querySelector(".sc-voice").value = defaults.voice_id;
  if (defaults.emotion) row.querySelector(".sc-emo").value = defaults.emotion;
  row.querySelector(".sc-del").addEventListener("click", () => row.remove());
  wrap.appendChild(row);
}

async function renderScene() {
  const rows = Array.from(document.querySelectorAll("#sceneLines .scene-row"));
  const lines = rows.map((r) => ({
    voice_id: r.querySelector(".sc-voice").value,
    emotion: r.querySelector(".sc-emo").value,
    text: r.querySelector(".sc-text").value.trim(),
    pause_after_s: parseFloat(r.querySelector(".sc-pause").value || "0.35"),
  })).filter((l) => l.text.length > 0);
  if (!lines.length) {
    $("sceneStatus").textContent = "Add at least one dialogue line.";
    return;
  }
  $("btnRenderScene").disabled = true;
  $("sceneStatus").textContent = `Rendering ${lines.length} lines...`;
  try {
    const res = await api("/api/scene", {
      method: "POST",
      body: JSON.stringify({
        lines,
        engine: $("sceneEngineSelect").value,
        environment: $("sceneEnvSelect").value,
        output_format: $("sceneFormatSelect").value,
      }),
    });
    $("scenePlayer").src = res.audio_url;
    $("scenePlayer").play().catch(() => {});
    $("sceneDownload").href = res.audio_url;
    $("sceneDownload").download = res.filename;
    $("sceneDownload").classList.remove("hidden");
    $("sceneStatus").textContent = `Rendered ${res.duration_s.toFixed(1)}s scene (SNR ${res.snr_db?.toFixed(1)} dB, ${res.clipped} clips)`;
    refreshStatus();
  } catch (e) {
    $("sceneStatus").textContent = `Scene error: ${e.message}`;
  } finally {
    $("btnRenderScene").disabled = false;
  }
}

async function loadSamples() {
  try {
    const samples = await api("/api/samples");
    if (!samples.length) return;
    $("samplesWrap").classList.remove("hidden");
    $("samplesList").innerHTML = samples.map((s) => `
      <div class="sample-chip">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${s.filename}</span>
        <button class="btn btn-ghost" data-surl="${s.url}" data-sname="${s.filename}">▶</button>
      </div>
    `).join("");
    $("samplesList").querySelectorAll("[data-surl]").forEach((b) => {
      b.addEventListener("click", () => {
        $("audioPlayer").src = b.dataset.surl;
        $("audioPlayer").play().catch(() => {});
        $("playerMetrics").textContent = `Playing showcase sample: ${b.dataset.sname}`;
      });
    });
  } catch {}
}

async function init() {
  drawWaveform([]);
  wireEvents();
  const [voices, emotions, envs, base, hist] = await Promise.all([
    api("/api/voices"),
    api("/api/emotions"),
    api("/api/environments"),
    api("/api/base-voices"),
    api("/api/history"),
  ]);
  state.voices = voices;
  state.emotions = emotions;
  state.environments = envs;
  state.baseVoices = base.english.concat(base.multilingual);
  state.history = hist;

  populateSelects();
  if (voices.length) {
    selectVoice(voices[0].id, true);
    addSceneRow({ voice_id: "velvet_cinema_narrator", emotion: "neutral", text: "Two travelers met beneath the flickering harbor lamps.", pause: 0.4 });
    addSceneRow({ voice_id: "spirited_heroine", emotion: "joyful", text: "Look! The ships are finally coming home!", pause: 0.3 });
    addSceneRow({ voice_id: "mythic_war_god", emotion: "commanding", text: "Stay close. Not all who sail at dusk bring peace.", pause: 0.2 });
  }
  renderHistory();
  await Promise.all([refreshStatus(), loadSamples()]);
}

init().catch((err) => console.error("VoxForge init error:", err));
