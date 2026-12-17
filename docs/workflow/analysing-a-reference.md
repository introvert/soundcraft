# Analysing a reference track

How to take a track apart into stems, patterns and sound measurements, so that a soundscape type can
be built from its ideas. Use references for techniques only; never ship their audio or notes.

## Tools (one-time setup)

| Tool | For | Setup |
|---|---|---|
| yt-dlp, ffmpeg | download audio | `brew install yt-dlp ffmpeg` |
| Demucs | stem separation | a venv with `torch<2.9 torchaudio<2.9 demucs soundfile librosa` |
| Basic Pitch | MIDI transcription (needs Python 3.10/3.11) | `uv venv -p 3.11 && uv pip install "basic-pitch[onnx]" matplotlib` |
| `.venv` (repo) | rendering, measuring | `python3 -m venv .venv && .venv/bin/pip install pedalboard numpy soundfile numba scipy pyloudnorm` |

## Steps

```sh
D=reference/<video id>; mkdir -p $D && cd $D
yt-dlp -f bestaudio -x --audio-format wav -o "source.%(ext)s" "<url>"
<demucs-venv>/bin/python -m demucs -n htdemucs_ft --shifts 4 --overlap 0.5 -d mps --int24 -o . source.wav
cd -
<demucs-venv>/bin/python scripts/analyse_reference.py $D                       # first pass: tempo, key, sections
<bp-venv>/bin/python scripts/analyse_reference_v2.py $D --stems htdemucs_ft     # the accurate pass
```

`analyse_reference_v2.py` writes `$D/v2/`:

- the drum stem split into kick, perc and hats
- bass and other transcribed to MIDI, quantised to a grid that follows the kick
- the exact repetition period per 32-bar section
- the chord timeline
- plots: drum grid, piano rolls, spectrograms

## What to trust, what to check

- **Fold onto the cycle.** Once a period shows up (5, 10, 20…), fold every note's step modulo that
  period. The slot table this gives (who plays on which slot) is the real pattern.
- **Low bass pitch is easy to get wrong.** Pitch trackers jump octaves and mistake a kick's rumble
  for notes. Check against the stem's long-window spectrum, and against step-by-step energy in
  narrow bands (do two pitches move together or alternate?).
- **The beat tracker flips phase across breakdowns.** Build the grid by following the kick (a PLL),
  not from a single tempo.
- **Measure sound, not just notes:** decay to −6 dB, spectral centroid and rolloff, side/mid
  width, and rms per band. Then render ours, run the *same* analysis on our stems, and compare
  number by number.
- **Random fills hide periods; deterministic ones keep them.** If our render's period detection
  is worse than the reference's, our variation is too random.

## Keep it local

`reference/` is git-ignored: the audio, the MIDI transcriptions and the reports are the reference's
own material. Commit the written analysis in `docs/references/` only.
