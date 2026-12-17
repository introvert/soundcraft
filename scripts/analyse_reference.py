"""Analyse a reference track and its Demucs stems for patterns we can reproduce.

    python scripts/analyse_reference.py reference/<id>        # expects source.wav + htdemucs_6s/source/*.wav

Writes <dir>/analysis.json and <dir>/analysis.md:
  tempo + beat grid (from the drum stem), key (bass + other), sections (energy novelty),
  per-stem loudness per section, a 16-step drum grid (kick / snare-clap / hats by band),
  the bass line on the 16th grid, and the cycle length of each stem's step pattern
  (autocorrelation over 16ths: a 3, 5, 6, 7… step cycle against a 16-step bar = polymeter).
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

SR = 22050
NOTE = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def load(p):
    y, sr = sf.read(str(p), dtype="float32")
    y = y.mean(axis=1) if y.ndim == 2 else y
    return librosa.resample(y, orig_sr=sr, target_sr=SR)


def db(x):
    return float(20 * np.log10(max(x, 1e-9)))


def key_of(y):
    ch = librosa.feature.chroma_cqt(y=y, sr=SR).mean(axis=1)
    best = max(((np.corrcoef(np.roll(prof, k), ch)[0, 1], k, m) for prof, m in ((MAJ, "major"), (MIN, "minor"))
                for k in range(12)))
    return {"tonic": NOTE[best[1]], "tonicPc": best[1], "mode": best[2], "confidence": round(float(best[0]), 2),
            "chroma": {NOTE[i]: round(float(c / ch.max()), 2) for i, c in enumerate(ch)}}


def step_grid(beats, n_steps_per_beat=4):
    """16th-note times interpolated between tracked beats."""
    t = []
    for a, b in zip(beats[:-1], beats[1:]):
        t.extend(a + (b - a) * np.arange(n_steps_per_beat) / n_steps_per_beat)
    return np.array(t)


def band_onsets(y, lo, hi):
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=256))
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    band = S[(f >= lo) & (f < hi)]
    env = librosa.onset.onset_strength(S=librosa.amplitude_to_db(band), sr=SR, hop_length=256)
    return env, librosa.times_like(env, sr=SR, hop_length=256)


def sample_at(env, times, grid, win=0.03):
    out = np.zeros(len(grid))
    for i, g in enumerate(grid):
        m = (times >= g - win) & (times < g + win)
        out[i] = env[m].max() if m.any() else 0.0
    return out


def hits(v, k=1.0):
    thr = np.median(v) + k * v.std()
    return v > thr


def pattern16(h, start_bar, n_bars):
    """Probability a hit lands on each of 16 steps across bars."""
    s = start_bar * 16
    seg = h[s: s + n_bars * 16]
    seg = seg[: len(seg) // 16 * 16].reshape(-1, 16)
    return seg.mean(axis=0) if len(seg) else np.zeros(16)


def show(p):
    return "".join("X" if v > 0.66 else "x" if v > 0.33 else "." if v < 0.1 else "·" for v in p)


def cycle(v, max_lag=48):
    """Strongest repetition period (in 16ths) of a step vector, and the runners-up."""
    v = v - v.mean()
    if not v.any():
        return []
    ac = np.correlate(v, v, "full")[len(v) - 1:]
    ac = ac / ac[0]
    lags = [(int(l), round(float(ac[l]), 2)) for l in range(2, min(max_lag, len(ac)))]
    peaks = [(l, a) for i, (l, a) in enumerate(lags[1:-1], 1) if a > lags[i - 1][1] and a >= lags[i + 1][1]]
    return sorted(peaks, key=lambda x: -x[1])[:5]


def main(d):
    d = Path(d)
    stems = {p.stem: load(p) for p in sorted((d / "htdemucs_6s" / "source").glob("*.wav"))}
    mix = load(d / "source.wav")
    dur = len(mix) / SR

    tempo, beats = librosa.beat.beat_track(y=stems["drums"], sr=SR, units="time", start_bpm=125, tightness=200)
    tempo = float(np.atleast_1d(tempo)[0])
    # Electronic music runs at a fixed tempo, and the tracker flips phase across breakdowns,
    # so fit one constant grid to the kick: exact BPM and offset that put kicks on the beats.
    kick_env, kt = band_onsets(stems["drums"], 30, 120)
    hop = kt[1] - kt[0]
    best = (-1.0, tempo, 0.0)
    for bpm in np.arange(round(tempo) - 1.0, round(tempo) + 1.0, 0.005):
        beat = 60.0 / bpm
        for off in np.arange(0, beat, hop):
            idx = np.round((off + np.arange(0, dur - off, beat)) / hop).astype(int)
            idx = idx[idx < len(kick_env)]
            s = float(kick_env[idx].mean())
            if s > best[0]:
                best = (s, bpm, off)
    tempo, off = float(best[1]), float(best[2])
    # Follow the kick (a PLL): each beat snaps to the nearest kick onset within ±1/3 of a 16th,
    # otherwise (breakdowns) it advances by the running beat period.
    k_on = librosa.onset.onset_detect(onset_envelope=kick_env, sr=SR, hop_length=256, units="time", backtrack=False)
    period, t, beats = 60.0 / tempo, off, []
    while t < dur:
        near = k_on[np.abs(k_on - t) < period / 12] if len(k_on) else []
        if len(near):
            t = float(near[np.argmin(np.abs(near - t))])
            if beats:
                period = 0.9 * period + 0.1 * float(np.clip(t - beats[-1], period * 0.9, period * 1.1))
        beats.append(t)
        t += period
    grid = step_grid(np.array(beats))
    tempo = 60.0 / float(np.median(np.diff(beats)))
    kick = sample_at(kick_env, kt, grid)
    phase = int(np.argmax([kick[p * 4::16].mean() for p in range(4)]))  # which beat is the downbeat
    grid = grid[phase * 4:]
    n_bars = len(grid) // 16

    # sections from RMS of the mix per bar
    rms_bar = lambda y: np.array([np.sqrt(np.mean(y[int(grid[b * 16] * SR): int(grid[min(b * 16 + 16, len(grid) - 1)] * SR)] ** 2) + 1e-12)
                                  for b in range(n_bars)])
    stem_bars = {k: rms_bar(v) for k, v in stems.items()}
    feat = np.stack([np.log(stem_bars[k] + 1e-6) for k in stem_bars])
    nov = np.r_[0, np.abs(np.diff(feat, axis=1)).sum(axis=0)]
    bounds = [0] + [int(b) for b in np.argsort(nov)[::-1] if nov[b] > nov.mean() + 1.2 * nov.std()][:8] + [n_bars]
    bounds = sorted(set(round(b / 4) * 4 for b in bounds))
    sections = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a < 2:
            continue
        sections.append({"bars": [a, b], "start": round(float(grid[a * 16]), 1),
                         "levelsDb": {k: round(db(v[a:b].mean()), 1) for k, v in stem_bars.items()}})

    # drums by band, on the 16th grid
    bands = {"kick": (30, 120), "snare_clap": (150, 2500), "hats": (6000, 11000)}
    drum = {}
    for name, (lo, hi) in bands.items():
        env, t = band_onsets(stems["drums"], lo, hi)
        v = sample_at(env, t, grid)
        h = hits(v, 0.8 if name != "hats" else 0.5)
        busiest = max(sections, key=lambda s: s["levelsDb"]["drums"])
        p = pattern16(h, busiest["bars"][0], busiest["bars"][1] - busiest["bars"][0])
        drum[name] = {"pattern": show(p), "probabilities": [round(float(x), 2) for x in p],
                      "cycle16ths": cycle(v.astype(float))}

    # bass line on the 16th grid
    yb = stems["bass"]
    f0, voiced, _ = librosa.pyin(yb, fmin=30, fmax=300, sr=SR, frame_length=4096, hop_length=256)
    ft = librosa.times_like(f0, sr=SR, hop_length=256)
    bass_steps = []
    for g in grid[:-1]:
        m = (ft >= g) & (ft < g + 0.06) & voiced
        bass_steps.append(int(round(np.nanmedian(librosa.hz_to_midi(f0[m])))) if m.sum() >= 2 else None)
    benv, bt = band_onsets(yb, 30, 400)
    bon = sample_at(benv, bt, grid)
    busiest = max(sections, key=lambda s: s["levelsDb"]["bass"])
    s0 = busiest["bars"][0] * 16
    bass_bars = []
    for b in range(4):
        row = bass_steps[s0 + b * 16: s0 + b * 16 + 16]
        on = hits(bon[s0 + b * 16: s0 + b * 16 + 16], 0.5)
        bass_bars.append(" ".join((librosa.midi_to_note(n, unicode=False) if n is not None and on[i] else "—")
                                  for i, n in enumerate(row)))
    notes = [n for n in bass_steps if n is not None]
    bass_hist = {}
    for n in notes:
        k = librosa.midi_to_note(n, unicode=False)
        bass_hist[k] = bass_hist.get(k, 0) + 1
    bass_hist = dict(sorted(bass_hist.items(), key=lambda x: -x[1])[:8])

    # synth/other: onset cycle + dominant pitch class per step
    oenv, ot = band_onsets(stems["other"], 200, 8000)
    ov = sample_at(oenv, ot, grid)
    chroma = librosa.feature.chroma_cqt(y=stems["other"], sr=SR, hop_length=256)
    ct = librosa.times_like(chroma, sr=SR, hop_length=256)
    busiest = max(sections, key=lambda s: s["levelsDb"]["other"])
    s0 = busiest["bars"][0] * 16
    pcs = []
    for g in grid[s0: s0 + 64]:
        m = (ct >= g) & (ct < g + 0.06)
        pcs.append(NOTE[int(np.argmax(chroma[:, m].mean(axis=1)))] if m.any() else "?")
    oh = hits(ov[s0: s0 + 64], 0.5)

    # timbre / movement
    def centroid_curve(y):
        c = librosa.feature.spectral_centroid(y=y, sr=SR, hop_length=2048)[0]
        t = librosa.times_like(c, sr=SR, hop_length=2048)
        return [round(float(np.median(c[(t >= a) & (t < a + 15)])), 0) for a in np.arange(0, dur, 15)]

    out = {
        "file": str(d / "source.wav"), "durationSec": round(dur, 1),
        "tempoBpm": round(tempo, 2), "bars": n_bars, "barSec": round(240 / tempo, 3),
        "key": key_of(stems["bass"] + stems["other"]),
        "stemsLufsApprox": {k: round(db(np.sqrt(np.mean(v ** 2))), 1) for k, v in stems.items()},
        "sections": sections,
        "drums16": drum,
        "bass": {"pitchHistogram": bass_hist, "firstFourBarsOfBusiestSection": bass_bars,
                 "noteCycle16ths": cycle(np.array([n or 0 for n in bass_steps], float)),
                 "onsetCycle16ths": cycle(bon)},
        "other": {"onsetCycle16ths": cycle(ov),
                  "fourBarsPitchClassPerStep": [" ".join((pcs[b * 16 + i] if oh[b * 16 + i] else "·") for i in range(16))
                                                for b in range(4)],
                  "centroidHzPer15s": centroid_curve(stems["other"])},
        "mixCentroidHzPer15s": centroid_curve(mix),
    }
    (d / "analysis.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
