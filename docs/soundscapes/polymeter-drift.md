# Polymeter drift

The techno piece with its floor removed: no kick, hats or rumble, so the 5-step interlock floats on
its own. It's for focus when beats are too much but the forward motion is wanted.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 136 BPM | 5 (sparkle 10) | no | 7–8 min | −14 LUFS | `dream_cycle_nobeats` |

## Character

Quick and shimmering but weightless. With no kick to measure against, the bar disappears, and the
anchor's slot 0 becomes the downbeat the ear follows. The polymeter now drifts against an implied
pulse rather than a played one.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (bass) | as in the techno type | as in the techno type, no ducking |
| interlock (stabs) | as in the techno type | slightly longer tail (−6 dB ≈ 60 ms) and more echo and room |
| sparkle | 3 hits per 10 steps, almost throughout | glassy FM blip |
| bed | held, louder | dark detuned saws at −30 dB rms: it fills where the kick was |

## Harmony

As in the techno type: four windows of 40 steps.

## Movement and transitions

The same build, slam and re-rise filter map as the techno type. Without the hats coming and going,
the filter is the only structural move, so each build is heard more clearly.

## Render

```sh
.venv/bin/python scripts/hypno.py dream_cycle_nobeats
.venv/bin/python scripts/hypno.py dream_cycle --no-beats        # any preset can drop its beats
```
