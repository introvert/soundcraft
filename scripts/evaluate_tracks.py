"""Score rendered soundscapes the same way, to spot what to improve.

    .venv/bin/python scripts/evaluate_tracks.py                 # every tracks/*/mix.wav
    .venv/bin/python scripts/evaluate_tracks.py still_water slow_orbit

Per track: loudness, peak, band balance, stereo width, onsets per step, whether the intended cycle is
audible (onset autocorrelation at C vs at 4 and 16 steps), how much the sound evolves (spread of
brightness and loudness across minutes).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.signal import butter, sosfilt, stft

ROOT = Path(__file__).resolve().parent.parent


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(np.square(x))) + 1e-12)


def bandrms(y, sr, lo, hi):
    sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos") if lo and hi else \
        butter(4, lo, "highpass", fs=sr, output="sos") if lo else butter(4, hi, "lowpass", fs=sr, output="sos")
    return db(sosfilt(sos, y))


def onset_env(m, sr, hop=256):
    f, t, Z = stft(m, sr, nperseg=1024, noverlap=1024 - hop)
    S = np.log1p(np.abs(Z) * 100)
    flux = np.maximum(0, np.diff(S, axis=1)).sum(0)
    return flux, hop / sr, f, S


def evaluate(d):
    y, sr = sf.read(d / "mix.wav")
    seq = json.loads((d / "sequence.json").read_text())
    m = y.mean(1)
    step = 15.0 / seq["bpm"]
    C = seq.get("cycle", 5)
    flux, hop_s, f, S = onset_env(m, sr)
    # sample flux per step on the render's own grid
    idx = (np.arange(int(len(m) / sr / step)) * step / hop_s).astype(int)
    idx = idx[idx < len(flux) - 3]
    v = np.array([flux[i:i + 3].max() for i in idx])
    v = v - v.mean()
    ac = np.correlate(v, v, "full")[len(v) - 1:]
    ac /= ac[0]
    lags = {L: round(float(ac[L]), 2) for L in (4, C, 2 * C, 16) if L < len(ac)}
    on = (v > v.std() * 0.5).mean()
    # evolution per minute
    mins = [m[i:i + 60 * sr] for i in range(0, len(m) - 30 * sr, 60 * sr)]
    cent = []
    for seg in mins:
        sp = np.abs(np.fft.rfft(seg[: 2 ** 20] if len(seg) > 2 ** 20 else seg))
        fr = np.fft.rfftfreq(min(len(seg), 2 ** 20), 1 / sr)
        cent.append(float((sp * fr).sum() / sp.sum()))
    lvl = [db(s) for s in mins]
    side = (y[:, 0] - y[:, 1]) / 2
    return {
        "lufs": round(pyln.Meter(sr).integrated_loudness(y), 1),
        "peak": round(20 * np.log10(np.abs(y).max()), 1),
        "bands": [round(bandrms(m, sr, lo, hi), 1) for lo, hi in ((None, 80), (80, 300), (300, 1500), (1500, 5000), (5000, None))],
        "width": round(20 * np.log10(np.std(side) / (np.std(m) + 1e-12)), 1),
        "onsetsPerStep": round(float(on), 2),
        "cycleAc": lags,
        "centroidPerMin": [int(c) for c in cent],
        "centroidSpread": round(float(np.std(cent) / np.mean(cent)), 2),
        "levelSpreadDb": round(float(np.std(lvl)), 1),
    }


def main():
    names = sys.argv[1:] or sorted(p.parent.name for p in (ROOT / "tracks").glob("*/mix.wav"))
    print(f"{'track':20s} {'LUFS':>5s} {'peak':>5s}  bands <80/80-300/.3-1.5k/1.5-5k/>5k   width  on/step  "
          f"cycle-ac (4, C, 2C, 16)        bright-spread lvl-spread")
    for n in names:
        r = evaluate(ROOT / "tracks" / n)
        ac = r["cycleAc"]
        print(f"{n:20s} {r['lufs']:5.1f} {r['peak']:5.1f}  {'/'.join(f'{b:.0f}' for b in r['bands']):34s} {r['width']:6.1f}  "
              f"{r['onsetsPerStep']:6.2f}   {str(ac):28s} {r['centroidSpread']:8.2f} {r['levelSpreadDb']:9.1f}")


if __name__ == "__main__":
    main()
