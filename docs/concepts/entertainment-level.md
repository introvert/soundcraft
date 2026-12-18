# Entertainment level

How much a soundscape holds attention, on a 0–10 scale. Low levels let the mind go (sleep,
meditation); high levels pull it along (energy, entertainment). Every preset declares the level it
aims for (`"energy"`), and `scripts/evaluate_tracks.py --fun` measures what a render actually
reaches.

| Level | Use | Sounds like |
|---|---|---|
| 0–2 | sleep | slow swells, no pulse, almost no events, quiet (−17 to −18 LUFS) |
| 2–4 | meditate / relax | a gentle pattern, a few events a second, slow breathing filter |
| 4–6 | focus / background | a clear interlock or a living place, steady but not demanding |
| 6–8 | engaged / active | many events, a felt pulse (shaker, plucks), voices, a busy scene |
| 8–10 | entertainment / energy | a beat, builds and drops, loud and full |

## How it's measured

Six parts, each scored 0–1 from the mix, then weighted:

| Part | Weight | Measures | 0 → 1 |
|---|---|---|---|
| events | 25% | onsets per second (picked from spectral flux) | 0.5 → 6 per second |
| events | 25% | audible events per second: onsets found in each clean stem (so nothing masks them), weighted by how loud that stem is in the mix; continuous beds (pads, air, rumble) don't count | 0.5 → 8 per second |
| pulse | 20% | a steady beat: how far the onset autocorrelation at 1 beat or 1 bar *peaks* above the lags next to it, discounted when there are under 2 events a second | 0.05 → 0.4 |
| surprise | 15% | how unevenly events come (variation of per-second activity) | 0.15 → 0.75 |
| loudness | 15% | integrated LUFS | −20 → −10 |
| fullness | 15% | how many of 5 bands are within 22 dB of the loudest | 0 → 5 |
| movement | 10% | change over the piece: level spread per 30 s and brightness spread per minute | none → 2.5 dB and 40% |

It's a heuristic, tuned so that the presets rank the way they sound. Use it to compare renders
and to catch a preset that drifts away from its intent, not as an absolute truth.

## Knobs that move it

| Raise it | Lower it |
|---|---|
| more interlock slots, shorter cycles, faster tempo | fewer slots, *C* = 7, slower tempo |
| percussion: shaker, log drums, then a kick | no pulse layer |
| rare events in the environment: horns, birds, thunder | steady textures only: rain hiss, wind |
| a solo voice with phrases | a held choir, or whispers |
| builds and slams in the filter | a slow breath |
| louder target (−11 to −14 LUFS) | quieter target (−17 to −18 LUFS) |

Voices and themes are the most efficient way to raise interest without raising fatigue. A soft voice
or a bird adds a lot of attention for very little energy.

## Measured levels

`.venv/bin/python scripts/evaluate_tracks.py --fun`, on the current renders:

| Soundscape | Target | Measured | Note |
|---|---|---|---|
| hypnotic polymeter techno (`dream_cycle`) | 8 | 8.5 | |
| city chaos | 7 | 7.4 | |
| jungle | 6 | 5.5 | the jungle bed masks part of the percussion |
| neon rain | 5 | 5.7 | |
| polymeter drift (`dream_cycle_nobeats`) | 5 | 5.4 | |
| night loom | 4 | 4.1 | |
| glass rain | 4 | 3.5 | |
| tide pool | 4 | 3.3 | soft mallet attacks count as fewer events |
| night whispers | 2 | 4.0 | **misses**: the theme form's big changes and the mallets keep it at focus level |
| still water, rain forest | 3 | 3.2 | |
| atmospheric voices | 2 | 3.2 | the choir's form changes read as movement |
| seven orbit (`slow_orbit`) | 3 | 2.7 | |
| deep current | 1 | 2.4 | |
| breathing fifths | 1 | 2.1 | |

Nothing scores below about 2: the scale's floor is set by the bed and the form, which every track
has. A true 0–1 would need a single drone with no form at all.

## How the measure was calibrated

- Stem onset counts were checked against the renderer's own note logs: bass within about 0.1–0.4
  notes per second of what was played, stabs within about 10% for hard attacks (slow swells count less, as heard).
- Low stems use a long analysis window. With a short one, the phase of a 40–80 Hz note faked onsets
  (one track showed 6.4 bass events a second for 0.6 notes played).
- Pulse is a peak against neighbouring lags. Plain autocorrelation rated slow choirs as rhythmic,
  because swells correlate with themselves at every short lag.

