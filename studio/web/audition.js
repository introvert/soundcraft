// One-shot previews: a key click, one chord, one event strike. They share one
// preview Sketch, so clicking again replaces the last preview instead of stacking
// AudioContexts.
import { Music } from "./music.js";
import { Sketch } from "./sketch.js";
import { S } from "./state.js";

let pingCtx;
export function ping(m) {
  try {
    pingCtx ||= new (window.AudioContext || window.webkitAudioContext)();
    const t = pingCtx.currentTime, o = pingCtx.createOscillator(), g = pingCtx.createGain();
    o.type = "triangle"; o.frequency.value = Music.hz(m);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.12, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 1.2);
    o.connect(g).connect(pingCtx.destination); o.start(t); o.stop(t + 1.3);
  } catch { /* no audio */ }
}

let preview = null, previewTimer = null;
async function startPreview(overrides, ms, setup = () => {}) {
  preview?.stop(); clearTimeout(previewTimer);
  const s = (preview = new Sketch(() => ({ ...S.prog, events: {}, arp: null, texture: null, air: { proc: "none" }, ...overrides }), { repeat: false }));
  setup(s);
  await s.start();
  previewTimer = setTimeout(() => { s.stop(); if (preview === s) preview = null; }, ms);
  return s;
}

export function playChord(i) {
  const c = S.prog.chords[i];
  return startPreview({ chords: [c, c, c, c], droneGain: 0.3 }, 9000, (s) => (s.chordSec = 6));
}

export async function strikeOnce(kind, hz, gain) {
  const s = await startPreview({ chords: [], droneGain: 0 }, { bowl: 14000, bell: 5000, gong: 16000 }[kind] ?? 8000);
  s.strike(kind, hz, gain ?? 0.4);
}
