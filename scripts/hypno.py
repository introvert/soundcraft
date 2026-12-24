"""Polymeter soundscape renderer: odd melodic cycles (5, 7) against a 16-step grid, voices that
interlock, a filter as the arrangement. The techno original matches the reference analysis
(docs/references/aprs-it-was-just-a-dream.md); the meditative variations keep the idea without beats.
The presets live in presets.py; each soundscape is described in docs/soundscapes/.

    .venv/bin/python scripts/hypno.py                          # dream_cycle → tracks/dream_cycle/
    .venv/bin/python scripts/hypno.py still_water              # one variation
    .venv/bin/python scripts/hypno.py --all                    # every variation
    .venv/bin/python scripts/hypno.py --all --out /tmp/try     # every variation → /tmp/try/<preset>/
    .venv/bin/python scripts/hypno.py dream_cycle --no-beats --minutes 3 --out tracks/test

What the analysis found, and how it's built here:
  · 136 BPM, straight 16ths. Drums in 4: kick on every beat (~45 Hz body), closed hats on 8ths with the
    off-beat strongest, hats only in some sections.
  · A rumble: the kick through a long reverb, low-passed under ~110 Hz and ducked by the kick — a constant
    sub line around 45 Hz.
  · Everything melodic in 5 (slot 0 = the bass's downbeat):
        slot     0      1        2      3       4
        bass     root   root     ·      up      (up)        root + an upper note, 1/16 notes
        stab     ·      CHORD    root   root    fifth       the stab rests where the bass lands
    high echo line on a 10-step cycle (slots 3, 4, 9); harmony changes every 40 steps (2.5 bars).
    The bass varies every 20 steps (a low ghost note in slot 1).
  · Every note is one 16th; the delay and reverb make the stabs sound sustained. Stab synth: short
    (−6 dB in ~40 ms), ~1–1.4 kHz centroid, very wide. Bass: round, mono.
  · The arrangement is a filter on the music bus: one slow build, a slam shut, two more rises, close out.
  · Band levels per stem matched to the reference; mix at −11.4 LUFS.

Stems → <out>/stems/{kick,rumble,hats,bass,stabs,high,pads,air,perc,tex,vox}.wav (those the preset has),
<out>/mix.wav, <out>/sequence.json (the full preset as rendered, with bar and note counts).
A relative --out is taken from the repo root. Renders are deterministic for a given --seed.
"""
import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

import presets
import textures
import voices
from dsp import asym_drive, blep_osc, filt, hz, master, pan, pingpong, put, reverb, set_level, svf_lp
from presets import MACRO_BARS, VARIATIONS

SR = 48000
ROOT = Path(__file__).resolve().parent.parent

# Mix: rms level per stem (dB), measured in a band (lo, hi Hz) where given: matched to the reference.
# Levels are measured over the first BUSY of the piece (the part with everything playing).
STEM_DB = {"kick": (-16.0, None, 150), "rumble": (-22.0, None, None), "hats": (-36.7, 5000, None),
           "bass": (-18.0, None, 400), "stabs": (-29.0, 200, None), "high": (-36.0, None, None)}
BUSY = 0.6
# With beats, the kick ducks everything else: depth 0–1 and release (s) per stem.
SIDECHAIN = {"bass": (0.7, 0.12), "rumble": (0.95, 0.16), "stabs": (0.4, 0.12), "high": (0.3, 0.12),
             "pads": (0.6, 0.12)}
BUS_CUT = (700.0, 4.2)          # music-bus low-pass: 700 Hz · 2^(4.2 · macro), i.e. 0.7–13 kHz
HAT_CLIP = 1.25                 # hats soft-clip at 1.25 × their 99.99th-percentile peak


def lin_pan(y, p):
    """Linear pan, as on the drums and percussion: L·(1−p), R·(1+p)."""
    return np.stack([y * (1 - p), y * (1 + p)], 1)


# ── the score: time grid, harmony, events (no audio) ──────────────────────────
@dataclass
class Song:
    piece: dict
    n_bars: int
    step: float                 # one 16th, seconds
    n: int = 0                  # samples
    macro: np.ndarray = None    # arrangement filter 0–1, per sample

    def at(self, k):
        """Sample index of 16th step k."""
        return int(round(k * self.step * SR))

    def window(self, k):
        """The harmony window (chord) that step k falls in."""
        p = self.piece
        return p["harmony"][(k // p["windowSteps"]) % len(p["harmony"])]

    @property
    def steps(self):
        """Note steps: everything but the last bar, which is left for the tails."""
        return range((self.n_bars - 1) * 16)


def gated(k, slot, rules, cycle):
    """True if this slot rests on step k: rules {slot: n} drop the slot on every n-th cycle."""
    ev = rules.get(str(slot))
    return bool(ev) and (k // cycle) % ev != ev - 1


def in_sections(bar, secs):
    return any(a <= bar < b for a, b in secs)


def bass_events(s):
    """[(step, midi, velocity)] of the bass line on the cycle, with the low ghost every ghostEvery steps."""
    b, C, out = s.piece["bass"], s.piece["cycle"], []
    ge = b.get("ghostEvery", 0)
    for k in s.steps:
        slot = k % C
        for sl, idx, v in b["slots"]:
            if sl != slot or gated(k, slot, b.get("every", {}), C):
                continue
            note = s.window(k)["bass"][idx]
            if ge and slot == 1 and (k // C) % (ge // C) == (ge // C) - 1:
                note, v = s.window(k)["bass"][0] - 12, 0.7
            out.append((k, note, v))
    return out


def stab_events(s):
    """[(step, kind, notes, velocity)] of the interlock voice, with the accent cycle applied."""
    st, C, acc, out = s.piece["stab"], s.piece["cycle"], s.piece.get("accents"), []
    for k in s.steps:
        slot = k % C
        for sl, kind, v in st["slots"]:
            if sl != slot or gated(k, slot, st.get("every", {}), C):
                continue
            w = s.window(k)
            notes = w["chord"] if kind == "chord" else [w["root"] + 12] if kind == "root" else w["fifth"]
            if acc:
                v *= acc[len(out) % len(acc)]
            out.append((k, kind, notes, v))
    return out


def high_events(s):
    """[(step, midi, velocity)] of the sparkle line on its own cycle, inside highSections."""
    h, out = s.piece["high"], []
    for k in s.steps:
        if not in_sections(k // 16, s.piece["highSections"]):
            continue
        for sl, idx, v in h["slots"]:
            if k % h["cycle"] == sl:
                out.append((k, s.window(k)["high"][idx], v))
    return out


def macro_curve(s):
    """The arrangement filter 0–1 per sample: the preset's macro points, or a slow breath."""
    piece, n_bars = s.piece, s.n_bars
    t = np.arange(s.n) / SR / (16 * s.step)
    if "macroBreath" in piece:              # a slow breath instead of builds: lo…hi over `period` bars
        lo, hi, period = piece["macroBreath"]
        m = lo + (hi - lo) * (0.5 - 0.5 * np.cos(2 * np.pi * t / period))
        return m * np.clip(t / 8, 0, 1) * np.clip((n_bars - t) / 8, 0, 1)
    pts = piece["macro"]
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])


def form_gains(s):
    """Per-layer gain curves (per sample) from the form. Every boundary is snapped to a realignment of
    the cycle with the bar (lcm(C, 16) steps) and crossfaded over one realignment, so changes land
    where the ear gets a downbeat."""
    C = s.piece["cycle"]
    R = C * 16 // math.gcd(C, 16)                    # realignment, in steps
    total = s.n_bars * 16
    state, points = {}, {}                           # layer → current gain, [(step, gain)]
    for frac, changes in s.piece["form"]:
        st = int(round(frac * total / R)) * R
        for layer, g in changes.items():
            prev = state.get(layer, 0.0)
            pts = points.setdefault(layer, [(0, prev)] if st > 0 else [])
            pts += [(st, prev), (st + R, g)] if st > 0 else [(0, g)]
            state[layer] = g
    t = np.arange(s.n) / SR / s.step
    return {k: np.interp(t, [p[0] for p in v], [p[1] for p in v]) for k, v in points.items()}


# ── instruments: one note each ────────────────────────────────────────────────
def kick_hit(rng):
    t = np.arange(int(0.6 * SR)) / SR
    f = 45.0 + (240.0 - 45.0) * np.exp(-t / 0.04)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    click = filt(rng.standard_normal(len(t)), SR, 600, 3000, order=4) * np.exp(-t / 0.004) * 0.35
    # saturated, full-bodied: the reference's 150–600 Hz is only ~3.5 dB under its sub. The asymmetric
    # drive gives even + odd harmonics (the reference kick at 47 Hz carries 141, 199, 252 Hz).
    return asym_drive(body + click, 2.0, 0.3) * np.exp(-t / 0.35)


def hat_hit(rng, vel, open_):
    n = int(0.15 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n) / 3.0                    # flat noise: as much 2.5–6 kHz as above 6
    return noise * np.exp(-t / (0.03 if open_ else 0.0165)) * vel


def bass_note(midi, vel, decay, step):
    """Round bass: sine + a touch of 2nd, soft-clipped."""
    d = int(max(step * 2.6, decay * 5) * SR)
    t = np.arange(d) / SR
    ph = 2 * np.pi * hz(midi) * t
    y = np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.04 * np.sin(3 * ph)
    env = np.minimum(1, t / 0.004) * np.exp(-t / decay)
    return np.tanh(1.5 * y * env) / np.tanh(1.5) * vel


MALLET_PARTIALS = ((1.0, 1.0, 1.0), (2.76, 0.35, 0.35), (5.4, 0.12, 0.15), (8.93, 0.05, 0.08))  # ratio, amp, decay×


def stab_note(notes, vel, macro_v, rng, vo):
    """Stereo stab. saw: detuned saw/pulse, fast filter env (the techno original, −6 dB ≈ 75 ms).
    mallet: struck bar (inharmonic partials, each its own decay). soft: dark saw with a slow swell."""
    decay, kind = vo["decay"], vo["kind"]
    d = int(min(4.0, 0.25 + decay * 5) * SR)
    t = np.arange(d) / SR
    out = np.zeros((d, 2))
    for c, det in enumerate((-1, 1)):
        if kind == "mallet":
            y = np.zeros(d)
            for m in notes:
                f = hz(m) * (1 + det * 0.0015)
                for ratio, amp, dk in MALLET_PARTIALS:
                    if f * ratio < SR * 0.45:
                        y += amp * np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6.28)) * np.exp(-t / (decay * dk))
            y /= max(1, len(notes)) ** 0.6
            cut = np.full(d, 900 * 2 ** (2.5 * macro_v))
            out[:, c] = svf_lp(y, cut, 0.1, SR) * np.minimum(1, t / vo["attack"]) * vel
            continue
        osc = np.zeros(d)
        for m in notes:
            f = np.full(d, hz(m))
            osc += blep_osc(f * (1 + det * 0.004), 0.5, 0.35, SR, rng.uniform())
            osc += blep_osc(f * (1 - det * 0.0015), 0.2, 0.5, SR, rng.uniform())
        osc /= max(1, len(notes)) ** 0.6
        base = vo["cut"] * 2 ** (2.5 * macro_v)
        if kind == "soft":
            cut = np.full(d, base)
            env = np.clip(t / vo["attack"], 0, 1) ** 2 * np.exp(-t / decay)
            out[:, c] = svf_lp(osc, cut, 0.05, SR) * env * vel
        else:
            cut = base * 2 ** (2.0 * vel * np.exp(-t / 0.05))
            env = np.minimum(1, t / vo["attack"]) * np.exp(-t / decay)
            out[:, c] = svf_lp(osc, cut, 0.35, SR) * env * vel
    return out


def high_note(midi, vel, decay):
    d = int(min(3.0, 0.2 + decay * 5) * SR)
    t = np.arange(d) / SR
    ph = 2 * np.pi * hz(midi) * t
    y = np.sin(ph + 0.8 * np.sin(2 * ph) * np.exp(-t / 0.03))          # glassy FM blip / bell
    return y * np.minimum(1, t / 0.001) * np.exp(-t / decay) * vel


# ── layers: whole stems ───────────────────────────────────────────────────────
def render_drums(s, rng):
    """Kick on every beat, hats on 16ths in hatSections, and the rumble (kick → dark reverb → sub).
    Returns kick, hats (n, 2), rumble and the kick positions (samples) for the sidechain."""
    n, piece = s.n, s.piece
    kick, hats, kick_steps = np.zeros(n), np.zeros((n, 2)), []
    kh = kick_hit(rng)
    for bar in range(s.n_bars - 2):
        for b in range(4):
            kick_steps.append(bar * 16 + b * 4)
            put(kick, s.at(bar * 16 + b * 4), kh)
        fade = max((min(1.0, (bar - a0 + 1) / 4, (b0 - bar) / 4) for a0, b0 in piece["hatSections"] if a0 <= bar < b0),
                   default=0.0)                    # hats fade in and out over 4 bars, as in the reference
        if fade <= 0:
            continue
        for st in range(16):
            m = s.macro[min(s.at(bar * 16 + st), n - 1)]
            v = fade * (0.9 if st % 4 == 2 else 0.6 if st % 4 == 0 else (0.05 + 0.15 * m)) * rng.uniform(0.85, 1.0)
            h = hat_hit(rng, v, st % 4 == 2)
            put(hats, s.at(bar * 16 + st), lin_pan(h, 0.45 if st % 4 == 2 else -0.4))
    hats = filt(hats, SR, 1800, 11000, order=1)
    # rumble: kick → long dark reverb → low-pass, mono
    wet = reverb(np.stack([kick, kick], 1), SR, 0.92, 1.0, dry=0.0, damping=0.85, width=0.0)[:, 0]
    rumble = filt(filt(wet, SR, hi=110, order=4), SR, lo=32, order=4)
    rumble = asym_drive(rumble / (np.abs(rumble).max() + 1e-9), 3.5, 0.4)
    rumble = filt(rumble, SR, 32, 300, order=4)
    return kick, hats, rumble, np.array([s.at(k) for k in kick_steps])


def sidechain(n, kick_times, depth, release=0.12):
    """Gain curve that dips by `depth` at each kick and recovers with `release` (s)."""
    g = np.ones(n)
    t = np.arange(int(release * 5 * SR)) / SR
    shape = depth * np.exp(-t / release) * np.minimum(1, 0.3 + t / 0.004)
    for st in kick_times:
        e = min(n, st + len(shape))
        g[st:e] = np.minimum(g[st:e], 1 - shape[: e - st])
    return g


def render_bass(s, events):
    vo = s.piece["voices"]["bass"]
    y = np.zeros(s.n)
    for k, note, v in events:
        put(y, s.at(k), bass_note(note, v, vo["decay"], s.step))
    return filt(y, SR, hi=vo["lp"], order=4)


def render_stabs(s, events, rng):
    y = np.zeros((s.n, 2))
    for k, _kind, notes, v in events:
        put(y, s.at(k), stab_note(notes, v, s.macro[min(s.at(k), s.n - 1)], rng, s.piece["voices"]["stab"]))
    return y


def render_high(s, events):
    y = np.zeros(s.n)
    for k, midi, v in events:
        put(y, s.at(k), high_note(midi, v, s.piece["voices"]["high"]["decay"]))
    return y


def render_pads(s, rng):
    """Soft bed under everything: detuned saws, dark, slow swell, held through."""
    t = np.arange(s.n) / SR
    L, R = np.zeros(s.n), np.zeros(s.n)
    for m in s.piece["pads"]["chord"]:
        for det, gl, gr in ((-0.07, 1, 0), (0.0, 0.7, 0.7), (0.08, 0, 1)):     # left, centre, right
            sig = 2 * ((t * hz(m) * 2 ** (det / 12) + rng.uniform()) % 1) - 1
            if gl:
                L += sig * gl
            if gr:
                R += sig * gr
    cut = 480 + 160 * np.sin(2 * np.pi * t / (s.piece["pads"]["bars"] * 16 * s.step))
    env = np.clip(t / 8.0, 0, 1) * np.clip((t[-1] - t) / 6.0, 0, 1)
    return np.stack([svf_lp(L, cut, 0.05, SR) * env, svf_lp(R, cut, 0.05, SR) * env], 1)


def render_air(s, rng):
    """Soft breathing air: band-passed noise that opens and closes with the macro."""
    x = filt(rng.standard_normal((s.n, 2)), SR, 4500, 13000, order=2)
    return x * (0.25 + 0.75 * s.macro)[:, None]


def render_perc(s, rng):
    """Soft hand percussion: a shaker on the 16-step grid, log drums on the cycle."""
    p, C, out = s.piece["perc"], s.piece["cycle"], np.zeros((s.n, 2))
    tt = np.arange(int(0.09 * SR)) / SR
    tl = np.arange(int(0.6 * SR)) / SR
    for k in s.steps:
        v = p["shaker"][k % 4] * rng.uniform(0.75, 1.0) if p.get("shaker") else 0
        if v > 0:
            y = rng.standard_normal(len(tt)) * np.minimum(1, tt / 0.008) * np.exp(-tt / 0.03) * v
            put(out, s.at(k), lin_pan(y, 0.2))
        for sl, idx, lv in p.get("log", []):
            if k % C == sl:
                f = hz(s.window(k)["root"] + 12 + (7 if idx else 0))          # root or fifth
                ph = 2 * np.pi * np.cumsum(f * (1 + 0.5 * np.exp(-tl / 0.012))) / SR
                y = (np.sin(ph) + 0.3 * np.sin(2.3 * ph) * np.exp(-tl / 0.04)) * np.exp(-tl / 0.12) * lv
                put(out, s.at(k), lin_pan(y, -0.35 if idx else 0.25))
    return filt(out, SR, 3500, 10000) + filt(out, SR, hi=3500)


def _vox_pitches(chord_midis, lo, hi):
    pcs = {m % 12 for m in chord_midis}
    return [m for m in range(lo, hi + 1) if m % 12 in pcs]


def render_vox(s, rng):
    """Voices on the harmony windows: a held choir, a solo phrase, or whispered vowels. Phrases start on
    cycle boundaries and last whole cycles, so even the voice sits on the polymeter."""
    v, C, W = s.piece["vox"], s.piece["cycle"], s.piece["windowSteps"]
    out = np.zeros((s.n, 2))
    style, lo, hi = v["style"], *v["range"]
    total = (s.n_bars - 2) * 16
    prev = None
    for wi, k0 in enumerate(range(0, total, W)):
        if wi % v["every"]:
            continue
        w = s.window(k0)
        cands = _vox_pitches(w["chord"] + [w["root"]], lo, hi)
        vowel = v["vowels"][(wi // v["every"]) % len(v["vowels"])]
        if style == "choir":
            notes = sorted(rng.choice(cands, size=min(3, len(cands)), replace=False))
            dur = W * v["every"] * s.step * 0.85
            put(out, s.at(k0), voices.choir([int(m) for m in notes], dur, SR, rng, vowel, v["voice"], breath=0.3))
            continue
        k = k0 + C * int(rng.integers(0, 2))
        for cyc in v.get("phraseCycles", [3, 2, 4]):
            if k >= total:
                break
            if prev is None:
                m = cands[len(cands) // 2]
            else:
                near = [c for c in cands if 0 < abs(c - prev) <= 5] or cands
                m = near[rng.integers(len(near))]
            dur = cyc * C * s.step
            y = voices.sing(m, dur * 0.9, SR, rng, v["vowels"][rng.integers(len(v["vowels"]))], v["voice"],
                            breath=v.get("breath", 0.3), attack=0.25 if style == "solo" else 0.5,
                            release=1.0, glide_from=prev if style == "solo" else None, whisper=style == "whisper")
            put(out, s.at(k), pan(y, rng.uniform(-0.25, 0.25)))
            prev = m
            k += cyc * C + C * int(rng.integers(0, 2))
    room, wet = v["reverb"]
    return space(s, out, (C, 2 * C), 0.35, wet, room, dry=0.7)


def space(s, x, delays, fb, rev_wet, room, dry=0.85):
    """Source → stereo cross delay (delays in 16ths) + wide room."""
    st = x if x.ndim == 2 else np.stack([x, x], 1)
    L, R = pingpong(st[:, 0] * 0.5, st[:, 1] * 0.5, s.at(delays[0]), s.at(delays[1]), fb, 0.3)
    st = np.stack([st[:, 0] + L, st[:, 1] + R], 1)
    return reverb(st, SR, room, rev_wet, dry=dry, damping=0.55)


# ── render ────────────────────────────────────────────────────────────────────
@dataclass
class Render:
    name: str
    sequence: dict              # the piece as rendered, for sequence.json
    mix: np.ndarray             # (n, 2) float32, limited to the preset's loudness
    stems: dict                 # name → (n, 2), already scaled by gain
    gain: float
    peak_db: float              # pre-limiter peak of the summed stems


def song(name, minutes=None, no_beats=False):
    """The piece for a preset at a length: macro and sections scaled from the 250-bar timeline."""
    piece = presets.build(name, beats=False if no_beats else None)
    step = 15.0 / piece["bpm"]
    n_bars = max(1, int((minutes or piece["minutes"]) * 60 / (16 * step)))
    scale = n_bars / MACRO_BARS
    piece["macro"] = [(b * scale, v) for b, v in piece["macro"]]
    piece["hatSections"] = [(int(x * scale), int(y * scale)) for x, y in piece["hatSections"]]
    piece["highSections"] = [(int(x * scale), int(y * scale)) for x, y in piece["highSections"]]
    s = Song(piece, n_bars, step)
    s.n = s.at(n_bars * 16)
    s.macro = macro_curve(s)
    return s


def render(name, minutes=None, no_beats=False, pads_db=None, pads=True, seed=7):
    s = song(name, minutes, no_beats)
    piece, n = s.piece, s.n
    rng = np.random.default_rng(seed)
    # the rng is shared, so the order of the layers below is part of the sound
    if piece["beats"]:
        kick, hats, rumble, kt = render_drums(s, rng)
    bev, sev, hev = bass_events(s), stab_events(s), high_events(s)
    bass = render_bass(s, bev)
    stabs = render_stabs(s, sev, rng)
    high = render_high(s, hev)
    layers = {"pads": render_pads(s, rng) if pads else np.zeros((n, 2))}
    if piece.get("airDb") is not None:
        layers["air"] = render_air(s, rng)
    if "perc" in piece:
        layers["perc"] = render_perc(s, rng)
    if "texture" in piece:
        layers["tex"] = textures.render(piece["texture"]["kind"], n, SR, rng)
    if "vox" in piece:
        layers["vox"] = render_vox(s, rng)

    sp = piece["voices"]["space"]
    stabs = space(s, stabs, sp["stabDelay"], sp["stabFb"], sp["stabWet"], sp["room"])
    high = space(s, high, sp["highDelay"], sp["highFb"], sp["highWet"], sp["room"])
    pad = layers["pads"]
    if piece["beats"]:
        duck = {k: sidechain(n, kt, d, release=r) for k, (d, r) in SIDECHAIN.items()}
        bass *= duck["bass"]
        rumble *= duck["rumble"]
        stabs *= duck["stabs"][:, None]
        high *= duck["high"][:, None]
        pad *= duck["pads"][:, None]

    bus_cut = BUS_CUT[0] * 2 ** (BUS_CUT[1] * s.macro)      # the arrangement: music bus low-pass
    for arr in (stabs, high, pad):
        for c in range(2):
            arr[:, c] = svf_lp(np.ascontiguousarray(arr[:, c]), bus_cut, 0.12, SR)

    busy = int(BUSY * n)
    level = lambda x, k: set_level(x, STEM_DB[k][0], SR, busy, *STEM_DB[k][1:])
    stems = {}                  # the order is the summing order of the mix
    if piece["beats"]:
        kick, rumble, hats = level(kick, "kick"), level(rumble, "rumble"), level(hats, "hats")
        c = HAT_CLIP * np.percentile(np.abs(hats), 99.99)
        if c > 0:               # (no hats at all in very short renders)
            hats = c * np.tanh(hats / c)
        stems.update(kick=np.stack([kick, kick], 1), rumble=np.stack([rumble, rumble], 1), hats=hats)
    if bev:
        stems["bass"] = np.stack([level(bass, "bass")] * 2, 1)
    stems["stabs"] = level(stabs, "stabs")
    if np.any(high):
        stems["high"] = level(high, "high")
    if pads:
        stems["pads"] = set_level(pad, piece["padsDb"] if pads_db is None else pads_db, SR, busy)
    if "air" in layers:
        stems["air"] = set_level(layers["air"], piece["airDb"], SR, busy)
    if "perc" in layers:
        stems["perc"] = set_level(layers["perc"], piece["perc"]["db"], SR, busy)
    if "tex" in layers:         # the environment is there from start to end: level over all of it
        stems["tex"] = set_level(layers["tex"], piece["texture"]["db"], SR, n)
    if "vox" in layers:
        stems["vox"] = set_level(layers["vox"], piece["vox"]["db"], SR, busy)
    if piece.get("form"):
        for k, g in form_gains(s).items():
            if k in stems:
                stems[k] = stems[k] * g[:, None]

    raw = sum(stems.values())
    mix, gain = master(raw, SR, piece["lufs"])
    seq = {**piece, "variation": name, "bars": s.n_bars, "bassNotes": len(bev), "stabs": len(sev)}
    return Render(name, seq, mix, {k: v * gain for k, v in stems.items()}, gain,
                  20 * np.log10(np.abs(raw * gain).max()))


def write(r, out):
    """<out>/mix.wav, <out>/stems/*.wav (old stems removed), <out>/sequence.json."""
    (out / "stems").mkdir(parents=True, exist_ok=True)
    for old in (out / "stems").glob("*.wav"):
        old.unlink()
    sf.write(out / "mix.wav", r.mix, SR, subtype="PCM_24")
    for k, v in r.stems.items():
        sf.write(out / "stems" / f"{k}.wav", v.astype(np.float32), SR, subtype="PCM_24")
    (out / "sequence.json").write_text(json.dumps(r.sequence, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("variation", nargs="?", default="dream_cycle", choices=sorted(VARIATIONS))
    ap.add_argument("--all", action="store_true", help="render every variation")
    ap.add_argument("--minutes", type=float, help="length (default: the variation's)")
    ap.add_argument("--out", help="output dir (default: tracks/<variation>; with --all: <out>/<variation>)")
    ap.add_argument("--no-beats", action="store_true", help="drop kick, hats and rumble")
    ap.add_argument("--pads-db", type=float, help="pad bed rms dB (default: the variation's)")
    ap.add_argument("--no-pads", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    for name in (sorted(VARIATIONS) if a.all else [a.variation]):
        r = render(name, a.minutes, a.no_beats, a.pads_db, not a.no_pads, a.seed)
        out = ROOT / (Path(a.out) / name if a.out and a.all else a.out or f"tracks/{name}")
        write(r, out)
        n, bpm = len(r.mix), r.sequence["bpm"]
        print(f"{name:20s} {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}  {bpm:.0f} BPM  "
              f"{r.sequence['bars']} bars  {n / SR / 60:.2f} min  "
              f"{pyln.Meter(SR).integrated_loudness(r.mix):.1f} LUFS  pre-limiter peak {r.peak_db:+.1f} dBFS")


if __name__ == "__main__":
    main()
