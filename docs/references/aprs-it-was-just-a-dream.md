# Reference: "It Was Just a Dream" (APRS), 7:14

Source: youtube.com/watch?v=oJ63aeKQSk0, downloaded for analysis only. **No audio from it goes into
anything we ship.** We reproduce the structure, rhythms, timbres and movement with our own notes;
the general idea is written up as [the polymeter interlock concept](../concepts/polymeter-interlock.md),
and the matched track is [hypnotic polymeter techno](../soundscapes/hypnotic-polymeter-techno.md).

The analysis data stays local and is not committed (the repo is public, and the transcriptions are
the track's own notes). To rebuild it, see [analysing a reference](../workflow/analysing-a-reference.md).
Local files, under `reference/oJ63aeKQSk0/`:

| Path | What |
|---|---|
| `source.wav` | the download |
| `htdemucs_ft/source/{drums,bass,other}.wav` | Demucs fine-tuned 4-stem, 4 shifts (the accurate one) |
| `htdemucs_6s/source/*.wav` | Demucs 6-stem (first pass; guitar/piano/vocals were empty) |
| `v2/drums_{kick,perc,hats}.wav` | drum stem split further by NMF |
| `v2/bass.mid`, `v2/other.mid` | Basic Pitch transcriptions |
| `v2/drums_grid.png` | every bar × 16 steps per drum part |
| `v2/bass_roll.png`, `v2/other_roll.png` | piano rolls of 16 busy bars |
| `v2/spectrograms.png` | mix and stems over the whole track |
| `v2/report.json` | all numbers |

Tools: `scripts/analyse_reference.py` (first pass), `scripts/analyse_reference_v2.py` (this one).

> **Corrections to the first pass.** The bass is **D2 / C3**, not F♯1–F1–C2–D2 (the pitch tracker
> was fooled by the rumble and jumped octaves). The synth is **short chord stabs**, not a melodic
> pluck phrase. The low F1/F♯1 energy is the **rumble**, not bass notes.

## Instruments

| Part | What it is (measured) |
|---|---|
| kick | four on the floor, 136 BPM, fundamental 47 Hz, strong 3rd/4th/5th harmonics (141/199/252 Hz: asymmetric saturation), −6 dB in 44 ms |
| rumble | the kick through a long dark reverb: an almost continuous ~45 Hz line in the drum stem, ducked by the kick |
| hats | 8ths, the off-beat strongest; only in three sections (≈1:10–2:55, 3:45–4:10, 4:40–5:15), fading in and out; energy flat from 2.5 to 10 kHz |
| bass | round mid-bass, mono, 1/16 notes (−6 dB in ~140 ms), almost nothing above 150 Hz |
| stabs | short chord stabs: −6 dB in ~78 ms, centroid ~950 Hz, rolloff ~1.85 kHz, **almost all side signal** (side/mid −1.4 dB) |
| high | sparse glassy blips at D6 / B♭6 |

## The polymeter: everything melodic is in 5, the drums are in 4

Notes folded onto a 5-step cycle (slot 0 = the bass's downbeat):

```
slot        0        1          2        3          4
bass        D2       D2         ·        C3         (C3)       root, root, —, ♭7 up an octave
stab        ·        CHORD      root     root       fifth      the stab rests where the bass lands
high (10)   slot 3: B♭6 · slot 4: D6 · slot 9: D6            a 10-step cycle
```

- Exact repetition search (pitch and rhythm both): bass repeats every **5** (with a variation every
  **20**), stabs every **5**, high line every **10/40**.
- Harmony changes every **40 steps (2.5 bars)**: C–E♭–G (Cm) ↔ G–B♭–C/D (Gm/Gsus), mostly open C–G
  fifths, so a 4-chord turn takes 10 bars.
- Every note is one 16th long; the delay and reverb make the stabs sound sustained.

5 against 16: the bass and the stab realign with the bar every 80 steps (5 bars); the harmony every
160 (10 bars). Nothing melodic ever repeats on a 4-, 8- or 16-bar boundary, which is the hypnosis.

## Arrangement

Stem levels barely change (±1 dB). What moves is (a) a filter on the music, (b) the hats coming and
going, (c) the stabs getting denser in the mid-range from 3:00. Mix brightness every 15 s:

```
0:00  243 → 360 → 444 → 639 → 903 → 1173 → 1365 → 1828 Hz   one build, ~100 bars
2:55  slam shut (hats out), reopen → 1245, dip, → 1518, close out to 236
```

## Our version: `scripts/hypno.py dream_cycle`

Same tempo, cycles, slot interlock, harmonic rhythm, sound design, arrangement and band balance;
our own notes (F minor; bass root + fifth; harmony i → ♭VI → i → ♭VII). Analysed the same way, it
gives: kick `x...x...x...x...`, bass period 5, stabs 5–10, high 10; stab timbre centroid 876 Hz,
rolloff 1.88 kHz, side/mid −0.9 dB, −6 dB in 75 ms; kick −6 dB in 43 ms; mix bands within ~2–3 dB
of the reference. 
