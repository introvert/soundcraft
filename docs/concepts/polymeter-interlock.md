# Polymeter interlock: a generation concept

Melodic voices loop on an odd cycle (5 or 7 sixteenths) over an even 16-step grid. Each voice owns
different slots of that cycle, so they interlock instead of stacking. The piece moves by slowly
turning a few continuous controls (a filter, a breath), never by adding new parts. The listener
keeps hearing a pattern they can almost predict, and that near-predictability is what makes it hypnotic.

The concept came from analysing a hypnotic techno reference
([references/aprs-it-was-just-a-dream.md](../references/aprs-it-was-just-a-dream.md)). It works
with or without beats. Each soundscape built on it is described in [../soundscapes/](../soundscapes/).
The renderer is `scripts/hypno.py`.

## Time: odd cycles against an even grid

| Term | Meaning |
|---|---|
| step | one 16th note; a bar is 16 steps |
| cycle *C* | the length of every melodic loop, in steps; odd and coprime with 16 |
| slot | a position 0 … *C*−1 inside the cycle; slot 0 is the anchor's downbeat |
| realignment | the cycle and the bar start together again every lcm(*C*, 16) steps |
| window | the span one harmony lasts: a multiple of *C*, so chord changes fall off the bar line |

| *C* | Realigns with the bar | Feel |
|---|---|---|
| 3 | every 48 steps (3 bars) | too short: heard as a plain triplet feel |
| **5** | every 80 steps (5 bars) | the sweet spot: one cycle is easy to hold, and the drift against the bar is obvious |
| **7** | every 112 steps (7 bars) | slower and floatier; the downbeat is harder to find |
| 9, 11 | 9 and 11 bars | the loop stops being heard as a loop |

Keep one *C* for every melodic voice. A second voice on a multiple (2*C*) is fine. Mixing
unrelated cycles (5 and 7 together) turns hypnosis into clutter.

## Layers and their roles

| Role | Cycle | Slots | Job | Sound |
|---|---|---|---|---|
| pulse (optional) | 4 (the beat) | every beat; hats on 8ths | the grid the cycles drift against | short punchy kick; flat bright hats, only in sections |
| rumble (with pulse) | follows the kick | constant | a sub floor that breathes with the kick | the kick through a long dark reverb, low-passed, ducked by the kick |
| anchor | *C* | slot 0 (+1), and one later slot | marks where the cycle starts | round, mono, short or ringing |
| interlock | *C* | the slots the anchor leaves free; strongest right after the anchor | the pattern you follow | short stabs, chord or single notes, almost all side signal (very wide) |
| sparkle | 2*C* | 1–3 hits | a slower glint above everything | glassy blip or bell, high, delayed |
| bed | none | held | warmth under the gaps | dark detuned saws or open fifths, very soft, slow filter wobble |

## Slot design rules

1. **The anchor takes slot 0.** It may repeat on slot 1 and answer on one later slot (for example 3 of 5).
2. **The interlock rests where the anchor lands**, and hits hardest on the slot right after it.
   Hearing the two voices take turns is the core of the effect.
3. **Fill at most about 80% of the slots per voice.** Across all voices, aim for at most about one
   onset per step with beats, and about 0.3–0.5 without.
4. **Vary deterministically, on multiples of *C*.** For example, a slot plays only every 2nd or 4th
   cycle, or a low ghost note replaces slot 1 every 4*C*. Random variation hides the period. In the
   reference analysis, random fills made the 5-cycle undetectable while periodic ones kept it.
5. **Every note is short** (about one step plus a tail). Sustain comes from echo and reverb, not
   from long notes.
6. **Echo times sit on the cycle.** Use delays of 3 and 5 steps for *C* = 5, or 7 and 4 for *C* = 7,
   with different left and right times. The echoes then reinforce the polymeter instead of blurring it.

## Harmony

- A window lasts 8*C* steps (40 for *C* = 5, which is 2.5 bars). Harmony changes therefore fall between bar lines.
- Use 2–4 chords that share tones. Mostly alternate a home chord with one neighbour. Use open
  voicings and fifths, and avoid busy 3rds in the low register.
- Every voice takes its notes from the current window by role (anchor: root and one upper tone;
  interlock: chord, root and fifth; sparkle: two colour tones). One change of window moves
  everything at once and consistently.
- Without beats, prefer slower harmony (window 8*C* at a slower tempo) and more open intervals.

## Movement and transitions

One macro control (0–1) is the arrangement. It drives a low-pass on the music bus and the stabs'
filter cutoff.

| Shape | Use | How it moves |
|---|---|---|
| build | with beats | a slow rise over about 100 bars to nearly open |
| slam | the climax | drop instantly to nearly closed at the top of a build, then re-rise |
| breath | without beats | a cosine between a low and a high value over 10–20 bars, endlessly |
| fade | start and end | 8 bars in, 8 bars out |

Transition rules:

- **Change one dimension at a time:** filter, a layer entering, or harmony. Never two at once.
- **Layers enter and leave with fades.** Hats fade over 4 bars; the sparkle line enters once the
  first build is under way.
- **Harmony changes only at window boundaries.** The voices change with it; nothing else moves at
  that moment.
- **Put big events on a realignment** (every 5 bars for *C* = 5), so the ear gets a downbeat to land
  on. The beatless form does this; the techno build map still uses fixed bar positions.
- **Levels stay flat.** The reference's stem levels move by about ±1 dB; brightness carries the form.

## Form without beats

A breathing filter alone leaves a beatless piece in one state for ten minutes. Measured on the first
renders, level varied by 0.1 dB and brightness by under 20% from minute to minute. So beatless pieces
also follow a layer form. Each boundary is snapped to a realignment and crossfaded over one, so
changes land on a shared downbeat and only one thing changes at a time:

| Position | Change |
|---|---|
| start | bed and anchor (with half the air) |
| ~7% | the interlock arrives |
| ~18% | sparkle and full air |
| ~50% | thinning: the interlock drops to about half level and the sparkle leaves |
| ~64% | everything back |
| ~86% | the sparkle leaves |
| ~93% | the anchor leaves; only the interlock and bed fade out |

Two more details keep long beatless pieces alive:

- **An accent cycle of 3 on the interlock** (strong, weak, medium). It is a third period against *C*
  and 16, so the same slot comes back with a different weight for 3 cycles.
- **Air:** band-passed noise (4.5–13 kHz) very low in the mix, opening and closing with the breath.
  It gives the top octave something to do when every voice is dark.

## Checking a render

`scripts/evaluate_tracks.py` measures every render the same way:

| Measure | What it says | Healthy |
|---|---|---|
| cycle autocorrelation at *C* / 2*C* | whether the odd cycle is audible in the onsets | ≥ 0.3; under ~0.15 the pattern has blurred away |
| at 4 / 16 | whether a 4/4 feel has crept in | low without beats |
| onsets per step | density | ~0.2–0.3 without beats |
| brightness and level spread per minute | whether the piece moves | brightness ≥ 0.2, level ≥ 1 dB |
| bands, width, LUFS, peak | balance and headroom | no band dead; peak under −1 dBFS |

## Parameters

| Parameter | With beats | Without beats |
|---|---|---|
| tempo | 128–138 BPM | 60–90 BPM |
| cycle *C* | 5 | 5 or 7 |
| harmony window | 8*C* | 8*C* |
| stab decay to −6 dB | about 40–80 ms | 0.3–1.3 s (mallet or soft voice) |
| echo feedback / reverb wet | 0.3 / 0.3 | 0.35–0.45 / 0.45–0.6, rooms near 0.95 |
| macro | builds and slams | breath, 10–20 bars |
| bed level (rms) | −36 dB, barely there | −24 to −30 dB |
| mix loudness | −11.4 LUFS (as the reference) | −14 to −17 LUFS |

## Making a new soundscape from it

1. Pick a pulse (yes or no), a tempo and *C*.
2. Assign slots: anchor first, then the interlock voice in the gaps, then the sparkle on 2*C*.
3. Choose 2–4 shared-tone chords and a window of 8*C*.
4. Pick voices (saw stab, mallet, soft swell, bell) and set the space (delay on the cycle, room).
5. Pick the macro shape (builds or breath) and the layer entry points.
6. Add it as a preset in `VARIATIONS` in `scripts/presets.py`, render, and describe it in
   `docs/soundscapes/` from [the template](../soundscapes/README.md).
