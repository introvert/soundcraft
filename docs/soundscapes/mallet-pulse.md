# Mallet pulse

Soft struck tones looping in fives over sub pulses, in a large room, breathing slowly. It's a
meditative take on the interlock, for calm focus and winding down.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 84 BPM | 5 (sparkle 10) | no | 10 min | −16 LUFS | `still_water` |

## Character

Like water dripping into a pool: a sparse, gently irregular pattern that settles the mind rather
than drives it. The 5-against-16 drift is still there, but at 84 BPM each cycle takes about a
second, slow enough to feel as a slow sway.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (sub) | slot 0 full, a soft answer on slot 3 | sine sub with a long ring (~0.6 s), low-passed near 220 Hz |
| interlock (mallets) | chord on slot 1, root on 3, fifth on 4 | struck bar: inharmonic partials, each with its own decay; ~0.5 s ring |
| sparkle | 2 soft bells per 10 steps | FM bell, ~0.3 s, long echoes |
| bed | held, present | dark detuned saws at −26 dB rms, slow filter wobble over 20 bars |

## Harmony

Four windows of 40 steps (about 7 s each): a home minor chord with added colour, and three
neighbours that keep at least two of its tones. Voicings are wide and include 9ths, so the mallets
never sound like a plain triad.

## Movement and transitions

- No builds: a breath. The filter swings between about 30% and 65% open over 20 bars (about a minute),
  continuously.
- 8-bar fade in and out. The sparkle line enters after the first 8 bars and stays.
- Nothing is ducked: the space between strikes is the room's tail.

## Render

```sh
.venv/bin/python scripts/hypno.py still_water
.venv/bin/python scripts/hypno.py still_water --minutes 20
```
