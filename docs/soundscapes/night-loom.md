# Night loom

Dark muted plucks weaving in sevens over a sub that answers twice per cycle, with a shadowy
half-step colour. It's for late-night focus and thinking.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 90 BPM | 7 (sparkle 14) | no | 10 min | −15 LUFS | `night_loom` |

## Character

Close, low-lit and quietly insistent: the most rhythmic beatless type. The 7-cycle and a strong
anchor (two hits plus an answer) give a pulse without any drums. The filter stays mostly closed, so
the plucks sound felted.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| anchor (sub) | slots 0 and 1, an answer on 4 | sine sub, ~0.35 s |
| interlock (plucks) | chord on 2, root on 3 (every 2nd cycle) and 5, fifth on 6 | dark saw pluck, low cutoff, ~0.14 s decay, echoes on 7 and 4 |
| sparkle | 2 blips per 14 steps | short FM blip |
| bed + air | held | dark saws at −30 dB rms; air |

## Harmony

Four windows of 56 steps. A minor home chord, then neighbours that keep a half step against it
(the phrygian shadow), so the colour stays unresolved.

## Movement and transitions

A low breath, about 15% to 50% open over 14 bars, and the standard beatless form.

## Render

```sh
.venv/bin/python scripts/hypno.py night_loom
```
