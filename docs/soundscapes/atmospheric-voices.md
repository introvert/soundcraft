# Atmospheric voices

A slow choir held in a vast reverb over wind, with the interlock barely there underneath. It's for meditation and winding down.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 64 BPM | 7 (sparkle 14) | no | 12 min | −17 LUFS | 2 (target) | `atmospheric_voices` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | wind gusts with a faint drifting whistle | −34 dB rms, background only |
| voice | a choir: 3 chord tones × 3 singers per window, vowels cycling a/o/u/o, slow 1.2 s attack | −23 dB rms: the main layer; room 0.97, 70% wet |
| anchor (sub) | slot 0 only | very long ring |
| interlock (swells) | chord on 2, fifth on 5 | soft saw swells |
| sparkle, bed | 1 bell per 14 steps |  |

## Harmony

Four windows of 8 cycles. Natural minor moving to its major neighbours: open, slightly melancholic.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py atmospheric_voices
```
