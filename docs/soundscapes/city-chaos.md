# City chaos

Dark plucks and a shaker locked in fives under a busy street (traffic, passing cars, horns, far sirens, clatter, a murmuring crowd) with a soft solo voice floating over it. It's for energy and busy focus.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 112 BPM | 5 (sparkle 10) | no | 10 min | −14 LUFS | 7 (target) | `city_chaos` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | city at 1.8× busy: cars pan across, horns ~every 10 s, a crowd that never says words | −21 dB rms |
| anchor (bass) | slots 0, 1, 3; a low ghost every 20 steps | round, short |
| interlock (plucks) | chord on 1, roots on 2 and 3, fifth on 4 | dark saw pluck, ~0.12 s |
| percussion | shaker only | soft |
| voice | a solo alto phrase of 3 notes every 2nd window, gliding between chord tones, vowels a/o/u | −28 dB rms, room 0.85, 40% wet: drier so it's not lost in traffic |

## Harmony

Four windows of 8 cycles. Minor 9ths and a suspended dominant: urban and slightly tense, never dark enough to feel stressful.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py city_chaos
```
