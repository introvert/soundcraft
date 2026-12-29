// SoundCraft Studio entry point: boot, library, documents (open / save / import /
// download / duplicate / delete), validation and the global keys.
//
// Modules (plain ES modules, no build step):
//   state.js    open program, undo/redo        dom.js      h(), api(), toast, dialog
//   model.js    program format + engine maths  music.js    note names, chord symbols
//   widgets.js  bound form controls            editor.js   the tabs
//   sketch.js   Web Audio sketch               audition.js one-shot previews
//   jobs.js     render jobs + Listen panel
import { $, h, api, toast, dialog, initDialog } from "./dom.js";
import { SLUG_RE, safeColor, missingParts } from "./model.js";
import { S, clone, dirty, setHooks, changed, histReset, histStep } from "./state.js";
import { field } from "./widgets.js";
import { initTab, drawEditor, drawTabs, drawDerived } from "./editor.js";
import { Sketch } from "./sketch.js";
import { drawRenderButtons, validateButtons, markStale, loadRenders, loadRendersSoon, startJob, cancelJob, resumeJobs, onJobFinished } from "./jobs.js";

const sketch = new Sketch(() => S.prog, { onChord: (i) => {
  document.querySelectorAll(".chord-card").forEach((c, k) => c.classList.toggle("playing", k === i));
  document.querySelectorAll("#sketchChords span").forEach((c, k) => c.classList.toggle("on", k === i));
} });

const remember = (slug, source) => { try { localStorage.setItem("studio.last", JSON.stringify({ slug, source })); } catch { /* private mode */ } };
const recall = () => { try { return JSON.parse(localStorage.getItem("studio.last") || "null"); } catch { return null; } };

// ── boot ─────────────────────────────────────────────────────────────────────
async function boot() {
  initDialog();
  initTab();
  setHooks({ change: programChanged, history: drawHistButtons, restore: restored });
  onJobFinished(() => refreshLibrary().catch(() => {}));
  S.env = await api("GET", "/api/env");
  renderEnv();
  await refreshLibrary();
  const last = recall(), lib = S.library;
  if (last && (last.source === "builtin" ? lib.builtin : lib.saved).some((p) => p.slug === last.slug)) await openProgram(last.slug, last.source);
  else if (lib.saved[0]) await openProgram(lib.saved[0].slug, "saved");
  else if (lib.builtin[0]) await openProgram(lib.builtin[0].slug, "builtin");
  else $("#editor").append(h("p", { class: "muted" }, "No programs or built-in themes found: is compose on SOUNDFOCUS_GENERATION?"));
  wireGlobal();
}

function renderEnv() {
  const e = S.env;
  $("#envInfo").replaceChildren(
    h("div", { class: e.generationFound ? "ok" : "bad" }, e.generationFound ? "compose ✓" : "compose not found"),
    h("div", { class: "muted", title: e.generation }, e.generation.replace(/^\/(Users|home)\/[^/]+/, "~")),
    h("div", { class: e.surgeInstalled ? "ok" : "bad" }, e.surgeInstalled ? `Surge XT ✓ · ${e.options.patches.length} patches` : "Surge XT not found: renders will fail"),
    ...(e.programErrors || []).map((err) => h("div", { class: "bad", title: err }, `skipped invalid program: ${err}`)),
  );
}

// ── library ──────────────────────────────────────────────────────────────────
async function refreshLibrary() {
  S.library = await api("GET", "/api/programs");
  drawLibrary();
}

function drawLibrary() {
  const q = $("#libFilter").value.trim().toLowerCase();
  const item = (p, source) => {
    const active = S.prog && S.prog.slug === p.slug && S.source === source;
    const open = () => openProgram(p.slug, source);
    return h("li", {
      class: active ? "active" : "", title: p.slug, tabindex: "0", role: "button", "aria-current": active ? "true" : null,
      onclick: open, onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } },
    }, h("span", { class: "swatch", style: `background:#${safeColor(p.color)}` }), h("span", { class: "nm" }, p.name),
       h("span", { class: "cat" }, p.category || ""), p.rendered ? h("span", { class: "dot", title: "rendered" }) : null);
  };
  const f = (list) => list.filter((p) => !q || `${p.name} ${p.slug} ${p.category}`.toLowerCase().includes(q));
  const saved = f(S.library.saved), builtin = f(S.library.builtin);
  $("#libSaved").replaceChildren(...(saved.length ? saved.map((p) => item(p, "saved")) : [h("li", { class: "empty" }, "None yet. Save one.")]));
  $("#libBuiltin").replaceChildren(...builtin.map((p) => item(p, "builtin")));
}

// ── documents ────────────────────────────────────────────────────────────────
async function confirmDiscard() {
  if (!dirty()) return true;
  return (await dialog("Discard unsaved changes?", h("p", {}, `${S.prog.name} has unsaved edits.`), "Discard")) !== null;
}

async function openProgram(slug, source) {
  if (!(await confirmDiscard())) return;
  try { load(await api("GET", `/api/programs/${encodeURIComponent(slug)}?source=${source}`), source); }
  catch (e) { toast(`Couldn't open ${slug}: ${e.message}`, "bad"); }
}

function load(prog, source) {
  S.prog = prog; S.source = source;
  S.savedJson = source === "new" ? null : JSON.stringify(prog);
  S.loadedSlug = source === "saved" ? prog.slug : null;
  S.slugTouched = false; S.topNext = null; S.renders = null;
  if (source !== "new") remember(prog.slug, source);
  histReset(); drawEditor(); changed(false); drawLibrary(); loadRenders();
}

async function newProgram() {
  if (!(await confirmDiscard())) return;
  const first = S.library.builtin[0]; if (!first) return toast("No built-in theme to start from.", "bad");
  try {
    const p = clone(await api("GET", `/api/programs/${encodeURIComponent(first.slug)}?source=builtin`));
    Object.assign(p, { slug: uniqueSlug("untitled"), name: "Untitled", description: "", tags: [], events: {}, arp: null, extras: {}, texture: null });
    load(p, "new");
  } catch (e) { toast(e.message, "bad"); }
}

function uniqueSlug(base) {
  const taken = new Set([...S.library.saved, ...S.library.builtin].map((p) => p.slug));
  let s = base, i = 2; while (taken.has(s)) s = `${base}_${i++}`; return s;
}

async function save() {
  if (S.errors.length) return toast("Fix the problems listed at the top first.", "bad");
  const slug = S.prog.slug;
  const builtin = S.library.builtin.some((p) => p.slug === slug);
  // ask before replacing a saved file this document wasn't opened from (also after a slug edit)
  if (S.library.saved.some((p) => p.slug === slug) && S.loadedSlug !== slug) {
    if ((await dialog("Overwrite?", h("p", {}, `programs/${slug}.json already exists.`), "Overwrite")) === null) return;
  }
  try {
    await api("PUT", `/api/programs/${slug}`, S.prog);
    S.source = "saved"; S.savedJson = JSON.stringify(S.prog); S.loadedSlug = slug;
    remember(slug, "saved");
    toast(`Saved programs/${slug}.json${builtin ? " (overrides the built-in theme when rendered from here)" : ""}`);
    changed(false); await refreshLibrary();
  } catch (e) { toast(e.message, "bad"); }
}

function exportJson() {
  const blob = new Blob([JSON.stringify(S.prog, null, 2) + "\n"], { type: "application/json" });
  const a = h("a", { href: URL.createObjectURL(blob), download: `${S.prog.slug}.json` }); a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

async function importJson(file) {
  if (!(await confirmDiscard())) return;
  let p;
  try { p = JSON.parse(await file.text()); } catch (e) { return toast(`Not JSON: ${e.message}`, "bad"); }
  const missing = missingParts(p);
  if (missing.length) return toast(`Not a program the editor can open: needs ${missing.join(", ")}`, "bad");
  try {
    const { errors } = await api("POST", "/api/validate", p);
    load(p, "new");
    if (errors.length) toast(`Imported with ${errors.length} problem(s)`, "bad");
  } catch (e) { toast(`Not a program: ${e.message}`, "bad"); }
}

async function deleteProgram() {
  if (S.source !== "saved") return toast("Only saved programs can be deleted.", "bad");
  const slug = S.prog.slug;
  if ((await dialog("Delete program?", h("p", {}, `Delete programs/${slug}.json? Its renders stay in compose/${slug}/.`), "Delete")) === null) return;
  try {
    await api("DELETE", `/api/programs/${slug}`);
    toast(`Deleted programs/${slug}.json`);
    S.source = "new"; S.savedJson = null; S.loadedSlug = null;   // still open, now unsaved
    await refreshLibrary(); changed(false);
  } catch (e) { toast(e.message, "bad"); }
}

async function duplicate() {
  const name = h("input", { value: `${S.prog.name} copy` }), slug = h("input", { value: uniqueSlug(`${S.prog.slug}_copy`), spellcheck: "false" });
  if ((await dialog("Duplicate as", h("div", {}, field("Name", name), field("Slug", slug)), "Duplicate")) === null) return;
  const p = clone(S.prog); p.name = name.value.trim() || p.name; p.slug = slug.value.trim();
  load(p, "new");                    // the original's file is untouched; edits carry into the copy
  S.slugTouched = true;
  if (!SLUG_RE.test(p.slug)) toast("That slug isn't valid yet: fix it on the Sound tab.", "bad");
}

// ── reacting to edits ────────────────────────────────────────────────────────
function drawDocHeader() {
  const p = S.prog; if (!p) return;
  $("#docTitle").textContent = p.name || "Untitled";
  $("#docSwatch").style.background = `#${safeColor(p.color)}`;
  $("#docSource").textContent = { saved: `programs/${p.slug}.json`, builtin: "built-in · not saved", new: "new · not saved" }[S.source];
  $("#docDirty").hidden = !dirty();
  $("#btnDelete").hidden = S.source !== "saved";
}

function programChanged(touch) {
  drawDocHeader();
  sketch.update(S.prog);              // also on open / undo: the sketch follows whatever is shown
  scheduleValidate(touch ? 250 : 0);
  drawDerived(); drawRenderButtons(); markStale(); drawTabs();
}

function restored() {                 // undo / redo replaced S.prog
  drawEditor(); changed(true, false); loadRendersSoon();
}

let validateTimer, validateSeq = 0;
function scheduleValidate(ms) { clearTimeout(validateTimer); validateTimer = setTimeout(validate, ms); }
async function validate() {
  const seq = ++validateSeq;
  let errors;
  try { errors = (await api("POST", "/api/validate", S.prog)).errors; } catch (e) { errors = [`Couldn't validate: ${e.message}`]; }
  if (seq !== validateSeq) return;    // an older answer arriving after a newer one
  S.errors = errors;
  const box = $("#errors");
  box.hidden = !errors.length;
  box.replaceChildren(h("strong", {}, `${errors.length} problem${errors.length === 1 ? "" : "s"}`), h("ul", {}, errors.map((e) => h("li", {}, e))));
  $("#btnSave").disabled = !!errors.length;
  drawTabs(); validateButtons();
}

function drawHistButtons(canUndo, canRedo) {
  const u = $("#btnUndo"), r = $("#btnRedo");
  if (u) { u.disabled = !canUndo; r.disabled = !canRedo; }
}

function undoRedo(dir) { if (histStep(dir)) toast(dir < 0 ? "Undone" : "Redone"); }

// ── global wiring ────────────────────────────────────────────────────────────
function wireGlobal() {
  $("#btnSave").addEventListener("click", save);
  $("#btnExport").addEventListener("click", exportJson);
  $("#btnImport").addEventListener("click", () => $("#fileImport").click());
  $("#fileImport").addEventListener("change", (e) => { if (e.target.files[0]) importJson(e.target.files[0]); e.target.value = ""; });
  $("#btnNew").addEventListener("click", newProgram);
  $("#btnDelete").addEventListener("click", deleteProgram);
  $("#btnDuplicate").addEventListener("click", duplicate);
  $("#btnUndo").addEventListener("click", () => undoRedo(-1));
  $("#btnRedo").addEventListener("click", () => undoRedo(1));
  $("#libFilter").addEventListener("input", drawLibrary);
  $("#btnBuild").addEventListener("click", () => startJob("full"));
  $("#btnCancel").addEventListener("click", cancelJob);
  $("#btnSketch").addEventListener("click", async () => {
    const btn = $("#btnSketch");
    if (sketch.playing) sketch.stop();
    else { sketch.chordSec = Number($("#sketchLen").value); await sketch.start(); }
    btn.textContent = sketch.playing ? "■ Stop sketch" : "▶ Play sketch";
    btn.setAttribute("aria-pressed", String(sketch.playing));
  });
  $("#sketchLen").addEventListener("change", () => (sketch.chordSec = Number($("#sketchLen").value)));
  $("#sketchVol").addEventListener("input", (e) => sketch.setVolume(Number(e.target.value)));

  document.addEventListener("keydown", (e) => {
    if (!(e.metaKey || e.ctrlKey) || e.altKey || $("#dlg").open) return;
    const k = e.key.toLowerCase();
    if (k === "s") { e.preventDefault(); save(); return; }
    if (k !== "z" && k !== "y") return;
    if (e.target.closest?.("[data-native-undo]")) return;    // text that isn't the program yet
    e.preventDefault(); undoRedo(k === "y" || e.shiftKey ? 1 : -1);
  });
  window.addEventListener("beforeunload", (e) => { if (dirty()) { e.preventDefault(); e.returnValue = ""; } });
  drawDocHeader();
  resumeJobs();
}

boot().catch((e) => { document.body.prepend(h("div", { class: "fatal", role: "alert" }, `Studio failed to start: ${e.message}`)); console.error(e); });
