# Hypnotic polymeter techno

A rolling four-on-the-floor track where bass and chord stabs loop in fives against the kick's fours,
and a slow filter carries the whole form. It's for energy and deep focus, and it's the reference the
other types are derived from.

| Concept | Tempo | Cycle | Beats | Length | Loudness | Preset |
|---|---|---|---|---|---|---|
| [polymeter interlock](../concepts/polymeter-interlock.md) | 136 BPM | 5 (sparkle 10) | yes | 7–8 min | −11.4 LUFS | `dream_cycle` |

## Character

Dark, steady and tunnel-like. Nothing new arrives for minutes, yet the groove never sounds the same
twice, because the melodic loop lands on a different part of the bar each time. Brightness rises
over the first third, is slammed shut, and rises twice more.

## Layers

| Role | Behaviour | Sound |
|---|---|---|
| kick | every beat, the whole track except the last 2 bars | 45 Hz body, fast pitch drop, asymmetric saturation (strong 3rd–5th harmonics), −6 dB in ~45 ms |
| rumble | constant, ducked by every kick | the kick through a long dark reverb, low-passed under ~110 Hz |
| hats | 8ths, off-beat strongest, ghost 16ths growing with the build; in three sections with 4-bar fades | flat noise from 2 to 11 kHz, 15–30 ms decay, panned apart |
| anchor (bass) | slots 0, 1, 3 every cycle; slot 4 every 2nd cycle; slot 2 every 4th; a low ghost every 20 steps | round sine mid-bass, mono, ~140 ms to −6 dB |
| interlock (stabs) | chord on slot 1, root on 2 (every 2nd cycle) and 3, fifth on 4; rests on slot 0 | detuned saw and pulse, fast filter envelope, very wide (side ≈ mid) |
| sparkle | 3 hits per 10 steps, in two long sections | glassy FM blip, echoed 5/10 steps |
| bed | held | dark detuned saws, barely audible (−36 dB rms) |

## Harmony

Four windows of 40 steps (2.5 bars): home minor chord, a neighbour a third below, home again, a
neighbour a step below. Chord tones are shared between windows; stabs use three-note open voicings.

## Movement and transitions

- One build over about 100 bars of 250, slammed shut, re-risen to about 60%, then a second full build.
  A smaller swell follows, then it closes out.
- The hats come in after the first ~40 bars and leave at the slam; they return in two shorter
  sections. Each entry and exit is a 4-bar fade.
- The sidechain ducks bass (70%), stabs (40%), sparkle and bed on every kick: the pump is part of the groove.

## Render

```sh
.venv/bin/python scripts/hypno.py dream_cycle
.venv/bin/python scripts/hypno.py dream_cycle --pads-db -30      # more bed
```

Matched to the reference by measurement: patterns, decays, stereo width and band balance within about
2–3 dB ([reference analysis](../references/aprs-it-was-just-a-dream.md)).
