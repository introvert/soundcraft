// The open program, app state, and undo/redo. No DOM: the app registers hooks
// for "the program changed" and "history moved".

export const S = {
  env: null, library: { saved: [], builtin: [] },
  prog: null, source: "new", savedJson: null, loadedSlug: null, errors: [],
  job: null, renders: null,
  tab: "harmony", slugTouched: false, topNext: null, arpMore: false, warnedBuiltin: {},
};

export const clone = (x) => JSON.parse(JSON.stringify(x));
export const getPath = (o, path) => path.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
export const setPath = (o, path, v) => { const ks = path.split("."); const last = ks.pop(); const t = ks.reduce((a, k) => (a[k] ??= {}), o); t[last] = v; };
export const dirty = () => !!S.prog && JSON.stringify(S.prog) !== S.savedJson;

const hooks = { change: () => {}, history: () => {}, restore: () => {} };
export const setHooks = (h) => Object.assign(hooks, h);

// ── undo / redo ──────────────────────────────────────────────────────────────
// Typing and slider drags within 600 ms coalesce into one step; discrete actions
// (buttons, keys, pickers, selects) go through `act`, one step each.
const H = { past: [], future: [], last: null, timer: null };
const canUndo = () => H.past.length > 0 || JSON.stringify(S.prog) !== H.last;
const canRedo = () => H.future.length > 0;
const drawHistory = () => hooks.history(canUndo(), canRedo());

export function histReset() {
  clearTimeout(H.timer);
  H.past = []; H.future = []; H.last = JSON.stringify(S.prog);
  drawHistory();
}

export function histCommit() {
  clearTimeout(H.timer);
  const now = JSON.stringify(S.prog);
  if (now === H.last) return;
  H.past.push(H.last); if (H.past.length > 200) H.past.shift();
  H.future = []; H.last = now; drawHistory();
}

export function histStep(dir) {
  histCommit();
  const from = dir < 0 ? H.past : H.future, to = dir < 0 ? H.future : H.past;
  if (!from.length) return false;
  to.push(H.last); H.last = from.pop();
  S.prog = JSON.parse(H.last);
  hooks.restore(); drawHistory();
  return true;
}

// The program was edited (touch) or only re-shown (touch = false). `record` = false
// for changes that must not open a history step (undo/redo itself).
export function changed(touch = true, record = true) {
  if (touch && record) { clearTimeout(H.timer); H.timer = setTimeout(histCommit, 600); drawHistory(); }
  hooks.change(touch);
}

export function act(fn) { histCommit(); fn(); changed(); histCommit(); }
export const set = (path, v) => { setPath(S.prog, path, v); changed(); };
