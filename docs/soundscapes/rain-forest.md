# Rain forest

Soft mallets on a 7-cycle under steady rain, with far birds, peeping frogs, distant thunder and, now and then, a distant choir. It's for calm reading and relaxing.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 76 BPM | 7 (sparkle 14) | no | 12 min | −17 LUFS | 3 (target) | `rain_forest` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | rain bed and droplets, sparse birds, peepers, a thunder roll every 1–3 minutes | −22 dB rms |
| anchor (sub) | slot 0, answer on 4 | long sine ring |
| interlock (mallets) | chord on 2, root on 5, fifth on 6 | struck bar, ~0.6 s |
| voice | a 3-voice choir on 'u'/'o', every 4th window, far back | −36 dB rms, room 0.95, 60% wet |
| sparkle, bed, air | 1 bell per 14 steps; held bed |  |

## Harmony

Four windows of 8 cycles. Minor with added 9ths and a raised 4th: soft and slightly unresolved.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py rain_forest
```
