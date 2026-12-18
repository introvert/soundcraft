# Jungle

Marimba-like mallets and log drums looping in fives inside a dense, living jungle: insects, a cast of birds (whistles, trills, whoops), frogs and humid air. It's for lively focus and creative work.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 100 BPM | 5 (sparkle 10) | no | 10 min | −14 LUFS | 6 (target) | `jungle` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | jungle scene from the start: cicada swells, crickets, 10 bird individuals, croaking frogs, humid air | −22 dB rms: the loudest layer |
| anchor (sub) | slot 0, answer on slot 3 | sine sub, ~0.4 s ring |
| interlock (mallets) | chord on 1, root on 2 (every 2nd cycle) and 3, fifth on 4; 3-step accents | struck bar, ~0.3 s ring |
| percussion | shaker on the 16-step grid; log drums on slots 0, 2, 3, 4 (root and fifth) | soft, the pulse of the piece |
| sparkle, bed, air | 2 bells per 10 steps; held bed | as in the other types |

## Harmony

Four windows of 8 cycles. Major pentatonic colours: no half steps, so mallets, birds and insects never clash.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py jungle
```
