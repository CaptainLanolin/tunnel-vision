// Tunnel Vision UI. Talks to Python through window.pywebview.api; falls back to an in-memory mock
// when opened in a normal browser, so the design can be previewed without touching the system.
"use strict";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const RING_C = 2 * Math.PI * 150;
const DURATIONS = [1500, 3000, 5400, 7200];

const ICONS = {
  globe: '<svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6"/><path d="M2 8h12M8 2c2 2.2 2 9.8 0 12M8 2c-2 2.2-2 9.8 0 12"/></svg>',
  app: '<svg viewBox="0 0 16 16"><rect x="2" y="3" width="12" height="10" rx="2"/><path d="M2 6h12"/></svg>',
  chrome: '<svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6"/><circle cx="8" cy="8" r="2.4"/><path d="M8 5.6h5.6M5.9 9.2 3.2 4.5M10.1 9.2 7.3 14"/></svg>',
  title: '<svg viewBox="0 0 16 16"><path d="M3 4h10M8 4v9"/></svg>',
};

const S = {
  cfg: null, profiles: [], session: null, demo: false,
  preset: null, secs: 3000, custom: false, editing: null, dirty: false, locked: null,
};
let api;

// ---------- helpers ----------
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const lines = (t) => t.split("\n").map((x) => x.trim()).filter(Boolean);
function fmtDuration(secs, adjective = false) {
  let n, unit;
  if (secs % 3600 === 0) [n, unit] = [secs / 3600, "hour"];
  else if (secs % 60 === 0) [n, unit] = [secs / 60, "minute"];
  else [n, unit] = [secs, "second"];
  return adjective ? `${n}-${unit}` : `${n} ${unit}${n === 1 ? "" : "s"}`;
}
function fmtClock(ts, withSeconds) {
  return new Date(ts * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: withSeconds ? "2-digit" : undefined });
}
function fmtRemaining(s) {
  s = Math.max(0, Math.ceil(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const p = (x) => String(x).padStart(2, "0");
  return h ? `${h}:${p(m)}:${p(sec)}` : `${p(m)}:${p(sec)}`;
}
function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("show"), 2200);
}
function counts(p) {
  return { sites: p.sites.length, apps: p.apps.length, profiles: p.chrome_profiles.length, titles: p.window_titles.length };
}
function profileName(dir) {
  const p = S.profiles.find((x) => x.dir === dir);
  return p ? p.name : dir;
}
function describe(p) {
  const out = [plural(p.sites.length, "website"), plural(p.apps.length, "program")];
  if (p.chrome_profiles.length) out.push("Chrome: " + p.chrome_profiles.map(profileName).join(", "));
  if (p.window_titles.length) out.push(plural(p.window_titles.length, "window rule"));
  return out;
}

// ---------- modal ----------
// delay: seconds the OK button stays disabled, so a double click or a held Enter key can't skip a confirmation
function modal({ title, body, ok = "OK", cancel = "Cancel", danger = false, html = false, step = null, delay = 0 }) {
  return new Promise((resolve) => {
    const m = $("#modal");
    $("#m-title").textContent = title;
    const st = $("#m-step");
    st.textContent = step || "";
    st.style.display = step ? "" : "none";
    const b = $("#m-body");
    b.innerHTML = "";
    if (body instanceof Node) b.append(body);
    else if (html) b.innerHTML = body;
    else b.textContent = body;
    const okb = $("#m-ok"), cb = $("#m-cancel");
    okb.textContent = ok;
    okb.style.background = danger ? "linear-gradient(120deg,#ff4d6d,#ff7b7b)" : "";
    cb.style.display = cancel ? "" : "none";
    cb.textContent = cancel || "";
    m.classList.add("show");
    let timer = 0;
    const done = (v) => {
      clearInterval(timer);
      okb.disabled = false;
      m.classList.remove("show");
      okb.onclick = cb.onclick = null;
      document.removeEventListener("keydown", key);
      resolve(v);
    };
    let locked = delay > 0;
    const key = (e) => {
      if (e.key === "Escape") done(false);
      if (e.key === "Enter" && !e.repeat && !locked && !(e.target instanceof HTMLTextAreaElement)) done(true);
    };
    okb.onclick = () => { if (!locked) done(true); };
    cb.onclick = () => done(false);
    document.addEventListener("keydown", key);
    okb.disabled = locked;
    if (locked) {
      let left = delay;
      okb.textContent = `${ok} (${left})`;
      timer = setInterval(() => {
        left -= 1;
        if (left > 0) { okb.textContent = `${ok} (${left})`; return; }
        clearInterval(timer);
        locked = false;
        okb.disabled = false;
        okb.textContent = ok;
        okb.focus();
      }, 1000);
    } else setTimeout(() => okb.focus(), 50);
  });
}

// ---------- appearance settings ----------
const PALETTES = [
  ["Nebula", "#c084fc", "#f472b6"],
  ["Prism", "#8b5cf6", "#22d3ee"],
  ["Neon", "#00f0ff", "#ff2bd6"],
  ["Ocean", "#38bdf8", "#6366f1"],
  ["Mint", "#34d399", "#22d3ee"],
  ["Ember", "#fb923c", "#f43f5e"],
  ["Solar", "#facc15", "#f97316"],
  ["Orchid", "#e879f9", "#8b5cf6"],
  ["Glacier", "#a5f3fc", "#60a5fa"],
  ["Crimson", "#f43f5e", "#a855f7"],
];
const THEME_COLORS = {
  space: { a1: "#c084fc", a2: "#f472b6" },
  aurora: { a1: "#8b5cf6", a2: "#22d3ee" },
  hud: { a1: "#00f0ff", a2: "#ff2bd6" },
};
const look = { theme: "space", colors: THEME_COLORS.space, motion: true };

function luminance(hex) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
function saveLook() {
  clearTimeout(saveLook._t);
  saveLook._t = setTimeout(() => api.set_appearance({ theme: look.theme, colors: look.colors, motion: look.motion }), 300);
}
function applyColors(c, save = true) {
  look.colors = { a1: c.a1.toLowerCase(), a2: c.a2.toLowerCase() };
  const root = document.documentElement.style;
  root.setProperty("--a1", look.colors.a1);
  root.setProperty("--a2", look.colors.a2);
  // white text on dark accents, near-black on light ones (yellow, cyan, pale blue)
  const light = (luminance(look.colors.a1) + luminance(look.colors.a2)) / 2 > 0.42;
  root.setProperty("--on-accent", light ? "#140f22" : "#fff");
  $("#c-a1").value = look.colors.a1;
  $("#c-a2").value = look.colors.a2;
  $("#c-a1-hex").textContent = look.colors.a1;
  $("#c-a2-hex").textContent = look.colors.a2;
  $$(".pal").forEach((b) => b.classList.toggle("on", b.dataset.a1 === look.colors.a1 && b.dataset.a2 === look.colors.a2));
  if (save) saveLook();
}
function applyTheme(theme, save = true) {
  look.theme = theme;
  document.body.dataset.theme = theme;
  $$(".theme-card").forEach((c) => c.classList.toggle("on", c.dataset.theme === theme));
  if (theme === "space") Stars.start(); else Stars.stop();
  requestAnimationFrame(moveIndicators);
  if (save) applyColors(THEME_COLORS[theme]);  // a new theme starts from its own colors
}
function applyMotion(on, save = true) {
  look.motion = on;
  document.body.classList.toggle("still", !on);
  $("#motion").checked = on;
  Stars.setMotion(on);
  if (save) saveLook();
}
function buildSettings() {
  const box = $("#palettes");
  for (const [name, a1, a2] of PALETTES) {
    const b = el("button", "pal");
    b.dataset.a1 = a1;
    b.dataset.a2 = a2;
    const sw = el("i");
    sw.style.background = `linear-gradient(135deg, ${a1}, ${a2})`;
    b.append(sw, document.createTextNode(name));
    b.onclick = () => applyColors({ a1, a2 });
    box.append(b);
  }
  $$(".theme-card").forEach((c) => (c.onclick = () => { if (c.dataset.theme !== look.theme) applyTheme(c.dataset.theme); }));
  $("#c-a1").oninput = (e) => applyColors({ a1: e.target.value, a2: look.colors.a2 });
  $("#c-a2").oninput = (e) => applyColors({ a1: look.colors.a1, a2: e.target.value });
  $("#c-swap").onclick = () => applyColors({ a1: look.colors.a2, a2: look.colors.a1 });
  $("#c-reset").onclick = () => applyColors(THEME_COLORS[look.theme]);
  $("#motion").onchange = (e) => applyMotion(e.target.checked);
}

// ---------- navigation ----------
function showView(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.view === name));
  $$(".view").forEach((v) => v.classList.toggle("show", v.id === `view-${name}`));
  moveIndicators();
}
function moveIndicators() {
  const tab = $(".tab.active"), ind = $(".tab-ind");
  if (tab) { ind.style.left = tab.offsetLeft + "px"; ind.style.width = tab.offsetWidth + "px"; }
  const segOn = $("#dur-seg button.on"), si = $(".seg-ind");
  if (segOn) { si.style.left = segOn.offsetLeft + "px"; si.style.width = segOn.offsetWidth + "px"; si.classList.add("show"); }
  else si.classList.remove("show");
}

// ---------- focus: presets ----------
function renderTiles() {
  const box = $("#preset-tiles");
  box.innerHTML = "";
  for (const [name, p] of Object.entries(S.cfg.presets)) {
    const c = counts(p);
    const t = el("button", "tile" + (name === S.preset ? " on" : ""));
    t.append(el("div", "t-name", name));
    const meta = [plural(c.sites, "site"), plural(c.apps, "app")];
    if (c.profiles) meta.push(plural(c.profiles, "profile"));
    t.append(el("div", "t-meta", meta.join(" · ")));
    t.onclick = () => { S.preset = name; renderTiles(); renderStats(); };
    box.append(t);
  }
}
function renderStats() {
  const p = S.cfg.presets[S.preset];
  if (!p) return;
  const c = counts(p);
  const rows = [["globe", c.sites, "websites"], ["app", c.apps, "programs"], ["chrome", c.profiles, "Chrome profiles"]];
  if (c.titles) rows.push(["title", c.titles, "window rules"]);
  $("#preview-stats").innerHTML = rows.map(([i, n, label]) => `<li>${ICONS[i]}<b>${n}</b>${label}</li>`).join("");
}

// ---------- focus: duration ----------
function setDuration(secs, custom) {
  S.custom = custom;
  S.secs = secs;
  $$("#dur-seg button").forEach((b) => {
    const on = custom ? !!b.dataset.custom : Number(b.dataset.secs) === secs;
    b.classList.toggle("on", on);
  });
  $$(".quick .pill").forEach((b) => b.classList.toggle("on", !custom && Number(b.dataset.secs) === secs));
  $("#custom-row").classList.toggle("show", custom);
  moveIndicators();
  const start = $("#start");
  if (secs) {
    $("#start-label").textContent = `Start ${fmtDuration(secs, true)} focus session`;
    start.disabled = false;
    $("#preview-time").textContent = fmtRemaining(secs);
  } else {
    $("#start-label").textContent = "Enter a duration";
    start.disabled = true;
    $("#preview-time").textContent = "--:--";
  }
}
function customSecs() {
  const v = parseFloat($("#custom-min").value.replace(",", "."));
  if (!isFinite(v)) return null;
  const s = Math.round(v * 60);
  return s >= 1 && s <= 86400 ? s : null;
}

async function startSession() {
  const name = S.preset, p = S.cfg.presets[name], secs = S.secs;
  if (!p || !secs) return;
  const c = counts(p);
  if (!c.sites && !c.apps && !c.profiles && !c.titles) {
    await modal({ title: "Nothing to block", body: "That preset is empty. Add websites, programs or Chrome profiles on the Presets tab first.", cancel: null });
    return;
  }
  if (!(await confirmStart(name, secs))) return;
  const r = await api.start(name, secs);
  if (!r.ok) { await modal({ title: "Could not start", body: r.error, cancel: null, danger: true }); return; }
  S.cfg.last_preset = name;
  S.cfg.last_seconds = secs;
  await poll();
}
// Longer sessions need more confirmations: 1 below 50 minutes, 2 from 50 minutes, 3 from 2 hours.
function confirmationsNeeded(secs) {
  return 1 + (secs >= 50 * 60 ? 1 : 0) + (secs >= 120 * 60 ? 1 : 0);
}
async function confirmStart(name, secs, from = 0) {
  const total = confirmationsNeeded(secs);
  const until = () => fmtClock(Date.now() / 1000 + secs, secs < 120);
  const dur = `<b>${fmtDuration(secs)}</b>`, preset = `<b>${escapeHtml(name)}</b>`;
  const steps = [
    { title: "Start focus session?",
      body: () => `Your ${preset} preset will be enforced for ${dur}, until <b>${until()}</b>.<br><br>You won't be able to stop early.`,
      ok: total > 1 ? "Continue" : "Start session" },
    { title: "Are you sure?",
      body: () => `This is a long session. Everything in ${preset} stays blocked for ${dur}, and closing the app or restarting won't end it.`,
      ok: total > 2 ? "Continue" : "Yes, start session" },
    { title: "Final confirmation",
      body: () => `${dur} is a very long session. Blocking stays on until <b>${until()}</b>, with no way to stop it early.<br><br>Start it now?`,
      ok: "Yes, lock me in" },
  ];
  for (let i = from; i < total; i++) {
    const st = steps[i];
    const ok = await modal({
      title: st.title, html: true, body: st.body(), ok: st.ok,
      step: total > 1 ? `Confirmation ${i + 1} of ${total}` : null,
      delay: i > 0 ? 2 : 0,
    });
    if (!ok) return false;
  }
  return true;
}
const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------- session display ----------
let lastActive = null;
function renderSession() {
  const s = S.session, active = !!s;
  document.body.classList.toggle("focusing", active);
  if (active !== lastActive) {
    $("#idle").style.display = active ? "none" : "";
    $("#active").classList.toggle("show", active);
    if (active) {
      $("#active-name").textContent = s.preset;
      const chips = $("#active-chips");
      chips.innerHTML = "";
      describe(s).forEach((t) => chips.append(el("span", "chip", t)));
    } else {
      renderTiles(); renderStats(); moveIndicators();
    }
    lastActive = active;
  }
  setLocked(active);
  if (!active) return;
  const now = Date.now() / 1000;
  const left = s.end_ts - now, total = Math.max(1, s.end_ts - s.started_ts);
  $("#active-time").textContent = fmtRemaining(left);
  $("#active-prog").style.strokeDashoffset = String(RING_C * (1 - Math.max(0, left) / total));
  $("#active-until").textContent = `Distractions blocked until ${fmtClock(s.end_ts, total < 120)}`;
}
async function poll() {
  try { S.session = await api.session(); } catch (e) { /* keep last */ }
  renderSession();
}

// ---------- presets editor ----------
function renderPresetList() {
  const box = $("#preset-list");
  box.innerHTML = "";
  for (const name of Object.keys(S.cfg.presets)) {
    const b = el("button", "pitem" + (name === S.editing ? " on" : ""), name);
    b.onclick = async () => { if (await confirmDiscard()) loadEditor(name); };
    box.append(b);
  }
}
function loadEditor(name) {
  const p = S.cfg.presets[name];
  S.editing = name;
  $("#f-name").value = name;
  $("#f-sites").value = p.sites.join("\n");
  $("#f-apps").value = p.apps.join("\n");
  $("#f-titles").value = p.window_titles.join("\n");
  renderProfiles(p.chrome_profiles);
  renderPresetList();
  updateCounts();
  setDirty(false);
}
function renderProfiles(blocked) {
  const box = $("#profiles");
  box.innerHTML = "";
  const all = [...S.profiles];
  blocked.filter((d) => !all.some((p) => p.dir === d)).forEach((d) => all.push({ dir: d, name: d + " (not found)" }));
  if (!all.length) { box.append(el("div", "hint", "No Chrome profiles found on this PC.")); return; }
  for (const p of all) {
    const b = el("button", "prof" + (blocked.includes(p.dir) ? " blocked" : ""));
    b.dataset.dir = p.dir;
    b.innerHTML = `<span class="dot"></span><span class="p-text"><div class="p-name"></div><div class="p-dir"></div></span><span class="p-state"></span>`;
    $(".p-name", b).textContent = p.name;
    $(".p-dir", b).textContent = p.dir;
    const sync = () => { $(".p-state", b).textContent = b.classList.contains("blocked") ? "Blocked" : "Available"; };
    sync();
    b.onclick = () => { b.classList.toggle("blocked"); sync(); updateCounts(); setDirty(true); };
    box.append(b);
  }
}
function editorPreset() {
  return {
    sites: lines($("#f-sites").value),
    apps: lines($("#f-apps").value),
    chrome_profiles: $$(".prof.blocked").map((b) => b.dataset.dir),
    window_titles: lines($("#f-titles").value),
  };
}
function updateCounts() {
  const p = editorPreset();
  $("#n-sites").textContent = p.sites.length;
  $("#n-apps").textContent = p.apps.length;
  $("#n-prof").textContent = `${p.chrome_profiles.length} blocked`;
  $("#n-titles").textContent = p.window_titles.length;
}
function setDirty(d) {
  S.dirty = d;
  $("#dirty").textContent = d ? "Unsaved changes" : "";
}
async function confirmDiscard() {
  if (!S.dirty) return true;
  return modal({ title: "Discard changes?", body: "You have unsaved changes to this preset.", ok: "Discard", danger: true });
}
async function savePreset() {
  const r = await api.save_preset(S.editing, $("#f-name").value.trim(), editorPreset());
  if (!r.ok) { await modal({ title: "Can't save", body: r.error, cancel: null }); return; }
  S.cfg = r.config;
  if (S.preset === S.editing) S.preset = r.name;
  loadEditor(r.name);
  renderTiles(); renderStats();
  toast("Preset saved");
}
async function newPreset() {
  if (!(await confirmDiscard())) return;
  const r = await api.new_preset();
  S.cfg = r.config;
  loadEditor(r.name);
  renderTiles();
  $("#f-name").focus();
  $("#f-name").select();
}
async function deletePreset() {
  if (Object.keys(S.cfg.presets).length <= 1) { await modal({ title: "Can't delete", body: "Keep at least one preset.", cancel: null }); return; }
  const ok = await modal({ title: "Delete preset?", body: `"${S.editing}" will be removed. This can't be undone.`, ok: "Delete", danger: true });
  if (!ok) return;
  const r = await api.delete_preset(S.editing);
  S.cfg = r.config;
  if (!S.cfg.presets[S.preset]) S.preset = Object.keys(S.cfg.presets)[0];
  loadEditor(Object.keys(S.cfg.presets)[0]);
  renderTiles(); renderStats();
}
async function pickRunning() {
  const names = await api.running_processes();
  const wrap = el("div");
  const search = el("input", "picker-search");
  search.type = "text";
  search.placeholder = "Search running programs";
  const list = el("div", "picker-list");
  const chosen = new Set();
  const fill = () => {
    const q = search.value.trim().toLowerCase();
    list.innerHTML = "";
    names.filter((n) => n.includes(q)).forEach((n) => {
      const lab = el("label");
      const cb = el("input");
      cb.type = "checkbox";
      cb.checked = chosen.has(n);
      cb.onchange = () => (cb.checked ? chosen.add(n) : chosen.delete(n));
      lab.append(cb, document.createTextNode(n));
      list.append(lab);
    });
  };
  search.oninput = fill;
  fill();
  wrap.append(search, list);
  setTimeout(() => search.focus(), 80);
  if (!(await modal({ title: "Running programs", body: wrap, ok: "Add selected" }))) return;
  const ta = $("#f-apps");
  const existing = new Set(lines(ta.value).map((x) => x.toLowerCase()));
  const add = [...chosen].filter((n) => !existing.has(n));
  if (add.length) {
    ta.value = [...lines(ta.value), ...add].join("\n");
    updateCounts();
    setDirty(true);
  }
}
function setLocked(locked) {
  if (S.locked === locked) return;
  S.locked = locked;
  $(".editor").classList.toggle("locked", locked);
  ["#new-preset", "#del-preset", "#save"].forEach((s) => ($(s).disabled = locked));
}

// ---------- starfield ----------
const Stars = (() => {
  const cv = $("#stars"), ctx = cv.getContext("2d");
  let stars = [], on = false, raf = 0, w = 0, h = 0;
  function resize() {
    const dpr = window.devicePixelRatio || 1;
    w = cv.clientWidth; h = cv.clientHeight;
    cv.width = w * dpr; cv.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    stars = Array.from({ length: Math.round((w * h) / 2600) }, () => ({
      x: Math.random() * w, y: Math.random() * h, z: Math.random() * 0.8 + 0.2, t: Math.random() * 6.28,
    }));
  }
  function frame() {
    ctx.clearRect(0, 0, w, h);
    const fast = !Stars.moving ? 0 : document.body.classList.contains("focusing") ? 0.25 : 1;
    for (const s of stars) {
      s.x -= s.z * 0.12 * fast;
      s.t += 0.02 * (fast ? 1 : 0);
      if (s.x < 0) { s.x = w; s.y = Math.random() * h; }
      const a = 0.35 + 0.45 * s.z + Math.sin(s.t) * 0.15;
      ctx.fillStyle = `rgba(235,225,255,${a})`;
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.z * 1.3, 0, 6.283);
      ctx.fill();
    }
    raf = requestAnimationFrame(frame);
  }
  window.addEventListener("resize", () => on && resize());
  let moving = true;
  return {
    start() {
      if (on) return;
      on = true;
      resize();
      frame();
    },
    stop() {
      if (!on) return;
      on = false;
      cancelAnimationFrame(raf);
      ctx.clearRect(0, 0, w, h);
    },
    setMotion(v) { moving = v; },
    get moving() { return moving; },
  };
})();

// ---------- mock backend for browser preview ----------
// Screenshot mode for the browser preview only, e.g. index.html#shot=active&theme=space&a1=c084fc&a2=f472b6
// shot: idle | active | presets | profiles | settings | confirm. Ignored whenever window.pywebview exists.
function shotParams() {
  if (window.pywebview) return null;
  const h = new URLSearchParams(location.hash.slice(1));
  if (!h.get("shot")) return null;
  const hex = (v) => (/^[0-9a-f]{6}$/i.test(v || "") ? "#" + v.toLowerCase() : null);
  return { shot: h.get("shot"), theme: h.get("theme"), a1: hex(h.get("a1")), a2: hex(h.get("a2")) };
}
function mockApi() {
  const P = (sites, apps, prof = [], titles = []) => ({ sites, apps, chrome_profiles: prof, window_titles: titles });
  const social = ["facebook.com", "instagram.com", "x.com", "twitter.com", "tiktok.com", "reddit.com", "youtube.com", "linkedin.com", "snapchat.com", "netflix.com"];
  const cfg = {
    presets: {
      "Deep Work": P([...social, "amazon.com", "ebay.com"], ["Discord.exe", "Steam.exe", "C:\\Games\\*\\launcher.exe"], ["Profile 2"]),
      "Social Media Only": P(social, []),
      "Shopping Detox": P(["amazon.com", "ebay.com", "etsy.com", "temu.com"], [], [], ["Cart"]),
    },
    last_preset: "Deep Work", last_seconds: 3000, start_with_windows: true, theme: "space", colors: { a1: "#c084fc", a2: "#f472b6" }, motion: true,
  };
  let session = null;
  const clone = (x) => JSON.parse(JSON.stringify(x));
  const shot = shotParams();
  if (shot) {
    document.body.classList.add("shot");  // no entrance animations, so a still capture shows the final frame
    if (["space", "aurora", "hud"].includes(shot.theme)) cfg.theme = shot.theme;
    if (shot.a1 && shot.a2) cfg.colors = { a1: shot.a1, a2: shot.a2 };
    if (shot.shot === "active") {
      const now = Date.now() / 1000;  // started 20 minutes ago, 50 minutes long
      session = { preset: "Deep Work", started_ts: now - 1200, end_ts: now + 1800, ...clone(cfg.presets["Deep Work"]) };
    }
  }
  return {
    async bootstrap() {
      return { config: clone(cfg), session, demo: true, version: "1.0.1", profiles: [
        { dir: "Default", name: "Work" }, { dir: "Profile 1", name: "Personal" }, { dir: "Profile 2", name: "Side Projects" }, { dir: "Profile 3", name: "Testing" }] };
    },
    async session() { if (session && Date.now() / 1000 >= session.end_ts) session = null; return session; },
    async start(name, secs) {
      const now = Date.now() / 1000;
      session = { preset: name, started_ts: now, end_ts: now + secs, ...clone(cfg.presets[name]) };
      return { ok: true };
    },
    async save_preset(old, name, p) {
      if (!name) return { ok: false, error: "Give the preset a name." };
      if (name !== old && cfg.presets[name]) return { ok: false, error: "A preset with that name already exists." };
      const out = {};
      for (const [k, v] of Object.entries(cfg.presets)) { if (k === old) out[name] = p; else if (k !== name) out[k] = v; }
      cfg.presets = out;
      return { ok: true, name, config: clone(cfg) };
    },
    async new_preset() { let n = "New preset", i = 2; while (cfg.presets[n]) n = `New preset ${i++}`; cfg.presets[n] = P([], []); return { name: n, config: clone(cfg) }; },
    async delete_preset(n) { delete cfg.presets[n]; return { config: clone(cfg) }; },
    async running_processes() { return ["chrome.exe", "discord.exe", "explorer.exe", "spotify.exe", "steam.exe", "teams.exe", "zoom.exe"]; },
    async set_startup(v) { cfg.start_with_windows = v; },
    async set_appearance(a) { Object.assign(cfg, a); return a; },
    async minimize() {}, async toggle_maximize() {}, async close() {},
  };
}

function connect() {
  return new Promise((resolve) => {
    if (window.pywebview && window.pywebview.api && window.pywebview.api.bootstrap) return resolve(window.pywebview.api);
    let done = false;
    window.addEventListener("pywebviewready", () => { done = true; resolve(window.pywebview.api); });
    setTimeout(() => { if (!done) resolve(mockApi()); }, 800);
  });
}

// ---------- boot ----------
async function boot() {
  api = await connect();
  const b = await api.bootstrap();
  Object.assign(S, { cfg: b.config, profiles: b.profiles, session: b.session, demo: b.demo });
  if (b.version) $("#app-version").textContent = b.version;
  S.preset = S.cfg.presets[S.cfg.last_preset] ? S.cfg.last_preset : Object.keys(S.cfg.presets)[0];

  buildSettings();
  applyTheme(S.cfg.theme || "space", false);
  applyColors(S.cfg.colors || THEME_COLORS[look.theme], false);
  applyMotion(S.cfg.motion !== false, false);
  renderTiles(); renderStats();
  const secs = S.cfg.last_seconds;
  if (DURATIONS.includes(secs) || [10, 15, 30].includes(secs)) setDuration(secs, false);
  else { $("#custom-min").value = String(+(secs / 60).toFixed(2)); setDuration(secs, true); }
  $("#startup").checked = !!S.cfg.start_with_windows;
  loadEditor(S.preset);
  renderSession();

  // wiring
  $$(".tab").forEach((t) => (t.onclick = () => showView(t.dataset.view)));
  $$("#dur-seg button").forEach((b) => (b.onclick = () => {
    if (b.dataset.custom) {
      if (!$("#custom-min").value) $("#custom-min").value = String(+(S.secs / 60).toFixed(2));
      setDuration(customSecs(), true);
      setTimeout(() => $("#custom-min").focus(), 50);
    } else setDuration(Number(b.dataset.secs), false);
  }));
  $$(".quick .pill").forEach((b) => (b.onclick = () => setDuration(Number(b.dataset.secs), false)));
  $("#custom-min").oninput = () => S.custom && setDuration(customSecs(), true);
  $("#start").onclick = startSession;
  $("#startup").onchange = (e) => api.set_startup(e.target.checked);
  $("#save").onclick = savePreset;
  $("#new-preset").onclick = newPreset;
  $("#del-preset").onclick = deletePreset;
  $("#pick").onclick = pickRunning;
  ["#f-name", "#f-sites", "#f-apps", "#f-titles"].forEach((s) => ($(s).oninput = () => { updateCounts(); setDirty(true); }));
  $("#win-min").onclick = () => api.minimize();
  $("#win-max").onclick = () => api.toggle_maximize();
  $("#win-close").onclick = () => api.close();
  $(".brand").ondblclick = $(".drag-fill").ondblclick = () => api.toggle_maximize();
  window.addEventListener("resize", moveIndicators);
  document.addEventListener("keydown", (e) => { if (e.ctrlKey && e.key.toLowerCase() === "s" && $("#view-presets").classList.contains("show")) { e.preventDefault(); savePreset(); } });

  setInterval(renderSession, 250);   // smooth local countdown
  setInterval(poll, 1000);           // authoritative state from disk
  requestAnimationFrame(moveIndicators);
  if (document.fonts) document.fonts.ready.then(moveIndicators);
  applyShot();
}

function applyShot() {
  const p = shotParams();
  if (!p) return;
  if (p.shot === "presets") showView("presets");
  if (p.shot === "profiles") { showView("presets"); $("#profiles").scrollIntoView({ block: "center" }); }
  if (p.shot === "settings") showView("settings");
  if (p.shot === "confirm") { setDuration(7200, false); confirmStart(S.preset, 7200, 1); }
}
boot();
