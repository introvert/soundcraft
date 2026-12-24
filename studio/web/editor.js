// The program editor: tabs, one screen per part of a soundscape.
import { $, h, toast } from "./dom.js";
import { Music } from "./music.js";
import { DEFAULT_ARP, SLUG_RE, HEX_RE, slugify, engineCutoff, transpose, missingParts } from "./model.js";
import { S, clone, setPath, changed, act, set, histCommit } from "./state.js";
import { field, group, section, text, number, select, tonesField, patchPicker } from "./widgets.js";
import { ping, playChord, strikeOnce } from "./audition.js";
import { loadRendersSoon } from "./jobs.js";

// [id, label, top-level program keys whose validation errors underline the tab]
const TABS = [
  ["sound", "Sound", ["name", "slug", "category", "color", "description", "tags", "key", "droneGain", "format", "version"]],
  ["harmony", "Harmony", ["chords"]],
  ["layers", "Layers", ["instruments", "air", "texture"]],
  ["space", "Space", ["bands", "breathDb", "reverb"]],
  ["events", "Events", ["events"]],
  ["arp", "Arp", ["arp"]],
  ["advanced", "Advanced", ["extras"]],
];
const DRAW = {
  sound: drawSoundTab, harmony: drawHarmonyTab, layers: drawLayersTab, space: drawSpaceTab,
  events: (ed) => ed.append(eventsSection()), arp: (ed) => ed.append(...arpSection()), advanced: (ed) => ed.append(advancedSection()),
};

export function initTab() {
  let t = null;
  try { t = localStorage.getItem("studio.tab"); } catch { /* private mode */ }
  S.tab = DRAW[t] ? t : "harmony";
}

function tabOfError(e) {
  const key = e.split(/[.:[ ]/)[0];
  return (TABS.find(([, , keys]) => keys.includes(key)) || TABS[0])[0];
}

function showTab(id) {
  S.tab = id;
  try { localStorage.setItem("studio.tab", id); } catch { /* private mode */ }
  drawEditor();
  $(`#tabs [data-tab="${id}"]`)?.focus();
}

// Built once per drawEditor and then updated in place, so a focused tab keeps focus
// while validation and edits redraw the markers.
export function drawTabs() {
  const bar = $("#tabs"); if (!bar || !S.prog) return;
  if (!bar.children.length) {
    bar.append(...TABS.map(([id, label]) => h("button", {
      class: "tab", role: "tab", "data-tab": id, type: "button",
      onclick: () => showTab(id),
      onkeydown: (e) => {           // arrow keys move along the tab list
        const k = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!k) return;
        e.preventDefault();
        const i = TABS.findIndex(([t]) => t === id);
        showTab(TABS[(i + k + TABS.length) % TABS.length][0]);
      },
    }, label, h("span", { class: "tab-extra" }))));
  }
  const bad = new Set(S.errors.map(tabOfError));
  for (const btn of bar.children) {
    const id = btn.dataset.tab, on = S.tab === id;
    btn.classList.toggle("on", on); btn.classList.toggle("bad", bad.has(id));
    btn.setAttribute("aria-selected", String(on)); btn.tabIndex = on ? 0 : -1;
    const extra = btn.querySelector(".tab-extra");
    extra.className = `tab-extra ${id === "events" ? "count" : "off"}`;
    extra.textContent = id === "arp" && !S.prog.arp ? " off" : id === "events" ? ` ${Object.keys(S.prog.events || {}).length}` : "";
  }
}

export function drawEditor() {
  const ed = $("#editor");
  ed.replaceChildren(h("nav", { class: "tabs", id: "tabs", role: "tablist", "aria-label": "Editor sections" }), $("#errors"));
  drawTabs();
  (DRAW[S.tab] || drawHarmonyTab)(ed, S.prog, S.env.options);
  drawSketchChords();
  drawDerived();
}

// a discrete edit that changes which controls exist: one undo step, then redraw
const commit = (fn) => { act(fn); drawEditor(); };

// ── Sound ────────────────────────────────────────────────────────────────────
function drawSoundTab(ed, p, opts) {
  const color = h("input", { type: "color" }); color.value = `#${p.color}`;
  const hex = h("input", { class: "hex", maxlength: 6, "aria-label": "Colour hex" }); hex.value = p.color;
  color.addEventListener("input", () => { hex.value = color.value.slice(1).toUpperCase(); set("color", hex.value); });
  hex.addEventListener("input", () => { if (HEX_RE.test(hex.value)) { color.value = `#${hex.value}`; set("color", hex.value.toUpperCase()); } });
  const tags = h("input", { placeholder: "warm, drifting, night" }); tags.value = (p.tags || []).join(", ");
  tags.addEventListener("input", () => set("tags", tags.value.split(",").map((t) => t.trim()).filter(Boolean)));
  const slug = text("slug");
  slug.addEventListener("input", () => { S.slugTouched = true; slug.classList.toggle("bad", !SLUG_RE.test(slug.value)); loadRendersSoon(); });
  const name = text("name");
  name.addEventListener("input", () => {           // a new program's slug follows its name until edited by hand
    if (S.source === "new" && !S.slugTouched) { const s2 = slugify(name.value); slug.value = s2; set("slug", s2); loadRendersSoon(); }
  });
  ed.append(section("s-identity", "Soundscape", null,
    h("div", { class: "grid2" },
      field("Name", name),
      field("Slug", slug, "file name and pack id: deepwave.<slug>"),
      field("Category", select("category", opts.categories), "sets the session arc and binaural"),
      field("Colour", h("div", { class: "row" }, color, hex))),
    field("Description", text("description", { area: true })),
    field("Tags", tags)));
  ed.append(keySection(true));
}

function keySection(withDrone) {
  const move = (n) => h("button", { class: "small", type: "button", title: `Move the key and everything in it ${n > 0 ? "up" : "down"} a semitone`, onclick: () => transposeAll(n) }, n > 0 ? "+1" : "−1");
  return section("s-key", "Key & drone", "the engine drone sits on the tonic",
    h("div", { class: "grid3" },
      field("Tonic", select("key.tonic", Music.NAMES.map((n, i) => [i, n]), { parse: Number })),
      field("Mode", select("key.mode", ["major", "minor"])),
      withDrone ? field("Drone gain", number("droneGain", { min: 0, max: 1.5, step: 0.01, fallback: 0.6 })) : h("span")),
    h("div", { class: "row", role: "group", "aria-label": "Change key" },
      h("span", { class: "hint" }, "Change key: moves the tonic, all chords, top lines, air and arp tones, and event pitches together"),
      move(-1), move(1)));
}

function transposeAll(n) {
  commit(() => transpose(S.prog, n));
  toast(`Moved to ${Music.pcName(S.prog.key.tonic)} ${S.prog.key.mode}`);
}

// ── Harmony: chord cards ─────────────────────────────────────────────────────
function drawHarmonyTab(ed, p) {
  ed.append(section("s-chords", "Harmony", "four chords = four pad variants, played in order with ~70 s crossfades",
    h("div", { class: "chords" }, p.chords.map((c, i) => chordCard(i))),
    h("p", { class: "hint" }, "Type a chord name (Am9, Fmaj7, G6/9, C/E) for a spread voicing like the built-in themes, click keys to add or remove notes, or edit the note list. Alt-click a key to set the top line (1st click: first half, 2nd: second half).")));
  ed.append(keySection(false));
}

const KB_LO = 36, KB_HI = 84;           // C2–C6
function chordCard(i) {
  const c = S.prog.chords[i];
  const nameIn = h("input", { class: "chordname", placeholder: Music.identify(c.notes) || "Am9", spellcheck: "false" });
  const label = h("span", { class: "chordlabel", "aria-live": "polite" }, Music.identify(c.notes) || "");
  const applyName = () => {
    const v = Music.voice(nameIn.value);
    nameIn.classList.toggle("bad", !!nameIn.value.trim() && !v);
    if (v) { act(() => { c.notes = v; refresh(); }); nameIn.value = ""; nameIn.placeholder = Music.identify(v); }
  };
  nameIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); applyName(); } });
  nameIn.addEventListener("blur", applyName);

  const listIn = h("input", { class: "notes", spellcheck: "false" });
  listIn.addEventListener("input", () => {
    const { notes, bad } = Music.parseList(listIn.value);
    listIn.classList.toggle("bad", !!bad.length);
    if (!bad.length && notes.length) { c.notes = notes; refresh(false); changed(); }
  });

  const kb = h("div", { class: "kb", role: "group", "aria-label": `Chord ${i + 1} keyboard: click to add or remove a note, alt-click for the top line` });
  const tops = [topInput(i, 0), topInput(i, 1)];
  const onKey = (m, alt) => {
    histCommit();
    if (alt) {                                   // set top line: first, then second half
      const t = c.top ? [...c.top] : [m, m];
      S.topNext = S.topNext === `${i}:1` ? `${i}:0` : `${i}:1`;
      if (S.topNext === `${i}:1`) t[0] = m; else t[1] = m;
      c.top = t;
    } else if (c.notes.includes(m)) { if (c.notes.length > 2) c.notes = c.notes.filter((n) => n !== m); }
    else c.notes = [...c.notes, m];
    ping(m); refresh(); changed(); histCommit();
  };
  function refresh(rewriteList = true) {
    c.notes = [...new Set(c.notes)].sort((a, b) => a - b);
    if (rewriteList) listIn.value = Music.list(c.notes);
    label.textContent = Music.identify(c.notes);
    tops.forEach((t, k) => { if (document.activeElement !== t) t.value = c.top ? Music.name(c.top[k]) : ""; });
    drawKeyboard(kb, c, onKey);
    drawSketchChords();
  }
  const shift = (n) => () => act(() => {
    c.notes = c.notes.map((x) => x + n);
    if (c.top) c.top = c.top.map((x) => x + n);
    refresh();
  });
  const j = (i + 1) % 4;
  const copyNext = () => { commit(() => (S.prog.chords[j] = clone(c))); toast(`Copied to chord ${j + 1}`); };
  tops.forEach((t) => t.addEventListener("input", () => drawKeyboard(kb, c, onKey)));
  refresh();
  const btn = (title, txt, onclick) => h("button", { class: "small ghost", type: "button", title, "aria-label": title, onclick }, txt);
  return h("div", { class: "chord-card" },
    h("div", { class: "chord-head" }, h("strong", {}, `Chord ${i + 1}`), label,
      btn("Hear this chord", "▶ Hear", () => playChord(i))),
    kb,
    h("div", { class: "chord-controls" },
      field("Chord name", nameIn),
      group("Move", h("div", { class: "row tight" },
        btn("Down a semitone", "♭", shift(-1)), btn("Up a semitone", "♯", shift(1)),
        btn("Down an octave", "8↓", shift(-12)), btn("Up an octave", "8↑", shift(12)),
        btn(`Copy to chord ${j + 1}`, "⧉", copyNext))),
      field("Notes", listIn),
      h("div", { class: "grid2 tops" },
        field("Top line, 1st half", tops[0]),
        field("2nd half", tops[1]))));
}

function drawKeyboard(el, c, onKey) {
  const whites = [], blacks = [];
  const isBlack = (m) => [1, 3, 6, 8, 10].includes(m % 12);
  let wi = 0;
  for (let m = KB_LO; m <= KB_HI; m++) {
    const on = c.notes.includes(m), top = c.top && c.top.includes(m);
    const cls = `${on ? " on" : ""}${top ? " tl" : ""}`;
    const title = `${Music.name(m)}${on ? " (in chord)" : ""}${top ? " (top line)" : ""}`;
    const key = h("div", { title, onmousedown: (e) => { e.preventDefault(); onKey(m, e.altKey); } });
    if (isBlack(m)) { key.className = `bk${cls}`; key.style.left = `calc(${wi} * var(--w) - var(--w) * 0.32)`; blacks.push(key); }
    else { key.className = `wk${cls}`; if (m % 12 === 0) key.append(h("span", {}, Music.name(m))); whites.push(key); wi++; }
  }
  el.style.setProperty("--n", wi);
  el.replaceChildren(...whites, ...blacks);
}

// Two inputs edit one [first, second] pair; both empty clears the top line.
function topInput(i, k) {
  const el = h("input", { class: "notes", placeholder: "—", spellcheck: "false" });
  const top = S.prog.chords[i].top;
  el.value = top ? Music.name(top[k]) : "";
  el.addEventListener("input", () => {
    const c = S.prog.chords[i], other = el.closest(".grid2").querySelectorAll("input")[1 - k];
    const a = Music.parse(el.value), b = Music.parse(other.value);
    const empty = !el.value.trim() && !other.value.trim();
    el.classList.toggle("bad", !!el.value.trim() && a === null);
    if (empty) c.top = null;
    else if (a !== null && b !== null) c.top = k === 0 ? [a, b] : [b, a];
    changed();
  });
  return el;
}

// ── Layers ───────────────────────────────────────────────────────────────────
function drawLayersTab(ed, p, opts) {
  ed.append(section("s-inst", "Instruments", "Surge XT patches; body and halo swap roles on alternate chords",
    h("div", { class: "grid2" },
      field("Body (full chord)", patchPicker("instruments.body")),
      field("Halo (upper voices, ~7 dB under)", patchPicker("instruments.halo")))));

  const airKind = p.air.surge !== undefined ? "surge" : p.air.proc;
  const airBody = [];
  if (airKind === "surge") airBody.push(field("Patch", patchPicker("air.surge")));
  if (airKind === "surge" || airKind === "crystal") airBody.push(field("Tones", tonesField("air.tones", 72, 91), "consonant over all four chords"));
  const airSel = select("_airkind", [["surge", "Surge patch"], ...opts.airProcs.map((k) => [k, `procedural: ${k.replace("_", " ")}`])], { onchange: setAirKind });
  airSel.value = airKind;
  ed.append(section("s-air", "Air", "high shimmer layer: two 30 s variants",
    h("div", { class: "grid2" }, field("Source", airSel), ...airBody)));

  const texSel = select("_tex", [["", "none"], ...opts.textures.map((t) => [t, t.replace("_", " ")])], {
    onchange: (v) => commit(() => (S.prog.texture = v ? { preset: v, gain: S.prog.texture?.gain ?? 0.25 } : null)) });
  texSel.value = p.texture?.preset || "";
  ed.append(section("s-tex", "Texture", "environmental bed, ~15–20 dB under the pads",
    h("div", { class: "grid2" }, field("Preset", texSel),
      p.texture ? field("Gain", number("texture.gain", { min: 0, max: 0.8, step: 0.01 })) : h("span"))));
}

function setAirKind(kind) {
  commit(() => {
    const prev = S.prog.air, tones = prev.tones || [76, 79, 81, 83, 88];
    S.prog.air = kind === "surge" ? { surge: prev.surge || "patches_factory/Pads/Distant", tones }
      : kind === "crystal" ? { proc: "crystal", tones } : { proc: kind };
  });
}

// ── Space ────────────────────────────────────────────────────────────────────
function drawSpaceTab(ed) {
  ed.append(section("s-bands", "Bands & space", null,
    h("div", { class: "grid2" },
      field("Pad low-pass", number("bands.padLowPassHz", { min: 1000, max: 16000, log: true, unit: "Hz" }), "lower = darker pads"),
      field("Air high-pass", number("bands.airHighPassHz", { min: 200, max: 6000, log: true, unit: "Hz" }), "higher = thinner, airier shimmer"),
      field("Breath depth", number("breathDb", { min: 0, max: 12, step: 0.5, unit: "dB", fallback: 5 }), "high-shelf dip once per loop"),
      field("Drone gain", number("droneGain", { min: 0, max: 1.5, step: 0.01, fallback: 0.6 })),
      field("Reverb length (RT60)", number("reverb.rt60Sec", { min: 0.5, max: 12, step: 0.1, unit: "s" })),
      field("Reverb amount", number("reverb.wet", { min: 0, max: 0.6, step: 0.01 }))),
    h("div", { class: "derived", id: "derived" })));
}

export function drawDerived() {
  const el = $("#derived"); if (!el) return;
  const c = engineCutoff(S.prog);
  el.replaceChildren(h("span", {}, "Engine default depth "), h("b", {}, c.depth),
    h("span", {}, " → whole-mix low-pass "), h("b", {}, `${c.open} Hz`), h("span", {}, " at the start, "),
    h("b", {}, `${c.maintain} Hz`), h("span", {}, ` mid-session (${S.prog.category} arc, brightness ${c.b}).`),
    h("span", { class: "muted" }, " The preview mix and the sketch use the mid-session value."));
}

// ── Events ───────────────────────────────────────────────────────────────────
function eventsSection() {
  const evs = S.prog.events || {};
  const rows = Object.entries(evs).map(([name, ev]) => {
    const m = /^synth:(bowl|bell|gong):([\d.]+)$/.exec(ev.asset || "") || [null, "bowl", "220"];
    const upd = (fn) => { fn(S.prog.events[name]); changed(); };
    const nm = h("input", { class: "evname", "aria-label": "Event name" }); nm.value = name;
    nm.addEventListener("change", () => {
      const nn = nm.value.trim(); if (!nn || nn === name || S.prog.events[nn]) { nm.value = name; return; }
      commit(() => { S.prog.events = Object.fromEntries(Object.entries(S.prog.events).map(([k, v]) => [k === name ? nn : k, v])); });
    });
    const kind = h("select", { "aria-label": `${name}: sound` }, S.env.options.eventSynths.map((k) => h("option", { value: k }, k))); kind.value = m[1];
    const hz = h("input", { type: "number", min: 20, max: 8000, step: 1, class: "num", "aria-label": `${name}: pitch (Hz)` }); hz.value = m[2];
    const note = h("span", { class: "muted small" }, Music.nearest(Number(m[2])));
    const asset = () => { if (!(Number(hz.value) > 0)) return; upd((e) => { e.asset = `synth:${kind.value}:${Number(hz.value)}`; note.textContent = Music.nearest(Number(hz.value)); }); };
    kind.addEventListener("change", asset); hz.addEventListener("input", asset);
    const num = (label, get, put, attrs) => {
      const el = h("input", { type: "number", class: "num", "aria-label": `${name}: ${label}`, ...attrs }); el.value = get();
      el.addEventListener("input", () => el.value !== "" && upd((e) => put(e, Number(el.value))));
      return el;
    };
    const active = (e) => (e.activeWhen ??= { fromRatio: 0, toRatio: 1 });
    return h("tr", {},
      h("td", {}, nm), h("td", {}, kind), h("td", {}, hz, " ", note),
      h("td", {}, num("every (s)", () => ev.everySec, (e, v) => (e.everySec = v), { min: 5, max: 3600, step: 1 })),
      h("td", {}, num("gain", () => ev.gain, (e, v) => (e.gain = v), { min: 0, max: 1, step: 0.01 })),
      h("td", {}, num("active from", () => ev.activeWhen?.fromRatio ?? 0, (e, v) => (active(e).fromRatio = v), { min: 0, max: 1, step: 0.01 }),
        "–", num("active to", () => ev.activeWhen?.toRatio ?? 1, (e, v) => (active(e).toRatio = v), { min: 0, max: 1, step: 0.01 })),
      h("td", {},
        h("button", { class: "small ghost", type: "button", title: "Hear one strike", "aria-label": `Hear ${name}`, onclick: () => strikeOnce(kind.value, Number(hz.value), S.prog.events[name]?.gain) }, "▶"),
        h("button", { class: "small ghost", type: "button", title: "Remove", "aria-label": `Remove ${name}`, onclick: () => commit(() => delete S.prog.events[name]) }, "✕")));
  });
  const add = () => commit(() => {
    S.prog.events ||= {};
    let n = "bowl", i = 2; while (S.prog.events[n]) n = `bowl_${i++}`;
    const root = Music.hz(48 + (S.prog.key?.tonic ?? 0));
    S.prog.events[n] = { kind: "interval", asset: `synth:bowl:${Math.round(root)}`, everySec: 97, gain: 0.3, activeWhen: { fromRatio: 0.05, toRatio: 0.95 } };
  });
  return section("s-events", "Events", "struck one-shots the engine fires and humanises (pan, level, ±1 semitone)",
    rows.length ? h("table", { class: "events" },
      h("thead", {}, h("tr", {}, ["Name", "Sound", "Pitch (Hz)", "Every (s)", "Gain", "Active (of session)", ""].map((t) => h("th", {}, t)))),
      h("tbody", {}, rows)) : h("p", { class: "muted" }, "No events."),
    h("div", { class: "row" }, h("button", { class: "small", type: "button", onclick: add }, "+ Add event"),
      h("span", { class: "hint" }, "Co-prime periods (67, 97, 131 s…) keep the pattern from repeating. Only inharmonic sounds belong here; pitched glass stays in the air layer.")));
}

// ── Arp ──────────────────────────────────────────────────────────────────────
function arpSection() {
  const arp = S.prog.arp;
  const checkbox = (checked, onchange) => { const el = h("input", { type: "checkbox" }); el.checked = checked; el.addEventListener("change", () => onchange(el.checked)); return el; };
  const head = h("label", { class: "inline" },
    checkbox(!!arp, (on) => commit(() => (S.prog.arp = on ? clone(DEFAULT_ARP) : null))), " Arpeggiator layer");
  const sub = "optional moving layer: four variants by pattern and register";
  if (!arp) return [section("s-arp", "Arp", sub, head)];

  const tuple = (key, i, o) => number(`arp.${key}.${i}`, o);
  const phaserOn = checkbox(!!arp.phaser, (on) => commit(() => { if (on) S.prog.arp.phaser = [2, 0.5, 0.3]; else delete S.prog.arp.phaser; }));
  const octaves = checkbox(arp.octaves !== false, (on) => act(() => { if (on) delete S.prog.arp.octaves; else S.prog.arp.octaves = false; }));

  const stepsMode = Array.isArray(arp.steps) ? "custom" : arp.steps === "random" ? "random" : "patterns";
  const stepsSel = h("select", {}, h("option", { value: "patterns" }, "patterns (updown, up, broken, random walk)"),
    h("option", { value: "random" }, "random tones + rests"), h("option", { value: "custom" }, "custom step grid (JSON)"));
  stepsSel.value = stepsMode;
  stepsSel.addEventListener("change", () => commit(() => {
    const v = stepsSel.value;
    if (v === "patterns") delete S.prog.arp.steps; else if (v === "random") S.prog.arp.steps = "random";
    else S.prog.arp.steps = [[0, null, 2, 0, 3, null, 2, 4, 0, null, 2, 0, 5, 4, 2, null]];
  }));
  const cutMode = Array.isArray(arp.cutoffSteps) ? "custom" : arp.cutoffSteps === "random" ? "random" : "none";
  const cutSel = h("select", {}, h("option", { value: "none" }, "smooth sweep"), h("option", { value: "random" }, "random stepped accents"), h("option", { value: "custom" }, "custom accents (JSON)"));
  cutSel.value = cutMode;
  cutSel.addEventListener("change", () => commit(() => {
    const v = cutSel.value, a = S.prog.arp;
    if (v === "none") { delete a.cutoffSteps; delete a.lfoDepth; }
    else if (v === "random") { a.cutoffSteps = "random"; a.lfoDepth ??= 0.4; }
    else { a.cutoffSteps = [1, 0.3, 0.6, 0.3, 0.9, 0.3, 0.65, 0.4]; a.lfoDepth ??= 0.4; }
  }));
  const jsonField = (key) => {
    const el = h("textarea", { rows: 3, class: "mono", spellcheck: "false" }); el.value = JSON.stringify(arp[key]);
    el.addEventListener("input", () => { try { S.prog.arp[key] = JSON.parse(el.value); el.classList.remove("bad"); changed(); } catch { el.classList.add("bad"); } });
    return el;
  };
  const restOn = stepsMode !== "custom";
  const more = h("details", { class: "more" }, h("summary", {}, "More arp settings: sweeps, LFO, octaves, phaser, step grids"),
    h("div", { class: "grid2" },
      field("Sweeps per loop", number("arp.sweeps", { min: 1, max: 8, step: 1, fallback: 1 })),
      cutMode !== "none" ? field("LFO depth", number("arp.lfoDepth", { min: 0, max: 1, step: 0.01, fallback: 0.4 })) : h("span"),
      group("Octave variants", h("label", { class: "inline" }, octaves, " variants 2 and 4 shift ±1 octave")),
      group("Phaser", h("label", { class: "inline" }, phaserOn, " swirl"))),
    arp.phaser ? h("div", { class: "grid3" },
      field("Phaser cycles/loop", tuple("phaser", 0, { min: 1, max: 8, step: 1 })),
      field("Phaser depth", tuple("phaser", 1, { min: 0, max: 1, step: 0.01 })),
      field("Phaser mix", tuple("phaser", 2, { min: 0, max: 1, step: 0.01 }))) : null,
    stepsMode === "custom" ? field("Step grid", jsonField("steps"), "one list per variant; each step is a tone index (low→high) or null for a rest") : null,
    cutMode === "custom" ? field("Accents", jsonField("cutoffSteps"), "0–1 per step, cycles") : null);
  more.open = S.arpMore;
  more.addEventListener("toggle", () => (S.arpMore = more.open));
  return [
    section("s-arp", "Arp", sub, head,
      h("div", { class: "grid2" },
        field("Patch", patchPicker("arp.patch")),
        field("Tones", tonesField("arp.tones", 60, 79), "sit over all four chords"),
        field("Tempo", number("arp.bpm", { min: 40, max: 160, step: 1, unit: "bpm" })),
        field("Steps per beat", select("arp.division", [1, 2, 3, 4, 6, 8].map((d) => [d, String(d)]), { parse: Number })),
        field("Sequence", stepsSel),
        restOn ? field("Rest chance", number("arp.rest", { min: 0, max: 0.9, step: 0.01, fallback: 0 })) : h("span"),
        field("Gate (note length)", number("arp.gate", { min: 0.1, max: 1, step: 0.01, fallback: 0.7 })),
        field("Loop length", number("arp.bars", { min: 2, max: 32, step: 1, unit: "bars" })),
        field("Gain", number("arp.gain", { min: 0, max: 1.2, step: 0.01 })))),
    section("s-arpfx", "Arp filter & echo", null,
      h("div", { class: "grid2" },
        field("Filter motion", cutSel),
        field("Resonance", tuple("filter", 2, { min: 0, max: 0.9, step: 0.01 })),
        field("Filter low", tuple("filter", 0, { min: 100, max: 4000, log: true, unit: "Hz" })),
        field("Filter high", tuple("filter", 1, { min: 500, max: 16000, log: true, unit: "Hz" })),
        field("Echo (beats)", tuple("echo", 0, { min: 0.125, max: 2, step: 0.125 })),
        field("Echo feedback", tuple("echo", 1, { min: 0, max: 0.8, step: 0.01 })),
        field("Echo mix", tuple("echo", 2, { min: 0, max: 0.6, step: 0.01 }))),
      more),
  ];
}

// ── Advanced ─────────────────────────────────────────────────────────────────
function advancedSection() {
  const extras = h("textarea", { rows: 3, class: "mono", spellcheck: "false" });
  extras.value = JSON.stringify(S.prog.extras || {});
  extras.addEventListener("input", () => { try { S.prog.extras = JSON.parse(extras.value || "{}"); extras.classList.remove("bad"); changed(); } catch { extras.classList.add("bad"); } });
  // edits here are not live: Ctrl/⌘Z is the textarea's own undo until Apply
  const raw = h("textarea", { rows: 16, class: "mono", spellcheck: "false", "data-native-undo": "", "aria-label": "Program JSON" });
  const apply = () => {
    let p;
    try { p = JSON.parse(raw.value); } catch (e) { return toast(`Invalid JSON: ${e.message}`, "bad"); }
    const missing = missingParts(p);
    if (missing.length) return toast(`Not applied: the program needs ${missing.join(", ")}`, "bad");
    commit(() => (S.prog = p)); toast("Applied");
  };
  const det = h("details", {}, h("summary", {}, "Program JSON"), raw,
    h("div", { class: "row" }, h("button", { class: "small", type: "button", onclick: apply }, "Apply JSON")));
  det.addEventListener("toggle", () => { if (det.open) raw.value = JSON.stringify(S.prog, null, 2); });
  return section("s-adv", "Advanced", null,
    field("Extras", extras, `per pad variant, e.g. {"pad1": {"sing": [[57, 4.0, 26.0, 1.0]]}}: a rubbed bowl (MIDI, start s, length s, level)`),
    det);
}

// the chord strip under the sketch player
export function drawSketchChords() {
  $("#sketchChords").replaceChildren(...S.prog.chords.map((c, i) =>
    h("span", { title: Music.list(c.notes) }, `${i + 1} · ${c.notes.length ? Music.name(Math.min(...c.notes)) : "—"}`)));
}
