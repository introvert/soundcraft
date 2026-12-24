// Form controls bound to a path in the open program.
import { $, h, toast, dialog } from "./dom.js";
import { Music } from "./music.js";
import { S, getPath, setPath, set, act } from "./state.js";

// A labelled control. The <label> names its first control; any further inputs in it
// (the number box beside a slider) get the same name via aria-label.
export function field(label, control, hint) {
  const el = h("label", { class: "field" }, h("span", { class: "lbl" }, label), control, hint ? h("span", { class: "hint" }, hint) : null);
  const ctrls = [...(control.matches?.("input,select,textarea") ? [control] : []), ...control.querySelectorAll("input,select,textarea")];
  ctrls.slice(1).forEach((c) => c.hasAttribute("aria-label") || c.setAttribute("aria-label", label));
  return el;
}
// A titled group of several controls (buttons, checkbox + text). Not a <label>:
// clicking a label's text would press its first button.
export const group = (label, control, hint) =>
  h("div", { class: "field", role: "group", "aria-label": label }, h("span", { class: "lbl" }, label), control, hint ? h("span", { class: "hint" }, hint) : null);
export const section = (id, title, sub, ...body) => h("section", { class: "sec", id }, h("h2", {}, title, sub ? h("small", {}, sub) : null), ...body);

export function text(path, { placeholder, area } = {}) {
  const el = h(area ? "textarea" : "input", { placeholder, rows: area ? 2 : undefined, spellcheck: "false" });
  el.value = getPath(S.prog, path) ?? "";
  el.addEventListener("input", () => set(path, el.value));
  return el;
}

// slider + number box; `log` for frequencies
export function number(path, { min, max, step = 1, log = false, unit = "", fallback } = {}) {
  const v0 = getPath(S.prog, path) ?? fallback ?? min;
  const toR = (v) => (log ? Math.log(v) : v), fromR = (r) => (log ? Math.round(Math.exp(r)) : r);
  const range = h("input", { type: "range", min: toR(min), max: toR(max), step: log ? 0.001 : step });
  const num = h("input", { type: "number", min, max, step, class: "num" });
  range.value = toR(v0); num.value = v0;
  range.addEventListener("input", () => { const v = Number(fromR(Number(range.value)).toFixed(4)); num.value = v; set(path, v); });
  num.addEventListener("input", () => { if (num.value === "" || !Number.isFinite(Number(num.value))) return; const v = Number(num.value); range.value = toR(v); set(path, v); });
  return h("div", { class: "numfield" }, range, num, unit ? h("span", { class: "unit" }, unit) : null);
}

// options: ["a", "b"] or [[value, label], …]. A choice is one undo step.
export function select(path, options, { onchange, parse = (v) => v } = {}) {
  const el = h("select", {}, options.map((o) => (Array.isArray(o) ? h("option", { value: o[0] }, o[1]) : h("option", { value: o }, o))));
  el.value = String(getPath(S.prog, path) ?? "");
  el.addEventListener("change", () => (onchange ? onchange(el.value) : act(() => setPath(S.prog, path, parse(el.value)))));
  return el;
}

// a list of note names ("A2 E3 A3"), stored as MIDI numbers
export function notes(path, { placeholder } = {}) {
  const el = h("input", { class: "notes", placeholder: placeholder || "A2 E3 A3 C4", spellcheck: "false" });
  el.value = Music.list(getPath(S.prog, path));
  el.addEventListener("input", () => {
    const { notes, bad } = Music.parseList(el.value);
    el.classList.toggle("bad", !!bad.length);
    if (!bad.length) set(path, notes);
  });
  el.addEventListener("blur", () => { if (!el.classList.contains("bad")) el.value = Music.list(getPath(S.prog, path)); });
  return el;
}

// air / arp tones, with "Fit to chords"
export function tonesField(path, lo, hi) {
  const input = notes(path);
  const suggest = h("button", { class: "small", type: "button", title: "Use notes shared by the four chords, in this layer's register",
    onclick: () => {
      const cur = getPath(S.prog, path) || [];
      const a = cur.length ? Math.min(...cur) : lo, b = cur.length ? Math.max(...cur, a + 12) : hi;
      const t = Music.commonTones(S.prog.chords, a, b);
      if (!t.length) return toast("The chords share no notes to build from.", "bad");
      act(() => setPath(S.prog, path, t)); input.value = Music.list(t); toast(`Tones: ${Music.list(t)}`);
    } }, "Fit to chords");
  return h("div", { class: "row tight" }, input, suggest);
}

// ── patch picker: folder + name instead of a long path ─────────────────────────
function patchLabel(path) {
  const parts = (path || "").split("/");
  return { name: parts.at(-1) || "—", where: parts.slice(0, -1).join(" / ").replace("patches_factory", "Factory").replace("patches_3rdparty", "3rd party") };
}

export function patchPicker(path) {
  const btn = h("button", { class: "patch", type: "button" });
  const draw = () => { const l = patchLabel(getPath(S.prog, path)); btn.replaceChildren(h("span", { class: "pname" }, l.name), h("span", { class: "pwhere" }, l.where)); };
  draw();
  btn.addEventListener("click", async () => {
    const v = await choosePatch(getPath(S.prog, path));
    if (v) { act(() => setPath(S.prog, path, v)); draw(); }
  });
  return btn;
}

async function choosePatch(current) {
  const all = S.env.options.patches, used = new Set(S.env.options.usedPatches || []);
  const q = h("input", { placeholder: "Search patches…", autocomplete: "off", "aria-label": "Search patches" });
  const onlyUsed = h("input", { type: "checkbox" }); onlyUsed.checked = all.length === used.size;
  const custom = h("input", { placeholder: "or type a path: patches_factory/Pads/Still", spellcheck: "false", "aria-label": "Patch path" });
  custom.value = current || "";
  const list = h("div", { class: "patchlist", role: "listbox", "aria-label": "Patches" });
  let chosen = current;
  const pick = (p, el) => {
    chosen = p; custom.value = p;
    list.querySelectorAll(".pitem.on").forEach((x) => { x.classList.remove("on"); x.setAttribute("aria-selected", "false"); });
    el.classList.add("on"); el.setAttribute("aria-selected", "true");
  };
  const groupOf = (p) => { const parts = p.split("/"); return parts.length > 2 ? parts.at(-2) : parts[0]; };
  const draw = () => {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = all.filter((p) => (!onlyUsed.checked || used.has(p)) && words.every((w) => p.toLowerCase().includes(w)));
    const groups = {};
    for (const p of hits) (groups[groupOf(p)] ||= []).push(p);
    const order = Object.keys(groups).sort((a, b) => (b === "Pads") - (a === "Pads") || a.localeCompare(b));
    const item = (p) => {
      const l = patchLabel(p);
      return h("div", {
        class: `pitem${p === chosen ? " on" : ""}`, title: p, role: "option", tabindex: "0", "aria-selected": String(p === chosen),
        onclick: (e) => pick(p, e.currentTarget),
        ondblclick: () => { chosen = p; $("#dlg").close("ok"); },
        onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); chosen = p; $("#dlg").close("ok"); } },
      }, l.name, used.has(p) ? h("span", { class: "used", title: "used by a built-in theme" }, "●") : null, h("span", { class: "pwhere" }, l.where));
    };
    list.replaceChildren(...(hits.length
      ? order.map((g) => h("div", { class: "pgroup" }, h("h5", {}, g, h("small", {}, ` ${groups[g].length}`)), ...groups[g].map(item)))
      : [h("p", { class: "muted" }, "No patches match.")]));
  };
  q.addEventListener("input", draw); onlyUsed.addEventListener("change", draw);
  custom.addEventListener("input", () => (chosen = custom.value.trim()));
  draw();
  setTimeout(() => { q.focus(); list.querySelector(".on")?.scrollIntoView({ block: "center" }); }, 50);
  const ok = await dialog("Choose a Surge patch", h("div", { class: "picker" },
    h("div", { class: "row tight" }, q, h("label", { class: "inline nowrap" }, onlyUsed, " used in themes")), list, custom,
    h("p", { class: "hint" }, all.length === used.size
      ? "Surge's patch library wasn't found on this machine (SURGE_DATA), so only patches used by the built-in themes are listed."
      : "● = used by a built-in theme. Double-click or Enter to pick.")), "Use patch");
  return ok ? chosen : null;
}
