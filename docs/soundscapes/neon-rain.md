# Neon rain

Plucks on a 7-cycle with a soft shaker, rain falling on a quiet city street, and a breathy high voice with long echoes. It's for late-evening focus.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Entertainment level | Preset |
|---|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) + [environment and voices](../concepts/environments-and-voices.md) | 84 BPM | 7 (sparkle 14) | no | 10 min | −15 LUFS | 5 (target) | `neon_rain` |

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| environment | city at 0.6× busy mixed with rain | −23 dB rms |
| anchor (sub) | slot 0, answer on 4 | sine sub |
| interlock (plucks) | chord on 2, roots on 3 and 5, fifth on 6 | dark saw pluck, ~0.16 s |
| percussion | a very soft shaker |  |
| voice | solo soprano, phrases of 4, 2 and 6 cycles, every 2nd window, breathy | −29 dB rms, room 0.93, 55% wet |

## Harmony

Four windows of 8 cycles. Minor 9ths throughout: smooth, nocturnal.

## Movement and transitions

The [theme form](../concepts/environments-and-voices.md#theme-form): the place alone first, then the
music grows in it, thins at the middle so the place comes forward, and hands back to the place at the end.
The filter breathes slowly underneath.

## Render

```sh
.venv/bin/python scripts/hypno.py neon_rain
```
