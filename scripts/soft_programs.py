"""Write 15 soft, warm (major / Lydian) soundscape programs to programs/.

Every tuned element (air tones, bowls, bells, sung bowl tones) sits on a pitch
class shared by all four chords, arps stay diatonic, and there are no noise
textures. Sleep programs get no arp and only a rare low bowl early on;
meditate gets sparse tuned bowls; calm a slow piano or pluck and a quiet bell;
focus / nature / explore the most movement.

    SURGE_DATA=... <generation venv>/bin/python scripts/soft_programs.py
"""
import json, os, sys
from pathlib import Path

GEN = Path(os.environ.get("SOUNDFOCUS_GENERATION", Path.home() / "code/mobile/soundfocus-app/generation"))
sys.path.insert(0, str(GEN))
import texture_synth
from compose import program

OUT = Path(__file__).resolve().parent.parent / "programs"
from compose import surge as _s
SURGE = _s.SURGE_DATA
F, P3 = "patches_factory/Pads/", "patches_3rdparty/"
K, PL = "patches_factory/Keys/", "patches_factory/Plucks/"

ADD9, MAJ9, SIX9 = [0, 4, 7, 14], [0, 4, 7, 11, 14], [0, 4, 7, 9, 14]
MAJ7, LYD, SUS2, SUS69 = [0, 4, 7, 11], [0, 4, 7, 11, 18], [0, 2, 7, 14], [0, 2, 7, 9, 14]


def chord(bass_pc, iv, top, root_pc=None):
    """Spread voicing: bass (36–45), its octave (low) or fifth, chord tones above, ascending."""
    root_pc = bass_pc if root_pc is None else root_pc
    bass = 36 + (bass_pc % 12)
    if bass > 45:
        bass -= 12
    # Under G2 a bass and its fifth crowd their overtones into one critical band and
    # beat (measured as roughness): double the bass at the octave there instead.
    if bass_pc == root_pc:
        notes = [bass, bass + (12 if bass < 43 else 7)]
    else:
        notes = [bass, bass + ((root_pc - bass_pc) % 12 or 12)]
    pcs = [(root_pc + i) % 12 for i in iv]
    last = max(notes[-1] + 1, 52) - 1
    for pc in pcs[1:] if bass_pc == root_pc else pcs:
        n = last + 1
        while n % 12 != pc:
            n += 1
        if n < 60 and n - last < 3:   # no seconds below middle C: move the tone up an octave
            n += 12
        if n > 74 or n in notes:
            continue
        notes.append(n)
        last = max(last, n) if n - 12 > last else n
    notes = sorted(set(notes))
    return {"notes": notes, "top": top}


def common_pcs(chords):
    """Pitch classes safe over every chord: in all four, else in three and
    never a semitone or tritone... (only a semitone) away from a note of the fourth."""
    sets = [{n % 12 for n in c["notes"]} for c in chords]
    common = set.intersection(*sets)
    if len(common) >= 2:
        return common
    out = set(common)
    for pc in range(12):
        holders = [s for s in sets if pc in s]
        if len(holders) == 3:
            other = next(s for s in sets if pc not in s)
            if all(((pc - o) % 12) not in (1, 11) for o in other):
                out.add(pc)
    return out


def fit(chords, lo=72, hi=92):
    pcs = common_pcs(chords)
    return [n for n in range(lo, hi) if n % 12 in pcs][:6]


def hz(m):
    return round(440 * 2 ** ((m - 69) / 12), 1)


def safe(chords, m):
    assert m % 12 in common_pcs(chords), ("off-chord tone", m)
    return m


def ev(kind, chords, midi, every, gain, lo=0.08, hi=0.92):
    return {"kind": "interval", "asset": f"synth:{kind}:{hz(safe(chords, midi))}", "everySec": every,
            "gain": gain, "activeWhen": {"fromRatio": lo, "toRatio": hi}}


def prog(slug, name, cat, color, desc, tags, tonic, chords, body, halo, air,
         lp=9000, ahp=1600, breath=3, reverb=(4.5, 0.34), drone=0.4, arp=None, events=None, sing=None):
    if air == "fit":
        air = {"surge": F + "Distant", "tones": fit(chords)}
    elif isinstance(air, str):
        air = {"surge": air, "tones": fit(chords)}
    if arp:
        arp = dict(arp)
        for t in arp["tones"]:
            assert (t - tonic) % 12 in ((0, 2, 4, 5, 7, 9, 11) if slug != "silk_sky" else (0, 2, 4, 6, 7, 9, 11)), (slug, t)
    extras = None
    if sing:   # rubbed-bowl tones on a shared chord tone: [midi, at s, dur s, level] in pads 1 and 3
        extras = {pad: {"sing": [[safe(chords, m), at, dur, lvl] for m, at, dur, lvl in sing]} for pad in ("pad1", "pad3")}
    p = {
        "format": "soundcraft.soundscape", "version": 1, "slug": slug, "name": name,
        "category": cat, "color": color, "description": desc, "tags": tags,
        "key": {"tonic": tonic, "mode": "major"}, "chords": chords,
        "instruments": {"body": body, "halo": halo}, "air": air,
        "bands": {"padLowPassHz": lp, "airHighPassHz": ahp}, "breathDb": breath,
        "reverb": {"rt60Sec": reverb[0], "wet": reverb[1]}, "droneGain": drone,
        "texture": None, "events": events or {}, "arp": arp, "packVersion": "1.0.0",
    }
    if extras:
        p["extras"] = extras
    return p


def soft_arp(patch, bpm, tones, div=2, rest=0.15, gate=0.85, gain=0.55, filt=(700.0, 3400.0, 0.2), echo=(1.0, 0.3, 0.24)):
    return {"patch": patch, "bpm": bpm, "division": div, "bars": 8, "tones": tones, "gate": gate, "rest": rest,
            "filter": list(filt), "echo": list(echo), "gain": gain}


C, Db, D, Eb, E, Fp, Gb, G, Ab, A, Bb, B = range(12)
CH = {
    "soft_morning": [chord(G, ADD9, [66, 67]), chord(C, MAJ9, [67, 69]), chord(G, MAJ7, [69, 67]), chord(D, SUS69, [66, 69])],
    "honey_light": [chord(Fp, MAJ9, [67, 69]), chord(Bb, LYD, [69, 67]), chord(Fp, SIX9, [65, 67]), chord(C, SUS69, [67, 69])],
    "cloud_drift": [chord(D, MAJ9, [66, 64]), chord(G, MAJ9, [66, 67]), chord(D, SIX9, [64, 66]), chord(A, SUS2, [64, 66])],
    "meadow_breeze": [chord(A, SIX9, [68, 69]), chord(D, MAJ9, [66, 69]), chord(A, ADD9, [64, 68]), chord(E, SUS69, [66, 64])],
    "golden_hour": [chord(Eb, MAJ9, [67, 70]), chord(Ab, MAJ9, [67, 68]), chord(Eb, ADD9, [65, 67]), chord(Bb, SUS69, [65, 67])],
    "gentle_tide": [chord(C, MAJ9, [67, 64]), chord(Fp, MAJ7, [65, 64]), chord(C, ADD9, [62, 64]), chord(G, SUS69, [62, 64])],
    "lantern_glow": [chord(Bb, MAJ9, [65, 69]), chord(Eb, MAJ9, [67, 65]), chord(Bb, ADD9, [62, 65]), chord(Fp, SUS69, [65, 67])],
    "spring_rain": [chord(E, MAJ9, [68, 71]), chord(A, MAJ9, [68, 69]), chord(E, SIX9, [66, 68]), chord(B, SUS2, [66, 68])],
    "silk_sky": [chord(D, LYD, [68, 69]), chord(E, ADD9, [66, 68], root_pc=E), chord(D, MAJ9, [66, 69]), chord(A, ADD9, [64, 66])],
    "warm_blanket": [chord(Fp, MAJ7, [64, 65]), chord(Fp, ADD9, [65, 62], root_pc=Bb), chord(Fp, ADD9, [64, 67]), chord(Fp, SUS69, [64, 67], root_pc=C)],
    "petal_float": [chord(A, MAJ9, [68, 69]), chord(D, LYD, [68, 66]), chord(A, ADD9, [64, 68]), chord(E, SUS69, [66, 64])],
    "sunlit_garden": [chord(C, ADD9, [64, 67]), chord(Fp, MAJ9, [67, 69]), chord(C, MAJ7, [67, 64]), chord(G, SIX9, [66, 67])],
    "cotton_dreams": [chord(Eb, MAJ7, [65, 67]), chord(Ab, ADD9, [67, 70]), chord(Eb, MAJ9, [65, 62]), chord(Bb, SUS69, [65, 63])],
    "easy_breath": [chord(G, SIX9, [66, 67]), chord(G, MAJ9, [67, 69], root_pc=C), chord(G, MAJ9, [69, 66]), chord(G, SUS2, [66, 69], root_pc=D)],
    "bright_horizon": [chord(D, ADD9, [66, 69]), chord(G, MAJ9, [69, 71]), chord(D, MAJ9, [69, 66]), chord(A, SUS69, [64, 66])],
}


def pick(slug, lo, hi, n=0):
    """The n-th safe tone in [lo, hi)."""
    return [m for m in range(lo, hi) if m % 12 in common_pcs(CH[slug])][n]


def E_(slug, kind, lo, hi, every, gain, n=0, a=0.08, b=0.92):
    return ev(kind, CH[slug], pick(slug, lo, hi, n), every, gain, a, b)


SUIT, LIGHT, DIAM = K + "Soft Suitcase", PL + "Light 1", PL + "Diamonds"
P = [
    prog("soft_morning", "Soft Morning", "calm", "3A4A2C",
         "Unhurried G-major warmth with a slow electric piano and far-off bells, like light finding the room.",
         ["morning", "warm", "gentle", "piano"], G, CH["soft_morning"], F + "Pad 3", F + "Ghost Pad", "fit",
         arp=soft_arp(SUIT, 62, [62, 66, 67, 71, 74, 79]),
         events={"bell_hi": E_("soft_morning", "bell", 84, 96, 53, 0.12), "bell_lo": E_("soft_morning", "bell", 72, 84, 79, 0.1, 1)}),
    prog("honey_light", "Honey Light", "calm", "4A3418",
         "Golden F-major chords with singing bowls that bloom and fade, sweet and slow.",
         ["warm", "golden", "bowls", "glow"], Fp, CH["honey_light"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad", "fit",
         reverb=(4.5, 0.34), sing=[(pick("honey_light", 48, 60), 3.0, 26.0, 0.8)],
         events={"bowl_lo": E_("honey_light", "bowl", 48, 60, 61, 0.3), "bowl_mid": E_("honey_light", "bowl", 60, 72, 89, 0.24, 1)}),
    prog("cloud_drift", "Cloud Drift", "sleep", "2A3550",
         "Weightless D-major pads with a slow singing bowl beneath, soft at every edge.",
         ["clouds", "floating", "soft", "sleep"], D, CH["cloud_drift"], P3 + "Cybersoda/Pads/Origin", F + "Ghost Pad", "fit",
         lp=6500, breath=5, reverb=(6.5, 0.4), sing=[(pick("cloud_drift", 48, 60), 6.0, 30.0, 0.7)],
         events={"bowl": E_("cloud_drift", "bowl", 48, 60, 113, 0.2, 0, 0.05, 0.6)}),
    prog("meadow_breeze", "Meadow Breeze", "nature", "34502A",
         "Open A-major fields, glinting plucks drifting by and a bell now and then on the breeze.",
         ["meadow", "open", "bright", "sparkle"], A, CH["meadow_breeze"], F + "Pad 3", F + "Ghost Pad", "fit",
         lp=11000, ahp=2200,
         arp=soft_arp(DIAM, 66, [69, 71, 73, 76, 78, 81], div=4, rest=0.25, gate=0.5, gain=0.55, filt=(1200.0, 6000.0, 0.15), echo=(1.5, 0.35, 0.3)),
         events={"bell": E_("meadow_breeze", "bell", 84, 96, 47, 0.12)}),
    prog("golden_hour", "Golden Hour", "calm", "553A20",
         "The long warm light of late afternoon: wide E-flat chords, a lazy electric piano, one low bowl.",
         ["sunset", "warm", "piano", "glow"], Eb, CH["golden_hour"],
         P3 + "Cybersoda/Pads/Origin", F + "Ghost Pad", P3 + "Cybersoda/Pads/Sparkle Mountain",
         lp=10000, ahp=1800, reverb=(5.0, 0.36),
         arp=soft_arp(SUIT, 66, [63, 67, 70, 72, 74, 75]),
         events={"bowl": E_("golden_hour", "bowl", 48, 60, 79, 0.26)}),
    prog("gentle_tide", "Gentle Tide", "sleep", "1E3A4A",
         "Soft C-major swells rolling in and out, with a bowl's hum rising under each wave.",
         ["ocean", "swells", "soft", "sleep"], C, CH["gentle_tide"], F + "Still", F + "Ghost Pad", "fit",
         lp=6000, breath=6, reverb=(6.0, 0.38), sing=[(pick("gentle_tide", 48, 60), 5.0, 28.0, 0.7)],
         events={"bowl": E_("gentle_tide", "bowl", 52, 64, 97, 0.2, 0, 0.05, 0.6)}),
    prog("lantern_glow", "Lantern Glow", "calm", "40301C",
         "A slow electric piano over warm B-flat chords, a small bell catching the light, like a lamp left on.",
         ["piano", "warm", "evening", "cosy"], Bb, CH["lantern_glow"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad", "fit",
         lp=8500, reverb=(4.0, 0.32),
         arp=soft_arp(SUIT, 60, [62, 65, 67, 70, 72, 74], rest=0.12),
         events={"bell": E_("lantern_glow", "bell", 79, 91, 59, 0.12)}),
    prog("spring_rain", "Spring Rain", "calm", "2E4A40",
         "Notes falling like light spring rain over fresh E-major chords, with bright bell drops.",
         ["fresh", "plucks", "soft", "spring"], E, CH["spring_rain"], F + "Pad 3", F + "Ghost Pad", "fit",
         lp=9000, reverb=(4.5, 0.34),
         arp=soft_arp(LIGHT, 56, [64, 66, 68, 71, 73, 76], rest=0.12, gate=0.9, filt=(700.0, 3000.0, 0.2), echo=(1.0, 0.3, 0.25)),
         events={"drop_a": E_("spring_rain", "bell", 84, 96, 37, 0.1), "drop_b": E_("spring_rain", "bell", 84, 100, 61, 0.09, 1)}),
    prog("silk_sky", "Silk Sky", "explore", "26385A",
         "Lydian shimmer in D: sparkling plucks wheeling high and bells ringing out across an open sky.",
         ["lydian", "shimmer", "sky", "wonder"], D, CH["silk_sky"],
         P3 + "Cybersoda/Pads/Space Station", P3 + "Jacky Ligon/Pads/Open Spaces", F + "Ghost Pad",
         lp=12000, ahp=2200, reverb=(6.0, 0.38),
         arp=soft_arp(DIAM, 64, [69, 71, 73, 74, 76, 80], div=4, rest=0.2, gate=0.5, gain=0.58, filt=(1500.0, 8000.0, 0.15), echo=(1.5, 0.3, 0.28)),
         events={"bell_a": E_("silk_sky", "bell", 84, 96, 41, 0.11), "bell_b": E_("silk_sky", "bell", 84, 100, 83, 0.1, 1)}),
    prog("warm_blanket", "Warm Blanket", "sleep", "3A2A24",
         "A low, soft F pedal under slowly changing chords and a humming bowl, wrapped and safe.",
         ["sleep", "warm", "cosy", "low"], Fp, CH["warm_blanket"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad", "fit",
         lp=5500, breath=6, reverb=(6.0, 0.38), sing=[(pick("warm_blanket", 48, 60), 4.0, 30.0, 0.65)]),
    prog("petal_float", "Petal Float", "meditate", "4A2E44",
         "Soft wordless voices in A major and three tuned bowls taking turns, unhurried.",
         ["voices", "bowls", "peaceful", "meditate"], A, CH["petal_float"], F + "Choir Pad Thing", F + "Ooh", "fit",
         lp=9000, reverb=(7.0, 0.42),
         events={"bowl_low": E_("petal_float", "bowl", 45, 57, 67, 0.36, 0, 0.03),
                 "bowl_mid": E_("petal_float", "bowl", 52, 64, 97, 0.28, 0, 0.08),
                 "bowl_high": E_("petal_float", "bowl", 57, 69, 131, 0.22, 0, 0.12, 0.9)}),
    prog("sunlit_garden", "Sunlit Garden", "nature", "3C4E24",
         "Bright C-major chords, plucked notes skipping like birdsong and little bells among the leaves.",
         ["garden", "bright", "playful", "plucks"], C, CH["sunlit_garden"], F + "Pad 3", F + "Ghost Pad", "fit",
         lp=11000, ahp=2200,
         arp=soft_arp(DIAM, 72, [72, 74, 76, 79, 81, 84], div=4, rest=0.25, gate=0.45, gain=0.55, filt=(1500.0, 7000.0, 0.15), echo=(0.75, 0.3, 0.25)),
         events={"bell_a": E_("sunlit_garden", "bell", 84, 96, 43, 0.11), "bell_b": E_("sunlit_garden", "bell", 84, 100, 67, 0.1, 1)}),
    prog("cotton_dreams", "Cotton Dreams", "sleep", "30284A",
         "Feather-soft E-flat pads under a planetarium sky, a bowl humming low, drifting toward sleep.",
         ["dreamy", "soft", "sleep", "night"], Eb, CH["cotton_dreams"], P3 + "Cybersoda/Pads/Utopia ", P3 + "Cybersoda/Pads/Origin",
         P3 + "Jacky Ligon/Pads/Planetarium", lp=6500, breath=5, reverb=(7.0, 0.42),
         sing=[(pick("cotton_dreams", 48, 60), 5.0, 30.0, 0.65)]),
    prog("easy_breath", "Easy Breath", "meditate", "2C4440",
         "Light G-major air with soft bowls marking slow breaths in and out.",
         ["breath", "bowls", "calm", "open"], G, CH["easy_breath"], F + "Pad 3", F + "Ghost Pad", F + "Ghost Pad",
         lp=8000, breath=6, reverb=(5.5, 0.38), drone=0.5, sing=[(pick("easy_breath", 55, 67), 2.0, 22.0, 0.7)],
         events={"bowl_low": E_("easy_breath", "bowl", 43, 55, 61, 0.34, 0, 0.03), "bowl_mid": E_("easy_breath", "bowl", 50, 62, 89, 0.26, 0, 0.08)}),
    prog("bright_horizon", "Bright Horizon", "focus", "1E3E58",
         "Clear D-major chords, a gently rolling pluck pattern and a bell on the horizon: uplifting, never busy.",
         ["bright", "clear", "focus", "uplifting"], D, CH["bright_horizon"], F + "Harmonic Sweep", F + "Ghost Pad", "fit",
         lp=11000, reverb=(4.0, 0.3),
         arp=soft_arp(DIAM, 76, [69, 71, 73, 74, 76, 78], div=4, rest=0.07, gate=0.5, gain=0.6, filt=(1200.0, 6000.0, 0.15), echo=(1.5, 0.35, 0.3)),
         events={"bell": E_("bright_horizon", "bell", 84, 96, 61, 0.12), "bell_lo": E_("bright_horizon", "bell", 74, 86, 41, 0.1, 0, 0.2)}),
]

# ── batch 2: more meditate / sleep / focus / nature ──────────────────────────
CH.update({
    "inner_light": [chord(C, MAJ9, [67, 64]), chord(Fp, ADD9, [67, 69]), chord(C, SIX9, [64, 67]), chord(G, SUS2, [62, 67])],
    "lotus_bloom": [chord(Fp, ADD9, [65, 67]), chord(Bb, MAJ9, [65, 69]), chord(Fp, SIX9, [64, 65]), chord(C, SUS69, [62, 67])],
    "still_mind": [chord(D, SIX9, [64, 66]), chord(G, MAJ9, [66, 69]), chord(D, ADD9, [66, 64]), chord(A, SUS2, [64, 69])],
    "heart_space": [chord(Bb, ADD9, [65, 70]), chord(Eb, MAJ9, [65, 67]), chord(Bb, SIX9, [62, 65]), chord(Fp, SUS2, [65, 67])],
    "moon_cradle": [chord(Ab, MAJ7, [63, 67]), chord(Db, ADD9, [63, 65]), chord(Ab, ADD9, [63, 60]), chord(Eb, SUS2, [63, 65])],
    "velvet_night": [chord(E, ADD9, [64, 66]), chord(A, MAJ7, [64, 68]), chord(E, SIX9, [63, 64]), chord(B, SUS2, [64, 66])],
    "starlit_slumber": [chord(B, ADD9, [66, 63]), chord(E, MAJ7, [66, 68]), chord(B, SIX9, [63, 66]), chord(Gb, SUS2, [66, 61])],
    "soft_harbor": [chord(G, MAJ7, [62, 66]), chord(C, ADD9, [64, 67]), chord(G, ADD9, [62, 67]), chord(D, SUS2, [64, 69])],
    "clear_stream": [chord(C, ADD9, [67, 69]), chord(A, [0, 3, 7, 10, 14], [67, 64]), chord(Fp, MAJ9, [69, 67]), chord(G, SUS69, [67, 69])],
    "steady_glow": [chord(A, ADD9, [69, 71]), chord(D, MAJ9, [69, 66]), chord(A, SIX9, [66, 69]), chord(E, SUS2, [66, 68])],
    "dawn_chorus": [chord(Fp, SIX9, [69, 72]), chord(Bb, ADD9, [69, 70]), chord(Fp, MAJ9, [67, 69]), chord(C, SUS2, [67, 72])],
    "sea_glass": [chord(E, MAJ9, [66, 68]), chord(A, MAJ9, [68, 66]), chord(E, ADD9, [66, 71]), chord(B, SUS2, [66, 68])],
})

P += [
    prog("inner_light", "Inner Light", "meditate", "3C3450",
         "Wordless voices in C major, three bowls tuned to the chord, and long quiet between them.",
         ["voices", "bowls", "stillness", "meditate"], C, CH["inner_light"], F + "Choir Pad Thing", F + "Ooh", "fit",
         lp=8500, reverb=(7.0, 0.42), drone=0.5,
         events={"bowl_low": E_("inner_light", "bowl", 36, 48, 71, 0.36, 0, 0.03),
                 "bowl_mid": E_("inner_light", "bowl", 48, 60, 103, 0.28, 0, 0.08),
                 "bowl_high": E_("inner_light", "bowl", 60, 72, 139, 0.2, 0, 0.12, 0.9)}),
    prog("lotus_bloom", "Lotus Bloom", "meditate", "4A3040",
         "Warm F-major pads with a singing bowl that swells and opens like a flower, again and again.",
         ["bowls", "warm", "open", "meditate"], Fp, CH["lotus_bloom"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad", "fit",
         lp=8500, reverb=(6.0, 0.4), sing=[(pick("lotus_bloom", 48, 60), 2.0, 30.0, 0.8)],
         events={"bowl": E_("lotus_bloom", "bowl", 48, 60, 83, 0.28, 0, 0.05)}),
    prog("still_mind", "Still Mind", "meditate", "2A3A3A",
         "A plain, open D-major bed and a low bowl every minute or so: nothing to follow, nothing to fix.",
         ["simple", "bowls", "open", "stillness"], D, CH["still_mind"], F + "Still", F + "Ghost Pad", F + "Ghost Pad",
         lp=7500, breath=5, reverb=(6.0, 0.4), drone=0.55,
         events={"bowl": E_("still_mind", "bowl", 38, 50, 67, 0.34, 0, 0.03)}),
    prog("heart_space", "Heart Space", "meditate", "4A2C34",
         "Tender B-flat chords, a humming bowl and a small bell, for a softer, kinder sit.",
         ["warm", "kind", "bowls", "bell"], Bb, CH["heart_space"], F + "Pad 3", F + "Ghost Pad", "fit",
         lp=8500, reverb=(6.0, 0.4), sing=[(pick("heart_space", 46, 58), 4.0, 26.0, 0.7)],
         events={"bell": E_("heart_space", "bell", 77, 89, 97, 0.1, 0, 0.1, 0.9)}),
    prog("moon_cradle", "Moon Cradle", "sleep", "222644",
         "Low A-flat pads rocking slowly between two chords' worth of warmth, a bowl humming under them.",
         ["sleep", "lullaby", "warm", "low"], Ab, CH["moon_cradle"], P3 + "Cybersoda/Pads/Utopia ", P3 + "Cybersoda/Pads/Origin", "fit",
         lp=5500, breath=6, reverb=(7.0, 0.42), sing=[(pick("moon_cradle", 44, 56), 5.0, 30.0, 0.6)]),
    prog("velvet_night", "Velvet Night", "sleep", "1E1C38",
         "Dark-blue but gentle E-major pads, rounded and low, that never ask for attention.",
         ["sleep", "night", "soft", "low"], E, CH["velvet_night"], F + "Still", F + "Ghost Pad", F + "Ghost Pad",
         lp=5000, breath=6, reverb=(7.0, 0.42)),
    prog("starlit_slumber", "Starlit Slumber", "sleep", "1A2040",
         "B-major warmth under a faint planetarium glow, slowly dimming toward sleep.",
         ["sleep", "stars", "dreamy", "soft"], B, CH["starlit_slumber"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad",
         {"surge": F + "Distant", "tones": fit(CH["starlit_slumber"], 66, 86)}, ahp=1200, lp=6000, breath=5, reverb=(7.0, 0.42),
         events={"bowl": E_("starlit_slumber", "bowl", 47, 59, 127, 0.18, 0, 0.05, 0.5)}),
    prog("soft_harbor", "Soft Harbor", "sleep", "1C3040",
         "A safe, still G-major harbour at night: slow swells and a bowl's hum, nothing more.",
         ["sleep", "safe", "still", "warm"], G, CH["soft_harbor"], P3 + "Cybersoda/Pads/Origin", F + "Ghost Pad", "fit",
         lp=5500, breath=6, reverb=(6.5, 0.4), sing=[(pick("soft_harbor", 43, 55), 4.0, 30.0, 0.6)]),
    prog("clear_stream", "Clear Stream", "focus", "1C3A4C",
         "An unhurried electric piano flowing over C-major chords: steady, warm and easy to work beside.",
         ["piano", "steady", "focus", "warm"], C, CH["clear_stream"], P3 + "Cybersoda/Pads/Utopia ", F + "Ghost Pad",
         {"surge": F + "Distant", "tones": fit(CH["clear_stream"], 64, 86)}, ahp=1200,
         lp=9000, reverb=(3.8, 0.3),
         arp=soft_arp(SUIT, 70, [64, 67, 69, 72, 74, 76], div=4, rest=0.08, gate=0.7, gain=0.65),
         events={"bell": E_("clear_stream", "bell", 79, 91, 47, 0.12), "bell_hi": E_("clear_stream", "bell", 84, 96, 73, 0.08, 0, 0.3)}),
    prog("steady_glow", "Steady Glow", "focus", "203C50",
         "Soft plucks keeping an even, quiet pulse over open A-major harmony.",
         ["plucks", "steady", "focus", "clear"], A, CH["steady_glow"], F + "Pad 3", F + "Ghost Pad",
         {"surge": F + "Distant", "tones": fit(CH["steady_glow"], 64, 86)}, ahp=1200,
         lp=10000, reverb=(3.8, 0.3),
         arp=soft_arp(LIGHT, 64, [64, 66, 69, 71, 73, 76], div=4, rest=0.07, gate=0.7, gain=0.62),
         events={"bell": E_("steady_glow", "bell", 81, 93, 53, 0.12), "bell_hi": E_("steady_glow", "bell", 86, 98, 79, 0.08, 0, 0.3)}),
    prog("dawn_chorus", "Dawn Chorus", "nature", "40482A",
         "Morning in F major: little high plucks calling back and forth like birds, and bells catching first light.",
         ["morning", "birdsong", "bright", "playful"], Fp, CH["dawn_chorus"], F + "Pad 3", F + "Ghost Pad", "fit",
         lp=11000, ahp=2200,
         arp=soft_arp(DIAM, 84, [77, 79, 81, 84, 86, 89], div=4, rest=0.35, gate=0.4, gain=0.52, filt=(2000.0, 9000.0, 0.15), echo=(0.75, 0.3, 0.25)),
         events={"bell_a": E_("dawn_chorus", "bell", 84, 96, 39, 0.1), "bell_b": E_("dawn_chorus", "bell", 84, 100, 59, 0.09, 1)}),
    prog("sea_glass", "Sea Glass", "calm", "2A4A4A",
         "Smooth E-major colours turned over and over, with glassy bells and slow sparkling plucks.",
         ["glass", "sparkle", "calm", "bright"], E, CH["sea_glass"], F + "Harmonic Sweep", F + "Ghost Pad", "fit",
         lp=10000, ahp=2000, reverb=(5.0, 0.36),
         arp=soft_arp(DIAM, 60, [68, 71, 73, 76, 78, 80], rest=0.3, gate=0.6, gain=0.45, filt=(1500.0, 7000.0, 0.15), echo=(1.5, 0.3, 0.28)),
         events={"bell": E_("sea_glass", "bell", 84, 96, 53, 0.1)}),
]

textures = set(texture_synth.PRESETS)
bad = 0

# ── lighter and more varied (after listening: some felt heavy, e.g. Easy Breath) ──
# LIGHTER: the chord bass lifted an octave where it sat under A2, drone halved,
# bowls and sung tones under C3 raised an octave. Same harmony, less weight.
LIGHTER = {"easy_breath", "still_mind", "inner_light", "lotus_bloom", "golden_hour", "lantern_glow",
           "gentle_tide", "starlit_slumber", "warm_blanket"}
EP1, FBELL, AEG, MBOX, BELL1 = K + "EP 1", PL + "Fantasy Bell", PL + "Ambient E-Guitar", PL + "Good Childhood", PL + "Bell 1"
_ = None
# Step patterns (16 steps, tone index or rest), one per arp variant, so each pad
# change brings a new figure instead of the same up-down run.
ROLL = [[0, _, 2, _, 4, _, 2, _, 1, _, 3, _, 5, _, 3, _], [0, 2, 4, _, 5, _, 4, _, 1, 3, 5, _, 4, _, _, _],
        [2, _, 0, _, 3, _, 1, _, 4, _, 2, _, 5, _, _, _], [0, _, _, 4, _, _, 2, _, 1, _, _, 5, _, _, 3, _]]
CALL = [[0, 2, _, _, _, _, _, _, 4, 5, _, _, _, _, _, _], [5, 4, _, _, _, _, _, _, 2, 0, _, _, _, _, _, _],
        [1, 3, 5, _, _, _, _, _, _, _, 3, _, _, _, _, _], [4, _, 2, _, _, _, _, _, 0, _, 1, _, _, _, _, _]]
SPARSE = [[0, _, _, 3, _, _, 1, _, _, 4, _, _, 2, _, _, _], [4, _, _, 2, _, _, 5, _, _, 1, _, _, 3, _, _, _],
          [5, _, _, 3, _, _, 0, _, _, 2, _, _, 4, _, _, _], [1, _, _, 4, _, _, 2, _, _, 5, _, _, 0, _, _, _]]
VARY = {   # slug -> arp (new instrument and/or pattern)
    "golden_hour": dict(patch=AEG, bpm=64, steps=ROLL, rest=0.0, gate=0.9, gain=0.55),
    "lantern_glow": dict(patch=EP1, bpm=58, steps=ROLL, rest=0.0, gate=0.8, gain=0.55),
    "sea_glass": dict(patch=FBELL, bpm=56, steps=CALL, rest=0.0, gate=0.6, gain=0.5),
    "honey_light": dict(patch=MBOX, bpm=60, steps=SPARSE, rest=0.0, gate=1.0, gain=0.42, echo=[1.5, 0.45, 0.35], tones=lambda c: fit(c, 67, 100)),
    "meadow_breeze": dict(patch=BELL1, bpm=66, steps=CALL, rest=0.0, gate=0.6, gain=0.5),
    "sunlit_garden": dict(steps=CALL),
    "clear_stream": dict(steps=ROLL),
    "lotus_bloom": dict(patch=FBELL, bpm=56, steps=SPARSE, octaves=False, rest=0.0, gate=1.0, gain=0.38, echo=[1.5, 0.45, 0.35], tones=lambda c: fit(c, 67, 100)),
    "heart_space": dict(patch=MBOX, bpm=50, steps=SPARSE, rest=0.0, gate=1.0, gain=0.36, echo=[1.5, 0.45, 0.35], tones=lambda c: fit(c, 67, 100)),
}


# LUSH (all but explore): "lush, rich pads, reverb, softness, 3D, must feel like
# heaven". A higher octave of an inner chord tone on every chord (octaves can't
# beat), a longer and wetter hall, a slower breath, and the air layer a little
# brighter. Category sets the hall: sleep and meditate largest.
HALL = {"sleep": (8.5, 0.5), "meditate": (8.0, 0.5), "calm": (7.0, 0.46), "nature": (6.5, 0.44), "focus": (5.5, 0.4)}


# THIN: not every soundscape should be full. These keep few voices at once (bass and
# three upper tones, no added octave) in a large hall: open, spacious, minimal.
# One or two per category, so each offers both full and sparse.
THIN = {"still_mind", "petal_float", "moon_cradle", "velvet_night", "spring_rain", "steady_glow"}


def lush(p):
    if p["category"] not in HALL:
        return
    if p["slug"] in THIN:
        for c in p["chords"]:
            c["notes"] = [c["notes"][0]] + c["notes"][-3:]
    for c in ([] if p["slug"] in THIN else p["chords"]):
        n = c["notes"]
        for x in (n[-2] + 12, n[-3] + 12):
            if x <= 81 and x not in n:
                n.append(x)
                break
        c["notes"] = sorted(n)
    rt, wet = HALL[p["category"]]
    p["reverb"] = {"rt60Sec": max(rt, p["reverb"]["rt60Sec"]), "wet": max(wet, p["reverb"]["wet"])}
    p["breathDb"] = max(p["breathDb"], 4)
    p["bands"]["airHighPassHz"] = min(p["bands"]["airHighPassHz"], 1400)


# WAVES: the low end never holds still (bass and drone that never let go felt like
# constant pressure, e.g. Cotton Dreams). Depth dB, drone wave period s; sleep the
# longest, softest waves. VAST: a few get an enormous hall, near-endless tails.
WAVES = {"sleep": (11, 120), "meditate": (9, 90), "calm": (7, 70), "nature": (6, 60), "focus": (4, 60)}
LONG_WAVES = {"cotton_dreams", "moon_cradle", "still_mind", "lotus_bloom", "sea_glass"}   # 150 s
VAST = {"cotton_dreams": (13.0, 0.6), "starlit_slumber": (14.0, 0.62), "inner_light": (12.0, 0.58),
        "sea_glass": (12.0, 0.56), "petal_float": (12.0, 0.58)}


def waves(p):
    if p["category"] in WAVES:
        d, per = WAVES[p["category"]]
        p["lowWaves"] = {"depthDb": d, "periodSec": 150 if p["slug"] in LONG_WAVES else per}
        p["droneGain"] = min(p["droneGain"], 0.3)
    if p["slug"] in VAST:
        p["reverb"] = {"rt60Sec": VAST[p["slug"]][0], "wet": VAST[p["slug"]][1]}


def lighten(p):
    for c in p["chords"]:
        c["notes"] = sorted({n + 12 if n < 45 else n for n in c["notes"]})
    p["droneGain"] = round(p["droneGain"] * 0.5, 3)
    for e in p["events"].values():
        k, kind, f = e["asset"].split(":")
        if kind == "bowl" and float(f) < 130.8:
            e["asset"] = f"synth:bowl:{round(float(f) * 2, 1)}"
    for x in p.get("extras", {}).values():
        x["sing"] = [[m + 12 if m < 48 else m, *r] for m, *r in x["sing"]]


for p in P:
    if p["slug"] in LIGHTER:
        lighten(p)
    lush(p)
    waves(p)
    v = VARY.get(p["slug"])
    if v:
        v = dict(v)
        tones = v.pop("tones", None)
        base = p["arp"] or soft_arp(v["patch"], v["bpm"], [], div=2)
        base.update(v)
        if tones:
            base["tones"] = tones(p["chords"])
        n = len(base["tones"])
        if "steps" in v and v["steps"] != "random":
            base["steps"] = [[x if x is None else x % n for x in pat] for pat in base["steps"]]
        p["arp"] = base


for p in P:
    for k in ("body", "halo"):
        if not _s.patch_path(p["instruments"][k]).exists():
            print("missing patch", p["slug"], p["instruments"][k]); bad += 1
    errs = program.validate(p, textures)
    if errs:
        print(p["slug"], errs); bad += 1
    print(p["slug"], [c["notes"] for c in p["chords"]], p["air"].get("tones"))
    (OUT / f"{p['slug']}.json").write_text(json.dumps(p, indent=2) + "\n")
print("errors:", bad)
