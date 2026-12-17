# Breathing fifths

The most still of the types: open-fifth swells on a slow 5-cycle with no bass line, under a deep
bed, rising and falling like breath. It's for sleep, breathwork and meditation.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 60 BPM | 5 (sparkle 20) | no | 12 min | −17 LUFS | `breathing_fifths` |

## Character

Barely a pattern: two soft swells per 5-step cycle (one a second at 60 BPM), always open fifths, so
there is no major or minor pull. The odd cycle stops the swells from settling into a march. It's the
interlock reduced to its slowest form.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor | none: the bed holds the low end | |
| interlock (swells) | open-fifth chord on slot 1, a lighter fifth on slot 4 | dark saws with a soft attack (~25 ms) and a 1.1 s fade: a pad struck like a stab |
| sparkle | one bell every 20 steps | FM bell, ~0.6 s, long echoes |
| bed | held, the main body | low open-fifth drone at −24 dB rms, wobble over 10 bars |

## Harmony

Four windows of 40 steps (10 s each), each an open fifth (root, fifth, upper root or 9th) moving by
thirds and fourths. With no thirds anywhere, the changes are felt as shifts of colour, not as chord changes.

## Movement and transitions

- A breath between about 20% and 50% open over 10 bars (about 40 s): slow enough to breathe along with.
- 8-bar fade in and out; one bell line enters after 10 bars.
- Nothing ever drops out: stillness, not drama.

## Render

```sh
.venv/bin/python scripts/hypno.py breathing_fifths
.venv/bin/python scripts/hypno.py breathing_fifths --minutes 30 --pads-db -22
```
