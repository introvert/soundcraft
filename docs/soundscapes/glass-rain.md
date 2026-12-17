# Glass rain

High mallets only, falling in sevens at a quick tempo, with no bass at all: light, airy and
weightless. It's for creative work and daydreaming.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 108 BPM | 7 (sparkle 14) | no | 10 min | −17 LUFS | `glass_rain` |

## Character

Like rain on glass: many small, bright, irregular-sounding strikes that are in fact a strict
7-cycle. With no anchor, the interlock voice carries the cycle itself (4 of 7 slots), and the
bed is the only low end.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor | none | |
| interlock (mallets) | chord on 1, root on 3 and 6, fifth on 4 | struck bar, high register, ~0.25 s ring, long echoes |
| sparkle | 3 bells per 14 steps | FM bell, ~0.18 s |
| bed + air | held | detuned saws at −28 dB rms; air |

## Harmony

Four windows of 56 steps, major and pentatonic colours with no half steps, so the strikes can
overlap in echo without clashing.

## Movement and transitions

A brighter breath, about 40% to 80% open over 12 bars, and the standard beatless form.

## Render

```sh
.venv/bin/python scripts/hypno.py glass_rain
```
