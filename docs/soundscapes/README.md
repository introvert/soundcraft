# Soundscape types

One file per type of soundscape. Each describes the idea and how it behaves (tempo, cycles, layers,
movement), not its notes. The notes live in the renderer preset, so a type can be re-voiced in any
key without the description changing.

| Type | Concept | Beats | Tempo | Mood | Preset |
|---|---|---|---|---|---|
| [Hypnotic polymeter techno](hypnotic-polymeter-techno.md) | [polymeter interlock](../concepts/polymeter-interlock.md), *C* = 5 | yes | 136 | driving, hypnotic | `dream_cycle` |
| [Polymeter drift](polymeter-drift.md) | polymeter interlock, *C* = 5 | no | 136 | the techno idea floating, no floor | `dream_cycle_nobeats` |
| [Mallet pulse](mallet-pulse.md) | polymeter interlock, *C* = 5 | no | 84 | calm, watery, meditative | `still_water` |
| [Seven orbit](seven-orbit.md) | polymeter interlock, *C* = 7 | no | 72 | glassy, weightless | `slow_orbit` |
| [Breathing fifths](breathing-fifths.md) | polymeter interlock, *C* = 5, no anchor | no | 60 | still, open, for sleep and breathwork | `breathing_fifths` |
| [Tide pool](tide-pool.md) | polymeter interlock, *C* = 5 | no | 96 | bright, gentle, awake | `tide_pool` |
| [Night loom](night-loom.md) | polymeter interlock, *C* = 7 | no | 90 | dark, close, quietly insistent | `night_loom` |
| [Glass rain](glass-rain.md) | polymeter interlock, *C* = 7, no anchor | no | 108 | light, airy, creative | `glass_rain` |
| [Deep current](deep-current.md) | polymeter interlock, *C* = 5 | no | 70 | dark, warm, for sleep | `deep_current` |
| [Jungle](jungle.md) | interlock + jungle + percussion | no | 100 | lively, living | `jungle` |
| [Rain forest](rain-forest.md) | interlock + rain, birds, thunder + far choir | no | 76 | calm, sheltered | `rain_forest` |
| [City chaos](city-chaos.md) | interlock + busy street + soft solo voice | no | 112 | energetic, urban | `city_chaos` |
| [Atmospheric voices](atmospheric-voices.md) | choir in a vast reverb + wind | no | 64 | spacious, meditative | `atmospheric_voices` |
| [Neon rain](neon-rain.md) | interlock + rainy city + breathy voice | no | 84 | nocturnal, smooth | `neon_rain` |
| [Night whispers](night-whispers.md) | night chorus + whispered vowels | no | 66 | hushed, for sleep onset | `night_whispers` |

Each type has a target [entertainment level](../concepts/entertainment-level.md); measured levels are listed there. Check how a render came out with `.venv/bin/python scripts/evaluate_tracks.py` (add `--fun` for the entertainment level) (see [the concept's checks](../concepts/polymeter-interlock.md#checking-a-render)).

Render any of them with `.venv/bin/python scripts/hypno.py <preset>`, or every one with `--all`
(presets are defined in `scripts/presets.py`).
Output goes to `tracks/<preset>/`: `mix.wav`, `stems/*.wav` and `sequence.json` (the resolved
recipe). Audio is not committed.

The ten app themes (Tibetan Bowls, Deep Ocean, …) are built by a different pipeline, compose, in the
soundfocus-app repo; see [HANDOVER.md](../../HANDOVER.md).

## Template

```markdown
# <Type name>

<One sentence: what it is and what it's for.>

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|

## Character
<What a listener hears and feels; where it fits (focus, sleep, energy).>

## Layers
| Role | Behaviour | Sound |

## Harmony
<How many chords, how often they change, what kind of intervals: no note names.>

## Movement and transitions
<The macro shape, what enters and leaves and when, how it starts and ends.>

## Render
<The command, and the knobs worth turning.>
```
