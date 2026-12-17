# Seven orbit

The interlock on a 7-step cycle at 72 BPM: a slow, glassy pattern that takes 7 bars to come back
round to the bar line. It's for spacious focus, reading, and visuals.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 72 BPM | 7 (sparkle 14) | no | 10 min | −16 LUFS | `slow_orbit` |

## Character

Weightless and slightly disorienting in a pleasant way. A 7-step loop is just long enough that the
ear stops counting and starts floating. The major-leaning harmony makes it brighter and more open
than the 5-cycle types.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (sub) | slot 0, a soft answer on slot 4 | sine sub with a long ring (~0.7 s) |
| interlock (mallets) | chord on slot 2, root on 5, fifth on 6 | struck bar, ~0.7 s ring, echoes at 7 and 4 steps |
| sparkle | 2 bells per 14 steps | FM bell, ~0.4 s, echoes at 7 and 14 steps |
| bed | held | dark detuned saws at −27 dB rms, wobble over 16 bars |

## Harmony

Four windows of 56 steps (8 cycles of 7, about 12 s each): a minor home chord with an added 9th, then
three major-colour neighbours that share at least two tones with it.

## Movement and transitions

- A breath between about 25% and 60% open over 16 bars.
- 8-bar fade in and out; the sparkle line enters after 12 bars.
- The echo times are on the 7-cycle, so each strike multiplies into the same odd meter rather than
  smearing it.

## Render

```sh
.venv/bin/python scripts/hypno.py slow_orbit
```
