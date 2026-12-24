// What the UI knows about the program format and the engine, without any DOM:
// defaults, slug rules, the engine's whole-mix low-pass, and key changes.

export const SLUG_RE = /^[a-z][a-z0-9_]{1,47}$/;
export const HEX_RE = /^[0-9a-f]{6}$/i;
export const safeColor = (c) => (HEX_RE.test(c || "") ? c : "333333");

export const DEFAULT_ARP = {
  patch: "patches_factory/Keys/Soft Suitcase", bpm: 72, division: 2, bars: 8, tones: [65, 67, 69, 72, 74, 77],
  gate: 0.75, filter: [800, 4000, 0.3], echo: [0.75, 0.3, 0.2], gain: 0.75,
};

// "Night Drive 2" -> "night_drive_2" (a new program's slug follows its name)
export const slugify = (name) =>
  name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").replace(/^(\d)/, "s$1") || "untitled";

// The parts the editor draws unconditionally. A program missing one would break the
// editor rather than show a validation message, so import / Apply JSON refuse it.
export function missingParts(p) {
  if (!p || typeof p !== "object" || Array.isArray(p)) return ["a JSON object"];
  const out = [];
  if (!Array.isArray(p.chords) || p.chords.length !== 4 || !p.chords.every((c) => Array.isArray(c?.notes)))
    out.push("chords (four, each with notes)");
  for (const k of ["key", "air", "bands", "reverb", "instruments"])
    if (!p[k] || typeof p[k] !== "object") out.push(k);
  return out;
}

// compose/arcs.py ARCS[category] maintain-phase brightness: what compose.preview renders at
const MAINTAIN_BRIGHTNESS = { sleep: 0.7, focus: 1.0, energy: 1.15, calm: 0.88, meditate: 0.85, explore: 1.0, nature: 0.95 };
export function engineCutoff(p) {
  const lp = Number(p.bands?.padLowPassHz) || 8000;
  const depth = Math.round(Math.min(0.85, Math.max(0.1, 1 - (Math.min(lp, 7600) - 400) / 7600)) * 100) / 100;
  const b = MAINTAIN_BRIGHTNESS[p.category] ?? 1;
  return { depth, b, open: Math.round(400 + (1 - depth) * 7600), maintain: Math.round(400 + Math.min(1, (1 - depth) * b) * 7600) };
}

// Move everything pitched by n semitones, in place: tonic, chords, top lines, air and
// arp tones, synth event pitches and extras' sung bowls.
export function transpose(p, n) {
  const up = (x) => x + n;
  p.key.tonic = (((p.key.tonic + n) % 12) + 12) % 12;
  p.chords.forEach((c) => { c.notes = c.notes.map(up); if (c.top) c.top = c.top.map(up); });
  if (p.air?.tones) p.air.tones = p.air.tones.map(up);
  if (p.arp?.tones) p.arp.tones = p.arp.tones.map(up);
  for (const ev of Object.values(p.events || {})) {
    const m = /^synth:(\w+):([\d.]+)$/.exec(ev.asset || "");
    if (m) ev.asset = `synth:${m[1]}:${Math.round(Number(m[2]) * Math.pow(2, n / 12))}`;
  }
  for (const spec of Object.values(p.extras || {})) for (const s of spec?.sing || []) s[0] += n;
  return p;
}
