# Deep current

Low soft swells interlocking with a slow sub, in a dark, warm register, for 15 minutes. It's for
sleep and deep rest: the darkest and quietest type.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 70 BPM | 5 (sparkle 20) | no | 15 min | −18 LUFS | `deep_current` |

## Character

Like being under slow-moving water. Everything sits below the middle of the piano; the swells
have a slow attack and a long fade, so the 5-cycle is felt as gentle pressure rather than heard as
a pattern.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (sub) | slot 0, soft answer on 3 | sine sub, ~0.9 s ring, low-passed near 180 Hz |
| interlock (swells) | chord on 1, root on 3, fifth on 4 | dark saws, ~80 ms attack, ~0.9 s fade |
| sparkle | 2 soft bells per 20 steps | FM bell, ~0.5 s, very wet |
| bed + air | held, the main body | low drone at −25 dB rms; a little air |

## Harmony

Four windows of 40 steps in a dorian colour (minor with a bright 6th), voiced low and close.

## Movement and transitions

A deep breath, about 15% to 45% open over 12 bars, and the standard beatless form.

## Render

```sh
.venv/bin/python scripts/hypno.py deep_current
.venv/bin/python scripts/hypno.py deep_current --minutes 45
```
