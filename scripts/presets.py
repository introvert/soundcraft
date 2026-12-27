"""Presets for the polymeter soundscapes rendered by hypno.py: data only, plus how they combine.

A preset is a dict of overrides on BASE (the techno original, matched to the reference in
docs/references/aprs-it-was-just-a-dream.md); nested dicts merge, everything else replaces.
Each one is described in docs/soundscapes/. The keys:

  title, key, energy        display name, key, target entertainment level 0–10 (docs/concepts/entertainment-level.md)
  bpm, minutes, lufs        tempo, default length, mix loudness
  beats                     kick + hats + rumble; beatless presets get FORM/ACCENTS/air by default
  cycle, windowSteps        the odd cycle C in 16ths, and the harmony window (8·C)
  harmony                   chords, one per window, cycling: root (stab "root" slots, an octave up),
                            bass [low, up], chord, fifth [upper, lower], high [colour, top]
  bass / stab               slots on the cycle: (slot, index into the window's bass | "chord"/"root"/"fifth",
                            velocity); every {slot: n} drops that slot on every n-th cycle;
                            ghostEvery (steps, a multiple of C): slot 1 becomes a low ghost note
  high                      the sparkle: its own cycle (2·C) and (slot, index into high, velocity)
  pads                      the bed chord and its filter sweep period in bars
  macro                     the arrangement filter (0–1) at bars of a MACRO_BARS-bar timeline, or
  macroBreath               (lo, hi, period bars): a slow breath instead of builds
  hatSections, highSections bar ranges on the same timeline
  perc, texture, vox        optional hand percussion, environment (textures.py) and voices (voices.py)
  voices                    synth settings per layer (VOICES has the defaults)
  form, accents, airDb      override the beatless defaults below
"""
import json

MACRO_BARS = 250                # macro points and sections are written on a 250-bar timeline, scaled to the length

VOICES = {                      # defaults = the techno original, as matched to the reference
    "bass": {"decay": 0.2, "lp": 300},
    "stab": {"kind": "saw", "decay": 0.06, "cut": 420, "attack": 0.0015},
    "high": {"decay": 0.045},
    "space": {"stabDelay": (3, 5), "stabFb": 0.3, "stabWet": 0.3, "highDelay": (5, 10), "highFb": 0.5,
              "highWet": 0.35, "room": 0.7},
}

BASE = {
    "title": "Dream Cycle", "energy": 8, "bpm": 136.0, "minutes": 7.3, "beats": True, "lufs": -11.4, "padsDb": -36.0,
    "key": "F minor", "cycle": 5,
    # 5-step bass: root root · up up(soft). Every 20 steps slot 1 becomes a low ghost (the 5-cycle's variation).
    "bass": {"slots": [(0, 0, 1.0), (1, 0, 0.8), (2, 1, 0.35), (3, 1, 1.0), (4, 1, 0.4)], "every": {"2": 4, "4": 2},
             "ghostEvery": 20},
    # harmony windows of 40 steps (2.5 bars), cycling i → ♭VI → i → ♭VII
    "harmony": [
        {"name": "Fm",     "root": 53, "bass": [41, 48], "chord": [65, 68, 77], "fifth": [72, 60], "high": [87, 79]},
        {"name": "Dbmaj7", "root": 53, "bass": [37, 56], "chord": [61, 65, 72], "fifth": [68, 56], "high": [87, 77]},
        {"name": "Fm",     "root": 53, "bass": [41, 48], "chord": [65, 72, 75], "fifth": [72, 60], "high": [87, 79]},
        {"name": "Eb6",    "root": 51, "bass": [39, 58], "chord": [63, 70, 72], "fifth": [70, 58], "high": [86, 79]},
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


# Meditative variations: the same idea (odd cycles, interlock, filter as arrangement) with no beats,
# slower, softer voices, longer tails. Each overrides BASE.
VARIATIONS = {
    "dream_cycle": {},
    "dream_cycle_nobeats": {
        "title": "Dream Cycle (no beats)", "energy": 5, "beats": False, "lufs": -14.0, "padsDb": -30.0,
        "highSections": [(16, 244)],
        "voices": {"stab": {"decay": 0.09}, "space": {"stabWet": 0.38, "stabFb": 0.36}},
    },
    "still_water": {   # 84 BPM, D minor, mallets on the 5-cycle, sub pulses, a big room
        "title": "Still Water", "energy": 3, "bpm": 84.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -26.0,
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
        "title": "Slow Orbit", "energy": 3, "bpm": 72.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -27.0,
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
        "title": "Breathing Fifths", "energy": 1, "bpm": 60.0, "minutes": 12.0, "beats": False, "lufs": -17.0, "padsDb": -24.0,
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
        "title": "Tide Pool", "energy": 4, "bpm": 96.0, "minutes": 10.0, "beats": False, "lufs": -16.0, "padsDb": -27.0,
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
        "title": "Night Loom", "energy": 4, "bpm": 90.0, "minutes": 10.0, "beats": False, "lufs": -15.0, "padsDb": -30.0,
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
        "title": "Glass Rain", "energy": 4, "bpm": 108.0, "minutes": 10.0, "beats": False, "lufs": -17.0, "padsDb": -28.0,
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
        "title": "Deep Current", "energy": 1, "bpm": 70.0, "minutes": 15.0, "beats": False, "lufs": -18.0, "padsDb": -25.0,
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
    # ── themes: an environment and/or voices around the interlock ──────────────
    "jungle": {        # 100 BPM, marimba-like mallets and log drums in a dense, living jungle
        "title": "Jungle", "bpm": 100.0, "minutes": 10.0, "beats": False, "lufs": -14.0, "padsDb": -31.0,
        "key": "D major pentatonic", "energy": 6,
        "bass": {"slots": [(0, 0, 0.9), (3, 1, 0.6)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "D6/9",  "root": 50, "bass": [38, 45], "chord": [62, 66, 69, 71], "fifth": [69, 57], "high": [81, 86]},
            {"name": "Bm7",   "root": 47, "bass": [35, 42], "chord": [59, 62, 66, 69], "fifth": [66, 54], "high": [81, 83]},
            {"name": "Gmaj9", "root": 43, "bass": [31, 38], "chord": [59, 62, 66, 69], "fifth": [62, 50], "high": [81, 86]},
            {"name": "A6sus", "root": 45, "bass": [33, 40], "chord": [57, 62, 64, 66], "fifth": [64, 52], "high": [83, 88]},
        ],
        "stab": {"slots": [(1, "chord", 0.7), (2, "root", 0.45), (3, "root", 0.5), (4, "fifth", 0.55)], "every": {"2": 2}},
        "high": {"cycle": 10, "slots": [(3, 0, 0.5), (8, 1, 0.5)]},
        "pads": {"chord": [38, 45, 54, 57], "bars": 16},
        "perc": {"shaker": [0.6, 0.2, 0.4, 0.25], "log": [(0, 0, 1.0), (2, 1, 0.6), (3, 0, 0.5), (4, 1, 0.35)], "db": -28.0},
        "texture": {"kind": "jungle", "db": -22.0},
        "macroBreath": (0.35, 0.75, 16), "highSections": [(8, 250)],
        "voices": {"bass": {"decay": 0.4, "lp": 240}, "stab": {"kind": "mallet", "decay": 0.3}, "high": {"decay": 0.25},
                   "space": {"stabFb": 0.38, "stabWet": 0.4, "room": 0.85}},
    },
    "rain_forest": {   # 76 BPM, 7-cycle, soft mallets under steady rain, far birds, peepers, distant thunder
        "title": "Rain Forest", "bpm": 76.0, "minutes": 12.0, "beats": False, "lufs": -17.0, "padsDb": -28.0,
        "key": "E minor", "cycle": 7, "windowSteps": 56, "energy": 3,
        "bass": {"slots": [(0, 0, 0.8), (4, 1, 0.45)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Em9",      "root": 52, "bass": [40, 47], "chord": [59, 62, 66, 67], "fifth": [71, 59], "high": [83, 86]},
            {"name": "Cmaj7#11", "root": 48, "bass": [36, 43], "chord": [59, 64, 66, 67], "fifth": [67, 55], "high": [83, 88]},
            {"name": "Am9",      "root": 45, "bass": [33, 40], "chord": [59, 60, 64, 67], "fifth": [64, 52], "high": [81, 83]},
            {"name": "Bsus4",    "root": 47, "bass": [35, 42], "chord": [59, 64, 66, 71], "fifth": [66, 54], "high": [83, 88]},
        ],
        "stab": {"slots": [(2, "chord", 0.6), (5, "root", 0.4), (6, "fifth", 0.35)], "every": {}},
        "high": {"cycle": 14, "slots": [(10, 1, 0.45)]},
        "pads": {"chord": [40, 47, 54, 59], "bars": 14},
        "texture": {"kind": "rainforest", "db": -22.0},
        "vox": {"style": "choir", "voice": "alto", "vowels": ["u", "o"], "every": 4, "db": -36.0,
                "range": (55, 69), "reverb": (0.95, 0.6)},
        "macroBreath": (0.2, 0.5, 14), "highSections": [(12, 250)],
        "voices": {"bass": {"decay": 0.7, "lp": 200}, "stab": {"kind": "mallet", "decay": 0.6}, "high": {"decay": 0.4},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.42, "stabWet": 0.5, "highDelay": (7, 14), "room": 0.93}},
    },
    "city_chaos": {    # 112 BPM, dark plucks and a shaker under a busy street, a soft voice floating over it
        "title": "City Chaos", "bpm": 112.0, "minutes": 10.0, "beats": False, "lufs": -14.0, "padsDb": -32.0,
        "key": "C minor", "energy": 7,
        "bass": {"slots": [(0, 0, 1.0), (1, 0, 0.6), (3, 1, 0.8)], "every": {}, "ghostEvery": 20},
        "harmony": [
            {"name": "Cm9",    "root": 48, "bass": [36, 43], "chord": [63, 67, 70, 74], "fifth": [67, 55], "high": [84, 87]},
            {"name": "Abmaj7", "root": 44, "bass": [32, 39], "chord": [63, 67, 68, 72], "fifth": [63, 51], "high": [84, 87]},
            {"name": "Fm9",    "root": 41, "bass": [29, 36], "chord": [60, 63, 67, 68], "fifth": [60, 48], "high": [84, 87]},
            {"name": "G7sus",  "root": 43, "bass": [31, 38], "chord": [62, 65, 67, 72], "fifth": [62, 50], "high": [86, 89]},
        ],
        "stab": {"slots": [(1, "chord", 0.9), (2, "root", 0.4), (3, "root", 0.6), (4, "fifth", 0.6)], "every": {"2": 2}},
        "high": {"cycle": 10, "slots": [(4, 1, 0.6), (9, 1, 0.5)]},
        "pads": {"chord": [36, 43, 51, 55], "bars": 12},
        "perc": {"shaker": [0.6, 0.2, 0.4, 0.25], "log": [], "db": -33.0},
        "texture": {"kind": "city_chaos", "db": -21.0},
        "vox": {"style": "solo", "voice": "alto", "vowels": ["a", "o", "u"], "every": 2, "db": -28.0,
                "range": (60, 74), "breath": 0.35, "phraseCycles": [3, 2, 4], "reverb": (0.85, 0.4)},
        "macroBreath": (0.35, 0.8, 12), "highSections": [(8, 250)],
        "voices": {"bass": {"decay": 0.25, "lp": 280}, "stab": {"kind": "saw", "decay": 0.12, "cut": 380, "attack": 0.002},
                   "space": {"stabFb": 0.35, "stabWet": 0.35, "room": 0.8}},
    },
    "atmospheric_voices": {   # 64 BPM, a slow choir in a vast reverb over wind, the interlock barely there
        "title": "Atmospheric Voices", "bpm": 64.0, "minutes": 12.0, "beats": False, "lufs": -17.0, "padsDb": -31.0,
        "key": "A minor", "cycle": 7, "windowSteps": 56, "energy": 2,
        "bass": {"slots": [(0, 0, 0.6)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Am(add9)", "root": 45, "bass": [33, 40], "chord": [57, 60, 64, 71], "fifth": [64, 52], "high": [83, 88]},
            {"name": "Fmaj7",    "root": 41, "bass": [29, 36], "chord": [53, 57, 60, 64], "fifth": [60, 48], "high": [81, 84]},
            {"name": "Cmaj7",    "root": 48, "bass": [36, 43], "chord": [55, 59, 60, 64], "fifth": [67, 55], "high": [83, 86]},
            {"name": "Em7",      "root": 40, "bass": [28, 35], "chord": [55, 59, 62, 64], "fifth": [59, 47], "high": [79, 83]},
        ],
        "stab": {"slots": [(2, "chord", 0.5), (5, "fifth", 0.35)], "every": {}},
        "high": {"cycle": 14, "slots": [(10, 1, 0.4)]},
        "pads": {"chord": [33, 40, 47, 52], "bars": 14},
        "texture": {"kind": "wind", "db": -34.0},
        "vox": {"style": "choir", "voice": "alto", "vowels": ["a", "o", "u", "o"], "every": 1, "db": -23.0,
                "range": (55, 72), "reverb": (0.97, 0.7)},
        "macroBreath": (0.2, 0.5, 14), "highSections": [(14, 250)],
        "voices": {"bass": {"decay": 1.0, "lp": 180}, "stab": {"kind": "soft", "decay": 1.0, "attack": 0.05, "cut": 600},
                   "high": {"decay": 0.5},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.4, "stabWet": 0.55, "highDelay": (7, 14), "room": 0.95}},
    },
    "neon_rain": {     # 84 BPM, 7-cycle plucks, rain on a quiet city street, a breathy high voice with long echoes
        "title": "Neon Rain", "bpm": 84.0, "minutes": 10.0, "beats": False, "lufs": -15.0, "padsDb": -30.0,
        "key": "F minor", "cycle": 7, "windowSteps": 56, "energy": 5,
        "bass": {"slots": [(0, 0, 0.9), (4, 1, 0.5)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Fm9",    "root": 41, "bass": [29, 36], "chord": [56, 60, 63, 67], "fifth": [60, 48], "high": [84, 87]},
            {"name": "Dbmaj9", "root": 37, "bass": [37, 44], "chord": [60, 63, 65, 68], "fifth": [56, 44], "high": [84, 87]},
            {"name": "Bbm9",   "root": 46, "bass": [34, 41], "chord": [60, 61, 65, 68], "fifth": [65, 53], "high": [84, 89]},
            {"name": "Cm7",    "root": 48, "bass": [36, 43], "chord": [58, 60, 63, 67], "fifth": [67, 55], "high": [82, 87]},
        ],
        "stab": {"slots": [(2, "chord", 0.8), (3, "root", 0.4), (5, "root", 0.55), (6, "fifth", 0.5)], "every": {}},
        "high": {"cycle": 14, "slots": [(5, 0, 0.4), (12, 1, 0.5)]},
        "pads": {"chord": [41, 48, 56, 60], "bars": 14},
        "perc": {"shaker": [0.4, 0.12, 0.25, 0.12], "log": [], "db": -33.0},
        "texture": {"kind": "city_rain", "db": -23.0},
        "vox": {"style": "solo", "voice": "soprano", "vowels": ["o", "u", "a"], "every": 2, "db": -29.0,
                "range": (65, 79), "breath": 0.45, "phraseCycles": [4, 2, 6], "reverb": (0.93, 0.55)},
        "macroBreath": (0.25, 0.6, 14), "highSections": [(12, 250)],
        "voices": {"bass": {"decay": 0.5, "lp": 230}, "stab": {"kind": "saw", "decay": 0.16, "cut": 340, "attack": 0.003},
                   "space": {"stabDelay": (7, 4), "stabFb": 0.42, "stabWet": 0.42, "highDelay": (7, 14), "room": 0.88}},
    },
    "night_whispers": {   # 66 BPM, crickets and frogs at night, whispered vowels drifting in a big space
        "title": "Night Whispers", "bpm": 66.0, "minutes": 12.0, "beats": False, "lufs": -18.0, "padsDb": -28.0,
        "key": "D minor", "energy": 2,
        "bass": {"slots": [(0, 0, 0.7)], "every": {}, "ghostEvery": 0},
        "harmony": [
            {"name": "Dm(add9)", "root": 50, "bass": [38, 45], "chord": [57, 62, 64, 65], "fifth": [69, 57], "high": [81, 88]},
            {"name": "Bbmaj7",   "root": 46, "bass": [34, 41], "chord": [57, 58, 62, 65], "fifth": [65, 53], "high": [81, 86]},
            {"name": "Gm9",      "root": 43, "bass": [31, 38], "chord": [57, 58, 62, 65], "fifth": [62, 50], "high": [81, 86]},
            {"name": "Asus4",    "root": 45, "bass": [33, 40], "chord": [57, 62, 64, 69], "fifth": [64, 52], "high": [83, 88]},
        ],
        "stab": {"slots": [(1, "chord", 0.5), (4, "fifth", 0.35)], "every": {}},
        "high": {"cycle": 10, "slots": [(9, 1, 0.35)]},
        "pads": {"chord": [38, 45, 50, 57], "bars": 12},
        "texture": {"kind": "night", "db": -31.0},
        "vox": {"style": "whisper", "voice": "soprano", "vowels": ["u", "o", "a"], "every": 2, "db": -33.0,
                "range": (60, 76), "phraseCycles": [4, 3, 5], "reverb": (0.96, 0.65)},
        "macroBreath": (0.15, 0.45, 12), "highSections": [(14, 250)],
        "voices": {"bass": {"decay": 0.9, "lp": 190}, "stab": {"kind": "mallet", "decay": 0.7}, "high": {"decay": 0.5},
                   "space": {"stabFb": 0.4, "stabWet": 0.55, "room": 0.94}},
    },
}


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
# Themes open with the environment alone, let the music grow in it, and hand back to it at the end.
THEME_FORM = [
    (0.00, {"tex": 1, "pads": 0, "bass": 0, "stabs": 0, "high": 0, "vox": 0, "perc": 0, "air": 0.5}),
    (0.05, {"pads": 1}),
    (0.10, {"bass": 1}),
    (0.15, {"stabs": 1, "perc": 0.6}),
    (0.25, {"vox": 1, "high": 1, "perc": 1, "air": 1}),
    (0.48, {"stabs": 0.5, "vox": 0, "perc": 0.3}),                        # the environment comes forward
    (0.58, {"stabs": 1, "vox": 1, "perc": 1}),
    (0.82, {"vox": 0, "high": 0, "perc": 0}),
    (0.90, {"bass": 0, "stabs": 0, "air": 0.5}),                         # ends as it began: the place
]
ACCENTS = [1.0, 0.6, 0.8]          # a 3-step accent cycle on the interlock: 3 against C against 16


def merge(a, b):
    """Deep-merge preset overrides b onto a. "every" rules replace rather than merge, so a preset can
    clear the base's gating with {}."""
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) and k not in ("every",) else v
    return out


def build(name, beats=None):
    """The full piece for a preset, as plain JSON data (tuples become lists): BASE + overrides, and
    the beatless defaults (form, accents, air) when it has no beats. beats=False drops a preset's beats."""
    piece = json.loads(json.dumps(merge(BASE, VARIATIONS[name])))
    if beats is not None:
        piece["beats"] = beats
    if not piece["beats"]:
        piece.setdefault("form", THEME_FORM if ("texture" in piece or "vox" in piece) else AUTO_FORM)
        piece.setdefault("accents", ACCENTS)
        piece.setdefault("airDb", -50.0)
    return piece
