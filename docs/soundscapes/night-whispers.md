# Night whispers

Crickets and frogs at night, whispered vowels drifting in a big space, mallets far below. It's for sleep onset and quiet nights.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 66 BPM | 5 (sparkle 10) | no | 12 min | −18 LUFS | 2 (target) | `night_whispers` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | night: crickets, frogs, a little wind | −31 dB rms |
| voice | whispered phrases (breath shaped into u/o/a vowels) every 2nd window | −33 dB rms, room 0.96, 65% wet |
| anchor (sub) | slot 0 only | long ring |
| interlock (mallets) | chord on 1, fifth on 4 | struck bar, ~0.7 s |
| sparkle, bed, air | 1 bell per 10 steps |  |

## Harmony

Four windows of 8 cycles. Minor with an added 9th and its major-7th neighbour: hushed.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py night_whispers
```
