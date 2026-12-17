"""Polymeter soundscape renderer: odd melodic cycles (5, 7) against a 16-step grid, voices that
interlock, a filter as the arrangement. The techno original matches the reference analysis
(docs/references/aprs-it-was-just-a-dream.md); the meditative variations keep the idea without beats.
Each soundscape is described in docs/soundscapes/.

    .venv/bin/python scripts/hypno.py                          # dream_cycle → tracks/dream_cycle/
    .venv/bin/python scripts/hypno.py still_water              # one variation
    .venv/bin/python scripts/hypno.py --all                    # every variation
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

Stems → <out>/stems/{kick,rumble,hats,bass,stabs,high,pads}.wav, <out>/mix.wav, <out>/sequence.json.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from numba import njit
from pedalboard import HighpassFilter, Limiter, Pedalboard, Reverb
from scipy.signal import butter, sosfilt

SR = 48000
BPM = 136.0
STEP = 15.0 / BPM
ROOT = Path(__file__).resolve().parent.parent


# ── DSP ────────────────────────────────────────────────────────────────────────
@njit(cache=True)
def svf_lp(x, cutoff, res, sr):
    """TPT state-variable low-pass, per-sample cutoff (Hz), resonance 0–1."""
    y = np.empty_like(x)
    ic1 = 0.0
    ic2 = 0.0
    k = 2.0 - 1.9 * res
    for n in range(x.shape[0]):
        g = np.tan(np.pi * min(cutoff[n], sr * 0.45) / sr)
        a1 = 1.0 / (1.0 + g * (g + k))
        v3 = x[n] - ic2
        v1 = a1 * ic1 + g * a1 * v3
        v2 = ic2 + g * v1
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        y[n] = v2
    return y


@njit(cache=True)
def blep_osc(freq, mix, pw, sr, ph0):
    """Band-limited saw/pulse blend."""
    out = np.empty_like(freq)
    ph = ph0
    for n in range(freq.shape[0]):
        dt = freq[n] / sr
        saw = 2.0 * ph - 1.0
        if ph < dt:
            t = ph / dt
            saw -= t + t - t * t - 1.0
        elif ph > 1.0 - dt:
            t = (ph - 1.0) / dt
            saw -= t * t + t + t + 1.0
        p2 = ph + (1.0 - pw)
        if p2 >= 1.0:
            p2 -= 1.0
        s2 = 2.0 * p2 - 1.0
        if p2 < dt:
            t = p2 / dt
            s2 -= t + t - t * t - 1.0
        elif p2 > 1.0 - dt:
            t = (p2 - 1.0) / dt
            s2 -= t * t + t + t + 1.0
        out[n] = (1.0 - mix) * saw + mix * (saw - s2) * 0.5
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return out


@njit(cache=True)
def pingpong(xl, xr, d_l, d_r, fb, damp):
    """Stereo cross-feedback delay with different L/R times, one-pole damping in the loop."""
    n = xl.shape[0]
    L = np.zeros(n)
    R = np.zeros(n)
    lpL = 0.0
    lpR = 0.0
    for i in range(n):
        inL = xl[i] + (R[i - d_r] * fb if i >= d_r else 0.0)
        inR = xr[i] + (L[i - d_l] * fb if i >= d_l else 0.0)
        lpL += damp * (inL - lpL)
        lpR += damp * (inR - lpR)
        L[i] = lpL
        R[i] = lpR
    return L, R


def asym_drive(x, drive, bias):
    """Asymmetric saturation: even + odd harmonics (the reference kick/rumble at 47 Hz carries
    strong 3rd, 4th and 5th harmonics: 141, 199, 252 Hz)."""
    y = np.tanh(drive * (x + bias)) - np.tanh(drive * bias)
    y = y - np.mean(y)
    return y / (np.abs(y).max() + 1e-9)


def at(step):
    return int(round(step * STEP * SR))


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def band(x, lo=None, hi=None):
    kind, wn = ("bandpass", [lo, hi]) if lo and hi else ("highpass", lo) if lo else ("lowpass", hi)
    return sosfilt(butter(4, wn, kind, fs=SR, output="sos"), x, axis=0)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def set_level(x, target_db, n, lo=None, hi=None):
    m = x[:n].mean(axis=1) if x.ndim == 2 else x[:n]
    if lo or hi:
        m = band(m, lo, hi)
    return x * 10 ** ((target_db - rms_db(m)) / 20)


def add(buf, s, y):
    e = min(len(buf), s + len(y))
    if e > s:
        buf[s:e] += y[: e - s]


# ── the pieces: our notes on the reference's structure ─────────────────────────
_ = None
F2, C3, AB2, C4, EB4, F4, AB4, C5, EB5, F5 = 41, 48, 44, 60, 63, 65, 68, 72, 75, 77
VOICES = {                      # defaults = the techno original, as matched to the reference
    "bass": {"decay": 0.2, "lp": 300},
    "stab": {"kind": "saw", "decay": 0.06, "cut": 420, "attack": 0.0015},
    "high": {"decay": 0.045},
    "space": {"stabDelay": (3, 5), "stabFb": 0.3, "stabWet": 0.3, "highDelay": (5, 10), "highFb": 0.5,
              "highWet": 0.35, "room": 0.7},
}
BASE = {
    "title": "Dream Cycle", "bpm": 136.0, "minutes": 7.3, "beats": True, "lufs": -11.4, "padsDb": -36.0,
    "key": "F minor", "cycle": 5,
    # 5-step bass: root root · up up(soft). Every 20 steps slot 1 becomes a low ghost (the 5-cycle's variation).
    "bass": {"slots": [(0, 0, 1.0), (1, 0, 0.8), (2, 1, 0.35), (3, 1, 1.0), (4, 1, 0.4)], "every": {"2": 4, "4": 2},
             "ghostEvery": 20},
    # harmony windows of 40 steps (2.5 bars), cycling i → ♭VI → i → ♭VII
    "harmony": [
        {"name": "Fm",     "root": F4 - 12, "bass": [F2, C3], "chord": [F4, AB4, F5], "fifth": [C5, C4], "high": [EB5 + 12, 79]},
        {"name": "Dbmaj7", "root": F4 - 12, "bass": [41 - 4, AB2 + 12], "chord": [61, 65, 72], "fifth": [AB4, 56], "high": [EB5 + 12, 77]},
        {"name": "Fm",     "root": F4 - 12, "bass": [F2, C3], "chord": [F4, C5, EB5], "fifth": [C5, C4], "high": [EB5 + 12, 79]},
        {"name": "Eb6",    "root": EB4 - 12, "bass": [39, 46 + 12], "chord": [63, 70, 72], "fifth": [70, 58], "high": [74 + 12, 79]},
    ],
    "windowSteps": 40,
    # stab slots: 1 = chord, 2/3 = root, 4 = fifth (upper + lower); slot 0 rests under the bass
    "stab": {"slots": [(1, "chord", 1.0), (2, "root", 0.4), (3, "root", 0.75), (4, "fifth", 0.7)], "every": {"2": 2}},
    # high echo line on 10 steps: slot 3 = upper colour, slots 4 and 9 = top note
    "high": {"cycle": 10, "slots": [(3, 0, 0.8), (4, 1, 1.0), (9, 1, 0.85)]},
    "pads": {"chord": [53, 60, 63, 67], "bars": 10},
    # the arrangement is the filter (bar of 250, 0–1), and which sections have hats / the high line
    "macro": [(0, 0.03), (16, 0.15), (100, 0.92), (101, 0.1), (128, 0.62), (140, 0.48), (172, 0.95),
              (176, 0.32), (210, 0.6), (236, 0.12), (250, 0.0)],
    "hatSections": [(40, 103), (124, 146), (160, 184)],
    "highSections": [(24, 100), (110, 240)],
    "voices": VOICES,
}


def merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) and k not in ("every",) else v
    return out


# Meditative variations: the same idea (odd cycles, interlock, filter as arrangement) with no beats,
# slower, softer voices, longer tails. Each overrides BASE.
VARIATIONS = {
    "dream_cycle": {},
    "dream_cycle_nobeats": {
        "title": "Dream Cycle (no beats)", "beats": False, "lufs": -14.0, "padsDb": -30.0,
        "highSections": [(16, 244)],
        "voices": {"stab": {"decay": 0.09}, "space": {"stabWet": 0.38, "stabFb": 0.36}},
    },
    "still_water": {   # 84 BPM, D minor, mallets on the 5-cycle, sub pulses, a big room
        "title": "Still Water", "bpm": 84.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -26.0,
        "key": "D minor",
        "bass": {"slots": [(0, 0, 0.9), (3, 1, 0.55)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Dm9",    "root": 50, "bass": [38, 45], "chord": [62, 65, 69, 76], "fifth": [69, 57], "high": [84, 88]},
            {"name": "Bbmaj7", "root": 46, "bass": [34, 41], "chord": [58, 62, 65, 69], "fifth": [65, 53], "high": [81, 86]},
            {"name": "Gm9",    "root": 43, "bass": [31, 38], "chord": [55, 58, 62, 69], "fifth": [62, 50], "high": [81, 84]},
            {"name": "Asus4",  "root": 45, "bass": [33, 40], "chord": [57, 62, 64, 69], "fifth": [64, 52], "high": [83, 88]},
        ],
        "stab": {"slots": [(1, "chord", 0.75), (3, "root", 0.45), (4, "fifth", 0.5)], "every": {}},
        "high": {"cycle": 10, "slots": [(4, 1, 0.6), (9, 0, 0.35)]},
        "pads": {"chord": [50, 57, 62, 64], "bars": 20},
        "macroBreath": (0.3, 0.65, 20), "highSections": [(8, 250)],
        "voices": {"bass": {"decay": 0.6, "lp": 220}, "stab": {"kind": "mallet", "decay": 0.5},
                   "high": {"decay": 0.3},
                   "space": {"stabFb": 0.42, "stabWet": 0.45, "highFb": 0.55, "highWet": 0.5, "room": 0.92}},
    },
    "slow_orbit": {    # 72 BPM, A minor, a 7-step cycle against the 16-step bar, glassy
        "title": "Slow Orbit", "bpm": 72.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -27.0,
        "key": "A minor", "cycle": 7, "windowSteps": 56,
        "bass": {"slots": [(0, 0, 0.85), (4, 1, 0.5)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Am(add9)", "root": 57, "bass": [33, 40], "chord": [57, 60, 64, 71], "fifth": [64, 52], "high": [83, 88]},
            {"name": "Fmaj9",    "root": 53, "bass": [29, 36], "chord": [57, 60, 64, 67], "fifth": [60, 48], "high": [79, 84]},
            {"name": "Cmaj7",    "root": 60, "bass": [36, 43], "chord": [60, 64, 67, 71], "fifth": [67, 55], "high": [83, 86]},
            {"name": "G6",       "root": 55, "bass": [31, 38], "chord": [59, 62, 64, 67], "fifth": [62, 50], "high": [79, 83]},
        ],
        "stab": {"slots": [(2, "chord", 0.7), (5, "root", 0.45), (6, "fifth", 0.4)], "every": {}},
        "high": {"cycle": 14, "slots": [(3, 0, 0.5), (10, 1, 0.65)]},
        "pads": {"chord": [45, 52, 59, 64], "bars": 16},
        "macroBreath": (0.25, 0.6, 16), "highSections": [(12, 250)],
        "voices": {"bass": {"decay": 0.7, "lp": 200}, "stab": {"kind": "mallet", "decay": 0.7},
                   "high": {"decay": 0.4},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.45, "stabWet": 0.5, "highDelay": (7, 14),
                             "highFb": 0.5, "highWet": 0.55, "room": 0.94}},
    },
    "breathing_fifths": {   # 60 BPM, open fifths, no bass, a soft pad-voice stab that swells
        "title": "Breathing Fifths", "bpm": 60.0, "minutes": 12.0, "beats": False, "lufs": -17.0, "padsDb": -24.0,
        "key": "C (open fifths)",
        "bass": {"slots": [], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "C5",  "root": 48, "bass": [36, 43], "chord": [55, 62, 67], "fifth": [67, 60], "high": [86, 91]},
            {"name": "Ab5", "root": 44, "bass": [32, 39], "chord": [51, 58, 63], "fifth": [63, 56], "high": [82, 87]},
            {"name": "Eb5", "root": 51, "bass": [39, 46], "chord": [58, 65, 70], "fifth": [70, 63], "high": [82, 89]},
            {"name": "Bb5", "root": 46, "bass": [34, 41], "chord": [53, 60, 65], "fifth": [65, 58], "high": [84, 89]},
        ],
        "stab": {"slots": [(1, "chord", 0.7), (4, "fifth", 0.45)], "every": {}},
        "high": {"cycle": 20, "slots": [(9, 1, 0.5)]},
        "pads": {"chord": [36, 43, 50, 55], "bars": 10},
        "macroBreath": (0.2, 0.5, 10), "highSections": [(10, 250)],
        "voices": {"stab": {"kind": "soft", "decay": 1.1, "attack": 0.025, "cut": 800},
                   "high": {"decay": 0.6},
                   "space": {"stabFb": 0.35, "stabWet": 0.5, "highFb": 0.55, "highWet": 0.6, "room": 0.95}},
    },
    "tide_pool": {     # 96 BPM, bright major-7 colours, quick mallets: sunlight on shallow water
        "title": "Tide Pool", "bpm": 96.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -27.0,
        "key": "F major (lydian colour)",
        "bass": {"slots": [(0, 0, 0.8), (3, 1, 0.5)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Fmaj9",  "root": 53, "bass": [41, 48], "chord": [65, 69, 72, 76], "fifth": [72, 60], "high": [84, 88]},
            {"name": "Am7",    "root": 57, "bass": [45, 52], "chord": [64, 67, 69, 72], "fifth": [64, 52], "high": [84, 88]},
            {"name": "Cmaj9",  "root": 48, "bass": [36, 43], "chord": [64, 67, 71, 74], "fifth": [67, 55], "high": [86, 88]},
            {"name": "G6sus",  "root": 55, "bass": [43, 50], "chord": [62, 67, 69, 72], "fifth": [62, 50], "high": [86, 91]},
        ],
        "stab": {"slots": [(1, "chord", 0.7), (2, "root", 0.35), (3, "root", 0.5), (4, "fifth", 0.45)], "every": {"2": 2}},
        "high": {"cycle": 10, "slots": [(3, 0, 0.5), (4, 1, 0.7), (9, 1, 0.5)]},
        "pads": {"chord": [41, 48, 57, 64], "bars": 16},
        "macroBreath": (0.35, 0.7, 16), "highSections": [(8, 250)],
        "voices": {"bass": {"decay": 0.45, "lp": 240}, "stab": {"kind": "mallet", "decay": 0.35},
                   "high": {"decay": 0.25},
                   "space": {"stabFb": 0.4, "stabWet": 0.45, "highFb": 0.5, "highWet": 0.5, "room": 0.9}},
    },
    "night_loom": {    # 90 BPM, 7-cycle, dark muted plucks with a phrygian shadow: weaving in the dark
        "title": "Night Loom", "bpm": 90.0, "minutes": 10.0, "beats": False, "lufs": -15.0, "padsDb": -30.0,
        "key": "E minor (phrygian colour)", "cycle": 7, "windowSteps": 56,
        "bass": {"slots": [(0, 0, 0.9), (1, 0, 0.6), (4, 1, 0.7)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Em(add9)",  "root": 52, "bass": [40, 47], "chord": [64, 66, 67, 71], "fifth": [71, 59], "high": [83, 86]},
            {"name": "Cmaj7",     "root": 48, "bass": [36, 43], "chord": [60, 64, 67, 71], "fifth": [67, 55], "high": [83, 88]},
            {"name": "Fmaj7/E",   "root": 53, "bass": [40, 48], "chord": [64, 65, 69, 72], "fifth": [72, 60], "high": [84, 88]},
            {"name": "Dsus2",     "root": 50, "bass": [38, 45], "chord": [62, 64, 69, 74], "fifth": [69, 57], "high": [81, 86]},
        ],
        "stab": {"slots": [(2, "chord", 0.8), (3, "root", 0.4), (5, "root", 0.6), (6, "fifth", 0.5)], "every": {"3": 2}},
        "high": {"cycle": 14, "slots": [(5, 0, 0.4), (12, 1, 0.55)]},
        "pads": {"chord": [40, 47, 52, 55], "bars": 14},
        "macroBreath": (0.15, 0.5, 14), "highSections": [(14, 250)],
        "voices": {"bass": {"decay": 0.35, "lp": 260}, "stab": {"kind": "saw", "decay": 0.14, "cut": 300, "attack": 0.003},
                   "high": {"decay": 0.2},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.42, "stabWet": 0.4, "highDelay": (7, 14),
                             "highFb": 0.45, "highWet": 0.45, "room": 0.85}},
    },
    "glass_rain": {    # 108 BPM, 7-cycle, high mallets only, no bass: light, quick, airy
        "title": "Glass Rain", "bpm": 108.0, "minutes": 10.0, "beats": False, "lufs": -17.0, "padsDb": -28.0,
        "key": "D major (pentatonic colour)", "cycle": 7, "windowSteps": 56,
        "bass": {"slots": [], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Dmaj9",  "root": 62, "bass": [38, 45], "chord": [74, 76, 78, 81], "fifth": [81, 69], "high": [88, 93]},
            {"name": "Bm7",    "root": 59, "bass": [35, 42], "chord": [71, 74, 78, 81], "fifth": [78, 66], "high": [86, 90]},
            {"name": "Gmaj7",  "root": 55, "bass": [31, 38], "chord": [67, 71, 74, 78], "fifth": [74, 62], "high": [86, 91]},
            {"name": "A6sus",  "root": 57, "bass": [33, 40], "chord": [69, 74, 76, 78], "fifth": [76, 64], "high": [88, 93]},
        ],
        "stab": {"slots": [(1, "chord", 0.55), (3, "root", 0.4), (4, "fifth", 0.35), (6, "root", 0.45)], "every": {}},
        "high": {"cycle": 14, "slots": [(2, 0, 0.35), (9, 1, 0.45), (12, 0, 0.3)]},
        "pads": {"chord": [50, 57, 62, 66], "bars": 12},
        "macroBreath": (0.4, 0.8, 12), "highSections": [(6, 250)],
        "voices": {"stab": {"kind": "mallet", "decay": 0.25}, "high": {"decay": 0.18},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.5, "stabWet": 0.5, "highDelay": (7, 14),
                             "highFb": 0.5, "highWet": 0.5, "room": 0.9}},
    },
    "deep_current": {  # 70 BPM, low dorian swells interlocking with a sub, for sleep
        "title": "Deep Current", "bpm": 70.0, "minutes": 15.0, "beats": False, "lufs": -18.0, "padsDb": -25.0,
        "key": "D dorian (low register)",
        "bass": {"slots": [(0, 0, 0.8), (3, 1, 0.4)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Dm(add9)", "root": 50, "bass": [38, 45], "chord": [53, 57, 62, 64], "fifth": [57, 45], "high": [76, 81]},
            {"name": "G6",       "root": 43, "bass": [31, 38], "chord": [52, 55, 59, 62], "fifth": [55, 43], "high": [74, 79]},
            {"name": "Fmaj7",    "root": 41, "bass": [29, 36], "chord": [53, 57, 60, 64], "fifth": [60, 48], "high": [76, 79]},
            {"name": "Cadd9",    "root": 48, "bass": [36, 43], "chord": [52, 55, 60, 62], "fifth": [55, 43], "high": [74, 79]},
        ],
        "stab": {"slots": [(1, "chord", 0.6), (3, "root", 0.35), (4, "fifth", 0.4)], "every": {}},
        "high": {"cycle": 20, "slots": [(9, 1, 0.4), (19, 0, 0.3)]},
        "pads": {"chord": [38, 45, 50, 57], "bars": 12},
        "macroBreath": (0.15, 0.45, 12), "highSections": [(16, 250)],
        "voices": {"bass": {"decay": 0.9, "lp": 180}, "stab": {"kind": "soft", "decay": 0.9, "attack": 0.08, "cut": 500},
                   "high": {"decay": 0.5},
                   "space": {"stabFb": 0.35, "stabWet": 0.55, "highFb": 0.55, "highWet": 0.6, "room": 0.95}},
    },
}


def macro_curve(piece, n_bars, n):
    t = np.arange(n) / SR / (16 * STEP)
    if "macroBreath" in piece:              # a slow breath instead of builds: lo…hi over `period` bars
        lo, hi, period = piece["macroBreath"]
        m = lo + (hi - lo) * (0.5 - 0.5 * np.cos(2 * np.pi * t / period))
        return m * np.clip(t / 8, 0, 1) * np.clip((n_bars - t) / 8, 0, 1)
    pts = piece["macro"]
    return np.interp(t, [p[0] for p in pts], [p[1] for p in pts])


def in_sections(bar, secs):
    return any(a <= bar < b for a, b in secs)


def window(k, piece):
    return piece["harmony"][(k // piece["windowSteps"]) % len(piece["harmony"])]


def gated(k, slot, rules, cycle):
    ev = rules.get(str(slot))
    return bool(ev) and (k // cycle) % ev != ev - 1


# Form for pieces without beats: which layers play when (fractions of the length). Every boundary is
# snapped to a realignment of the cycle with the bar (lcm(C, 16) steps) and crossfaded over one
# realignment, so changes land where the ear gets a downbeat, and one thing changes at a time.
AUTO_FORM = [
    (0.00, {"bass": 1, "stabs": 0, "high": 0, "pads": 1, "air": 0.6}),     # bed and anchor
    (0.07, {"stabs": 1}),                                                   # the interlock arrives
    (0.18, {"high": 1, "air": 1}),                                          # sparkle and air
    (0.50, {"stabs": 0.55, "high": 0}),                                     # thinning: the pattern recedes
    (0.64, {"stabs": 1, "high": 1}),                                        # back in full
    (0.86, {"high": 0}),                                                    # winding down
    (0.93, {"bass": 0, "air": 0.5}),                                        # only interlock and bed remain
]
ACCENTS = [1.0, 0.6, 0.8]          # a 3-step accent cycle on the interlock: 3 against C against 16


def form_gains(piece, n, n_bars):
    """Per-layer gain curves (per sample) from the form, snapped to realignments, crossfaded."""
    import math
    C = piece["cycle"]
    R = C * 16 // math.gcd(C, 16)                    # realignment, in steps
    total = n_bars * 16
    state = {}
    points = {}                                      # layer → [(step, gain)]
    for frac, changes in piece["form"]:
        st = int(round(frac * total / R)) * R
        for layer, g in changes.items():
            prev = state.get(layer, 0.0)
            pts = points.setdefault(layer, [(0, prev)] if st > 0 else [])
            pts += [(st, prev), (st + R, g)] if st > 0 else [(0, g)]
            state[layer] = g
    t = np.arange(n) / SR / STEP
    return {k: np.interp(t, [p[0] for p in v], [p[1] for p in v]) for k, v in points.items()}, R


def render_air(n, macro, rng):
    """Soft breathing air: band-passed noise that opens and closes with the macro."""
    x = rng.standard_normal((n, 2))
    x = sosfilt(butter(2, [4500, 13000], "bandpass", fs=SR, output="sos"), x, axis=0)
    return x * (0.25 + 0.75 * macro)[:, None]


# ── voices ─────────────────────────────────────────────────────────────────────
def kick_hit(rng):
    t = np.arange(int(0.6 * SR)) / SR
    f = 45.0 + (240.0 - 45.0) * np.exp(-t / 0.04)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.11)
    click = band(rng.standard_normal(len(t)), 600, 3000) * np.exp(-t / 0.004) * 0.35
    # saturated, full-bodied: the reference's 150–600 Hz is only ~3.5 dB under its sub
    return asym_drive(body + click, 2.0, 0.3) * np.exp(-t / 0.35)


def hat_hit(rng, vel, open_):
    n = int(0.15 * SR)
    t = np.arange(n) / SR
    hi = rng.standard_normal(n) / 3.0                       # flat noise: as much 2.5–6 kHz as above 6
    return hi * np.exp(-t / (0.03 if open_ else 0.0165)) * vel


def render_drums(n, n_bars, macro, piece, rng):
    kick, hats, kick_steps = np.zeros(n), np.zeros((n, 2)), []
    kh = kick_hit(rng)
    for bar in range(n_bars - 2):
        for b in range(4):
            kick_steps.append(bar * 16 + b * 4)
            add(kick, at(bar * 16 + b * 4), kh)
        fade = max((min(1.0, (bar - a0 + 1) / 4, (b0 - bar) / 4) for a0, b0 in piece["hatSections"] if a0 <= bar < b0),
                   default=0.0)                    # hats fade in and out over 4 bars, as in the reference
        if fade <= 0:
            continue
        for st in range(16):
            m = macro[min(at(bar * 16 + st), n - 1)]
            v = fade * (0.9 if st % 4 == 2 else 0.6 if st % 4 == 0 else (0.05 + 0.15 * m)) * rng.uniform(0.85, 1.0)
            h = hat_hit(rng, v, st % 4 == 2)
            pan = 0.45 if st % 4 == 2 else -0.4
            add(hats[:, 0], at(bar * 16 + st), h * (1 - pan))
            add(hats[:, 1], at(bar * 16 + st), h * (1 + pan))
    hats = sosfilt(butter(1, [1800, 11000], 'bandpass', fs=SR, output='sos'), hats, axis=0)
    # rumble: kick → long dark reverb → low-pass, mono
    wet = Pedalboard([Reverb(room_size=0.92, damping=0.85, wet_level=1.0, dry_level=0.0, width=0.0)])(
        np.stack([kick, kick]).astype(np.float32), SR)[0].astype(np.float64)
    rumble = band(band(wet, hi=110), lo=32)
    rumble = asym_drive(rumble / (np.abs(rumble).max() + 1e-9), 3.5, 0.4)
    rumble = band(rumble, lo=32, hi=300)
    return kick, hats, rumble, np.array([at(k) for k in kick_steps])


def sidechain(n, kick_times, depth, release=0.12):
    g = np.ones(n)
    t = np.arange(int(release * 5 * SR)) / SR
    shape = depth * np.exp(-t / release) * np.minimum(1, 0.3 + t / 0.004)
    for s in kick_times:
        e = min(n, s + len(shape))
        g[s:e] = np.minimum(g[s:e], 1 - shape[: e - s])
    return g


def bass_note(midi, vel, decay):
    """Round bass: sine + a touch of 2nd, soft-clipped."""
    d = int(max(STEP * 2.6, decay * 5) * SR)
    t = np.arange(d) / SR
    ph = 2 * np.pi * hz(midi) * t
    y = np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.04 * np.sin(3 * ph)
    env = np.minimum(1, t / 0.004) * np.exp(-t / decay)
    return np.tanh(1.5 * y * env) / np.tanh(1.5) * vel


def render_bass(n, n_bars, piece, rng):
    y, events, C, b = np.zeros(n), [], piece["cycle"], piece["bass"]
    for k in range(0, (n_bars - 1) * 16):
        slot = k % C
        for s, idx, v in b["slots"]:
            if s != slot or gated(k, slot, b.get("every", {}), C):
                continue
            note = window(k, piece)["bass"][idx]
            ge = b.get("ghostEvery", 0)
            if ge and slot == 1 and (k // C) % (ge // C) == (ge // C) - 1:
                note, v = window(k, piece)["bass"][0] - 12, 0.7       # the low ghost every 20 steps
            add(y, at(k), bass_note(note, v, piece["voices"]["bass"]["decay"]))
            events.append((k, note))
    return band(y, hi=piece["voices"]["bass"]["lp"]), events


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
                for ratio, amp, dk in ((1.0, 1.0, 1.0), (2.76, 0.35, 0.35), (5.4, 0.12, 0.15), (8.93, 0.05, 0.08)):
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


def render_stabs(n, n_bars, macro, piece, rng):
    y, events, C, st = np.zeros((n, 2)), [], piece["cycle"], piece["stab"]
    acc = piece.get("accents")
    for k in range(0, (n_bars - 1) * 16):
        slot = k % C
        for s, kind, v in st["slots"]:
            if s != slot or gated(k, slot, st.get("every", {}), C):
                continue
            w = window(k, piece)
            notes = w["chord"] if kind == "chord" else [w["root"] + 12] if kind == "root" else w["fifth"]
            if acc:
                v *= acc[len(events) % len(acc)]
            add(y, at(k), stab_note(notes, v, macro[min(at(k), n - 1)], rng, piece["voices"]["stab"]))
            events.append((k, kind))
    return y, events


def high_note(midi, vel, decay):
    d = int(min(3.0, 0.2 + decay * 5) * SR)
    t = np.arange(d) / SR
    ph = 2 * np.pi * hz(midi) * t
    y = np.sin(ph + 0.8 * np.sin(2 * ph) * np.exp(-t / 0.03))          # glassy FM blip / bell
    return y * np.minimum(1, t / 0.001) * np.exp(-t / decay) * vel


def render_high(n, n_bars, piece):
    y = np.zeros(n)
    c = piece["high"]["cycle"]
    for k in range(0, (n_bars - 1) * 16):
        if not in_sections(k // 16, piece["highSections"]):
            continue
        for s, idx, v in piece["high"]["slots"]:
            if k % c == s:
                add(y, at(k), high_note(window(k, piece)["high"][idx], v, piece["voices"]["high"]["decay"]))
    return y


def render_pads(n, piece, rng):
    """Soft bed under everything: detuned saws, dark, slow swell, held through."""
    t = np.arange(n) / SR
    L, R = np.zeros(n), np.zeros(n)
    for m in piece["pads"]["chord"]:
        for det, side in ((-0.07, 0), (0.0, 2), (0.08, 1)):
            sig = 2 * ((t * hz(m) * 2 ** (det / 12) + rng.uniform()) % 1) - 1
            if side in (0, 2):
                L += sig * (0.7 if side == 2 else 1)
            if side in (1, 2):
                R += sig * (0.7 if side == 2 else 1)
    cut = 480 + 160 * np.sin(2 * np.pi * t / (piece["pads"]["bars"] * 16 * STEP))
    env = np.clip(t / 8.0, 0, 1) * np.clip((t[-1] - t) / 6.0, 0, 1)
    return np.stack([svf_lp(L, cut, 0.05, SR) * env, svf_lp(R, cut, 0.05, SR) * env], 1)


def space(x, delays, fb, rev_wet, room, dry=0.85):
    """Source → stereo cross delay (delays in 16ths) + wide room."""
    st = x if x.ndim == 2 else np.stack([x, x], 1)
    L, R = pingpong(st[:, 0] * 0.5, st[:, 1] * 0.5, at(delays[0]), at(delays[1]), fb, 0.3)
    st = np.stack([st[:, 0] + L, st[:, 1] + R], 1)
    return Pedalboard([Reverb(room_size=room, damping=0.55, wet_level=rev_wet, dry_level=dry, width=1.0)])(
        st.T.astype(np.float32), SR).T.astype(np.float64)


# ── main ───────────────────────────────────────────────────────────────────────
def main():
    global STEP
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("variation", nargs="?", default="dream_cycle", choices=sorted(VARIATIONS))
    ap.add_argument("--all", action="store_true", help="render every variation")
    ap.add_argument("--minutes", type=float, help="length (default: the variation's)")
    ap.add_argument("--out", help="output dir (default: tracks/<variation>)")
    ap.add_argument("--no-beats", action="store_true", help="drop kick, hats and rumble")
    ap.add_argument("--pads-db", type=float, help="pad bed rms dB (default: the variation's)")
    ap.add_argument("--no-pads", action="store_true")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    for name in (sorted(VARIATIONS) if a.all else [a.variation]):
        render(name, a)


def render(name, a):
    global STEP
    piece = merge(BASE, VARIATIONS[name])
    piece = json.loads(json.dumps(piece))
    if a.no_beats:
        piece["beats"] = False
    if not piece["beats"]:                            # the meditative defaults
        piece.setdefault("form", AUTO_FORM)
        piece.setdefault("accents", ACCENTS)
        piece.setdefault("airDb", -50.0)
    STEP = 15.0 / piece["bpm"]
    rng = np.random.default_rng(a.seed)
    minutes = a.minutes or piece["minutes"]
    n_bars = int(minutes * 60 / (16 * STEP))
    scale = n_bars / 250.0
    piece["macro"] = [(b * scale, v) for b, v in piece["macro"]]
    piece["hatSections"] = [(int(x * scale), int(y * scale)) for x, y in piece["hatSections"]]
    piece["highSections"] = [(int(x * scale), int(y * scale)) for x, y in piece["highSections"]]
    n = at(n_bars * 16)
    macro = macro_curve(piece, n_bars, n)
    vo = piece["voices"]
    pads_db = a.pads_db if a.pads_db is not None else piece["padsDb"]
    use_pads = not a.no_pads

    if piece["beats"]:
        kick, hats, rumble, kt = render_drums(n, n_bars, macro, piece, rng)
    else:
        kick = rumble = np.zeros(n)
        hats, kt = np.zeros((n, 2)), np.array([], dtype=int)
    bass, bev = render_bass(n, n_bars, piece, rng)
    stabs, sev = render_stabs(n, n_bars, macro, piece, rng)
    high = render_high(n, n_bars, piece)
    pads = render_pads(n, piece, rng) if use_pads else np.zeros((n, 2))
    air = render_air(n, macro, rng) if piece.get("airDb") is not None else None

    sp = vo["space"]
    stabs = space(stabs, sp["stabDelay"], sp["stabFb"], sp["stabWet"], sp["room"])
    high = space(high, sp["highDelay"], sp["highFb"], sp["highWet"], sp["room"])

    if piece["beats"]:
        bass *= sidechain(n, kt, 0.7)
        rumble *= sidechain(n, kt, 0.95, release=0.16)
        stabs *= sidechain(n, kt, 0.4)[:, None]
        high *= sidechain(n, kt, 0.3)[:, None]
        pads *= sidechain(n, kt, 0.6)[:, None]

    bus_cut = 700 * 2 ** (4.2 * macro)              # the arrangement: music bus low-pass
    for arr in (stabs, high, pads):
        for c in range(2):
            arr[:, c] = svf_lp(np.ascontiguousarray(arr[:, c]), bus_cut, 0.12, SR)

    busy = int(0.6 * n)
    stems = {}
    if piece["beats"]:
        kick = set_level(kick, -16.0, busy, hi=150)
        rumble = set_level(rumble, -22.0, busy)
        hats = set_level(hats, -36.7, busy, lo=5000)
        hats = (c := 1.25 * np.percentile(np.abs(hats), 99.99)) * np.tanh(hats / c)
        stems.update(kick=np.stack([kick, kick], 1), rumble=np.stack([rumble, rumble], 1), hats=hats)
    if bev:
        stems["bass"] = np.stack([set_level(bass, -18.0, busy, hi=400)] * 2, 1)
    stems["stabs"] = set_level(stabs, -29.0, busy, lo=200)
    if np.any(high):
        stems["high"] = set_level(high, -36.0, busy)
    if use_pads:
        stems["pads"] = set_level(pads, pads_db, busy)
    if air is not None:
        stems["air"] = set_level(air, piece["airDb"], busy)
    if piece.get("form"):
        gains, R = form_gains(piece, n, n_bars)
        for k, g in gains.items():
            if k in stems:
                stems[k] = stems[k] * g[:, None]

    raw = sum(stems.values())
    meter = pyln.Meter(SR)
    lim = Pedalboard([Limiter(threshold_db=-1.0, release_ms=60)])
    target = piece["lufs"]
    gain = 10 ** ((target - meter.integrated_loudness(raw)) / 20)
    for _ in range(3):
        mix = lim((raw * gain).T.astype(np.float32), SR).T
        gain *= 10 ** ((target - meter.integrated_loudness(mix)) / 20)
    mix = lim((raw * gain).T.astype(np.float32), SR).T

    out = ROOT / (a.out if a.out and not a.all else f"tracks/{name}")
    (out / "stems").mkdir(parents=True, exist_ok=True)
    for old in (out / "stems").glob("*.wav"):
        old.unlink()
    sf.write(out / "mix.wav", mix, SR, subtype="PCM_24")
    for k, v in stems.items():
        sf.write(out / "stems" / f"{k}.wav", (v * gain).astype(np.float32), SR, subtype="PCM_24")
    (out / "sequence.json").write_text(json.dumps({**piece, "variation": name, "bars": n_bars,
                                                   "bassNotes": len(bev), "stabs": len(sev)}, indent=1))
    peak_sum = 20 * np.log10(np.abs(raw * gain).max())
    print(f"{name:20s} {out.relative_to(ROOT)}  {piece['bpm']:.0f} BPM  {n_bars} bars  {n / SR / 60:.2f} min  "
          f"{meter.integrated_loudness(mix):.1f} LUFS  pre-limiter peak {peak_sum:+.1f} dBFS")


if __name__ == "__main__":
    main()
