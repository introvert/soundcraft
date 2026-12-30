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
    """Spread voicing: bass (36–47), its fifth, chord tones placed 52–67 ascending."""
    root_pc = bass_pc if root_pc is None else root_pc
    bass = 36 + (bass_pc % 12)
    if bass > 45:
        bass -= 12
    notes = [bass, bass + 7] if bass_pc == root_pc else [bass, 36 + root_pc % 12 + 12]
    pcs = [(root_pc + i) % 12 for i in iv]
    last = max(notes[-1] + 1, 52) - 1
    for pc in pcs[1:] if bass_pc == root_pc else pcs:
        n = last + 1
        while n % 12 != pc:
            n += 1
        if n > 69:
            continue
        notes.append(n)
        last = n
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
    "honey_light": [chord(Fp, MAJ9, [67, 69]), chord(Bb, LYD, [69, 67]), chord(Fp, ADD9, [65, 67]), chord(C, SUS69, [67, 69])],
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
    "easy_breath": [chord(G, SIX9, [66, 67]), chord(G, MAJ9, [67, 69], root_pc=C), chord(G, MAJ9, [69, 66]), chord(G, ADD9, [66, 69], root_pc=D)],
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
         ["clouds", "floating", "soft", "sleep"], D, CH["cloud_drift"], F + "Pad 4", F + "Distant", "fit",
         lp=6500, breath=5, reverb=(6.5, 0.4), sing=[(pick("cloud_drift", 48, 60), 6.0, 30.0, 0.7)],
         events={"bowl": E_("cloud_drift", "bowl", 48, 60, 113, 0.2, 0, 0.05, 0.6)}),
    prog("meadow_breeze", "Meadow Breeze", "nature", "34502A",
         "Open A-major fields, glinting plucks drifting by and a bell now and then on the breeze.",
         ["meadow", "open", "bright", "sparkle"], A, CH["meadow_breeze"], F + "Pad 5", F + "Bright", "fit",
         lp=11000, ahp=2200,
         arp=soft_arp(DIAM, 66, [69, 71, 73, 76, 78, 81], rest=0.3, gate=0.6, gain=0.45, filt=(1200.0, 6000.0, 0.15), echo=(1.5, 0.35, 0.3)),
         events={"bell": E_("meadow_breeze", "bell", 84, 96, 47, 0.12)}),
    prog("golden_hour", "Golden Hour", "calm", "553A20",
         "The long warm light of late afternoon: wide E-flat chords, a lazy electric piano, one low bowl.",
         ["sunset", "warm", "piano", "glow"], Eb, CH["golden_hour"],
         P3 + "Jacky Ligon/Pads/Open Spaces", F + "Ghost Pad", P3 + "Cybersoda/Pads/Sparkle Mountain",
         lp=10000, ahp=1800, reverb=(5.0, 0.36),
         arp=soft_arp(SUIT, 66, [63, 67, 70, 72, 74, 75]),
         events={"bowl": E_("golden_hour", "bowl", 48, 60, 79, 0.26)}),
    prog("gentle_tide", "Gentle Tide", "sleep", "1E3A4A",
         "Soft C-major swells rolling in and out, with a bowl's hum rising under each wave.",
         ["ocean", "swells", "soft", "sleep"], C, CH["gentle_tide"], F + "MKS-70 Warm Pad", F + "Ghost Pad", "fit",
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
         ["fresh", "plucks", "soft", "spring"], E, CH["spring_rain"], F + "Pad 3", F + "Distant", "fit",
         lp=9000, reverb=(4.5, 0.34),
         arp=soft_arp(LIGHT, 56, [64, 66, 68, 71, 73, 76], rest=0.12, gate=0.9, filt=(700.0, 3000.0, 0.2), echo=(1.0, 0.3, 0.25)),
         events={"drop_a": E_("spring_rain", "bell", 84, 96, 37, 0.1), "drop_b": E_("spring_rain", "bell", 84, 100, 61, 0.09, 1)}),
    prog("silk_sky", "Silk Sky", "explore", "26385A",
         "Lydian shimmer in D: sparkling plucks wheeling high and bells ringing out across an open sky.",
         ["lydian", "shimmer", "sky", "wonder"], D, CH["silk_sky"],
         P3 + "Cybersoda/Pads/Space Station", P3 + "Jacky Ligon/Pads/Open Spaces", F + "Ghost Pad",
         lp=12000, ahp=2200, reverb=(6.0, 0.38),
         arp=soft_arp(DIAM, 64, [69, 71, 73, 74, 76, 80], rest=0.3, gate=0.6, gain=0.5, filt=(1500.0, 8000.0, 0.15), echo=(1.5, 0.3, 0.28)),
         events={"bell_a": E_("silk_sky", "bell", 84, 96, 41, 0.11), "bell_b": E_("silk_sky", "bell", 84, 100, 83, 0.1, 1)}),
    prog("warm_blanket", "Warm Blanket", "sleep", "3A2A24",
         "A low, soft F pedal under slowly changing chords and a humming bowl, wrapped and safe.",
         ["sleep", "warm", "cosy", "low"], Fp, CH["warm_blanket"], F + "MKS-70 Warm Pad", F + "Ghost Pad", "fit",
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
         ["garden", "bright", "playful", "plucks"], C, CH["sunlit_garden"], F + "Pad 3", F + "Bright", "fit",
         lp=11000, ahp=2200,
         arp=soft_arp(DIAM, 72, [72, 74, 76, 79, 81, 84], rest=0.25, gate=0.55, gain=0.45, filt=(1500.0, 7000.0, 0.15), echo=(0.75, 0.3, 0.25)),
         events={"bell_a": E_("sunlit_garden", "bell", 84, 96, 43, 0.11), "bell_b": E_("sunlit_garden", "bell", 84, 100, 67, 0.1, 1)}),
    prog("cotton_dreams", "Cotton Dreams", "sleep", "30284A",
         "Feather-soft E-flat pads under a planetarium sky, a bowl humming low, drifting toward sleep.",
         ["dreamy", "soft", "sleep", "night"], Eb, CH["cotton_dreams"], P3 + "Cybersoda/Pads/Utopia ", F + "Distant",
         P3 + "Jacky Ligon/Pads/Planetarium", lp=6500, breath=5, reverb=(7.0, 0.42),
         sing=[(pick("cotton_dreams", 48, 60), 5.0, 30.0, 0.65)]),
    prog("easy_breath", "Easy Breath", "meditate", "2C4440",
         "G major over a steady pedal, low bowls marking slow breaths in and out.",
         ["breath", "bowls", "calm", "open"], G, CH["easy_breath"], F + "Super", F + "Ghost Pad", "fit",
         lp=8000, breath=6, reverb=(5.5, 0.38), drone=0.5, sing=[(pick("easy_breath", 55, 67), 2.0, 22.0, 0.7)],
         events={"bowl_low": E_("easy_breath", "bowl", 43, 55, 61, 0.34, 0, 0.03), "bowl_mid": E_("easy_breath", "bowl", 50, 62, 89, 0.26, 0, 0.08)}),
    prog("bright_horizon", "Bright Horizon", "focus", "1E3E58",
         "Clear D-major chords, a gently rolling pluck pattern and a bell on the horizon: uplifting, never busy.",
         ["bright", "clear", "focus", "uplifting"], D, CH["bright_horizon"], F + "Pad 5", F + "Super", "fit",
         lp=11000, reverb=(4.0, 0.3),
         arp=soft_arp(DIAM, 76, [69, 71, 73, 74, 76, 78], div=2, rest=0.2, gate=0.6, gain=0.5, filt=(1200.0, 6000.0, 0.15), echo=(1.5, 0.35, 0.3)),
         events={"bell": E_("bright_horizon", "bell", 84, 96, 61, 0.12)}),
]

textures = set(texture_synth.PRESETS)
bad = 0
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
