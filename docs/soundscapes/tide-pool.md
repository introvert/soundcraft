# Tide pool

Bright, quick mallets looping in fives over light sub pulses: sunlight on shallow water. It's for
gentle, awake focus: the most daytime of the beatless types.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 96 BPM | 5 (sparkle 10) | no | 10 min | −16 LUFS | `tide_pool` |

## Character

Sparkling and open. Major-seventh and ninth colours, short mallet rings and a full four-slot
interlock make it the busiest beatless type, but it stays soft: nothing is louder than a bell.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (sub) | slot 0, soft answer on slot 3 | sine sub, ~0.45 s ring |
| interlock (mallets) | chord on 1, root on 2 (every 2nd cycle) and 3, fifth on 4; accents rotate every 3 hits | struck bar, ~0.35 s ring |
| sparkle | 3 bells per 10 steps | FM bell, ~0.25 s |
| bed + air | held | detuned saws at −27 dB rms; breathing high air |

## Harmony

Four windows of 40 steps, all major-leaning with shared upper tones: home chord with a raised-4th
colour, and three neighbours a third and a fifth away.

## Movement and transitions

Breath between about 35% and 70% open over 16 bars. The layers follow the [standard beatless form](../concepts/polymeter-interlock.md#form-without-beats).

## Render

```sh
.venv/bin/python scripts/hypno.py tide_pool
```
