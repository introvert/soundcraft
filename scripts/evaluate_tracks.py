"""Score rendered soundscapes the same way, to spot what to improve.

    .venv/bin/python scripts/evaluate_tracks.py                 # every tracks/*/mix.wav
    .venv/bin/python scripts/evaluate_tracks.py still_water slow_orbit
    .venv/bin/python scripts/evaluate_tracks.py --fun /tmp/try/jungle   # any render dir; --fun: entertainment

Per track: loudness, peak, band balance, stereo width, onsets per step, whether the intended cycle is
audible (onset autocorrelation at C vs at 4 and 16 steps), how much the sound evolves (spread of
brightness and loudness across minutes), and an entertainment level 0–10 (see
docs/concepts/entertainment-level.md).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy.ndimage import maximum_filter1d, median_filter
from scipy.signal import stft

from dsp import filt, rms_db

ROOT = Path(__file__).resolve().parent.parent


def bandrms(y, sr, lo, hi):
    return rms_db(filt(y, sr, lo, hi, order=4))


def chunks(x, sr, seconds):
    """Consecutive pieces of `seconds` (a last piece of at least half that counts). A track shorter
    than half a piece is one piece, so short test renders still get a (flat) measure instead of NaN."""
    n = int(seconds * sr)
    return [x[i:i + n] for i in range(0, len(x) - n // 2, n)] or [x]


def onset_env(m, sr, hop=256, nperseg=1024):
    f, t, Z = stft(m, sr, nperseg=nperseg, noverlap=nperseg - hop)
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
    mins = chunks(m, sr, 60)
    cent = []
    for seg in mins:
        sp = np.abs(np.fft.rfft(seg[: 2 ** 20] if len(seg) > 2 ** 20 else seg))
        fr = np.fft.rfftfreq(min(len(seg), 2 ** 20), 1 / sr)
        cent.append(float((sp * fr).sum() / sp.sum()))
    lvl = [rms_db(s) for s in mins]
    side = (y[:, 0] - y[:, 1]) / 2
    ent, parts = entertainment(m, sr, flux, hop_s, ac, lvl, cent, y, d / "stems")
    return {
        "entertainment": ent, "entertainmentParts": parts, "energyTarget": seq.get("energy"),
        "lufs": round(pyln.Meter(sr).integrated_loudness(y), 1),
        "peak": round(20 * np.log10(np.abs(y).max()), 1),
        "bands": [round(bandrms(m, sr, lo, hi), 1) for lo, hi in ((None, 80), (80, 300), (300, 1500), (1500, 5000), (5000, None))],
        "width": round(20 * np.log10((np.std(side) + 1e-12) / (np.std(m) + 1e-12)), 1),   # dB side vs mid
        "onsetsPerStep": round(float(on), 2),
        "cycleAc": lags,
        "centroidPerMin": [int(c) for c in cent],
        "centroidSpread": round(float(np.std(cent) / np.mean(cent)), 2),
        "levelSpreadDb": round(float(np.std(lvl)), 1),
    }


LABELS = [(2, "sleep"), (4, "meditate / relax"), (6, "focus / background"), (8, "engaged / active"),
          (10.01, "entertainment / energy")]


BEDS = {"pads", "air", "rumble"}      # continuous by design: not events


def stem_onsets(x, sr, low=False):
    """Onsets in one clean stem: spectral-flux peaks at least 60 ms apart that stand 1.5× above the
    stem's own recent activity (median over 0.5 s), so echoes and tails don't count. Calibrated
    against the renderer's note logs: hard attacks are counted fully, slow swells partly."""
    # low stems need a window longer than one cycle of a 40–80 Hz note, or the phase fakes onsets
    flux, hop_s, _, _ = onset_env(x, sr, hop=512, nperseg=4096 if low else 1024)
    fl = np.convolve(flux, np.ones(3) / 3, "same")
    w = max(1, int(0.06 / hop_s))
    bg = median_filter(fl, size=int(0.5 / hop_s), mode="nearest")
    peaks = (fl >= maximum_filter1d(fl, 2 * w + 1)) & (fl > 1.5 * bg + 1e-9) & (fl > (0.3 if low else 0.05) * np.percentile(fl, 99.5))
    return np.flatnonzero(peaks) * hop_s


def audible_events(stems_dir, m, sr):
    """Events per second a listener can hear: onsets found in each stem (no masking inside a clean stem),
    weighted by how loud that stem is against the mix (a stem 24 dB under the mix counts for nothing; 8 dB under counts fully)."""
    mix_db = rms_db(m)
    total, per = 0.0, {}
    for st in sorted(stems_dir.glob("*.wav")):
        if st.stem in BEDS:
            continue
        x, _ = sf.read(st)
        x = x.mean(1) if x.ndim == 2 else x
        lvl = rms_db(x)
        weight = float(np.clip((lvl - mix_db + 24) / 16, 0, 1))
        r = len(stem_onsets(x, sr, low=st.stem in ("bass", "kick"))) / (len(x) / sr)
        per[st.stem] = round(r * weight, 2)
        total += r * weight
    return total, per


def entertainment(m, sr, flux, hop_s, ac, lvl, cent, y, stems_dir):
    """How much a track holds attention, 0 (sleep) to 10 (entertainment). Six measured parts, each 0–1:
    events (onsets per second), surprise (how unevenly events come), pulse (a steady beat, discounted when there are few events), movement
    (level and brightness change over minutes), loudness, and fullness (how many bands are alive)."""
    rate, per_stem = audible_events(stems_dir, m, sr)
    fl = np.convolve(flux, np.ones(3) / 3, "same")
    per_s = int(1 / hop_s)
    sec = fl[: len(fl) // per_s * per_s].reshape(-1, per_s).sum(1)
    cv = float(np.std(sec) / (np.mean(sec) + 1e-9))
    # a beat is a *peak* in the onset autocorrelation at 1 beat or 1 bar, standing above the lags around
    # it; slow swells correlate with themselves at every short lag and must not count as a pulse
    prom = lambda L: ac[L] - (ac[L - 1] + ac[L + 1]) / 2
    pulse = float(max(prom(4), prom(16)))
    lv = np.std([rms_db(h) for h in chunks(m, sr, 30)])
    bands = [bandrms(m, sr, lo, hi) for lo, hi in ((None, 120), (120, 600), (600, 2500), (2500, 8000), (8000, None))]
    c = lambda x: float(np.clip(x, 0, 1))
    parts = {
        "events": c((rate - 0.5) / 7.5),
        "surprise": c((cv - 0.15) / 0.6),
        "pulse": c((pulse - 0.05) / 0.35) * c(rate / 2.0),           # a beat needs events to carry it
        "movement": c((lv / 2.5 + np.std(cent) / np.mean(cent) / 0.4) / 2),
        "loudness": c((pyln.Meter(sr).integrated_loudness(y) + 20) / 10),
        "fullness": c(np.mean(np.array(bands) > max(bands) - 22)),
    }
    wts = {"events": 0.25, "surprise": 0.15, "pulse": 0.2, "movement": 0.1, "loudness": 0.15, "fullness": 0.15}
    score = round(10 * sum(parts[k] * wts[k] for k in wts), 1)
    return score, {k: round(v, 2) for k, v in parts.items()} | {"onsetsPerSec": round(float(rate), 2), "perStem": per_stem}


def label(score):
    return next(name for top, name in LABELS if score < top)


def track_dir(arg):
    """A preset name (tracks/<name>) or a path to any render dir with mix.wav + sequence.json."""
    p = Path(arg)
    return p if (p / "mix.wav").exists() else ROOT / "tracks" / arg


def main():
    args = [x for x in sys.argv[1:] if x != "--fun"]
    dirs = [track_dir(x) for x in args] or sorted(p.parent for p in (ROOT / "tracks").glob("*/mix.wav"))
    if "--fun" in sys.argv:
        print(f"{'track':20s} {'level':>5s} {'target':>6s}  {'label':22s} parts (events surprise pulse movement loudness fullness) onsets/s")
        for d in dirs:
            n, r = d.name, evaluate(d)
            pt = r["entertainmentParts"]
            print(f"{n:20s} {r['entertainment']:5.1f} {str(r['energyTarget'] or '-'):>6s}  {label(r['entertainment']):22s} "
                  f"{pt['events']:.2f} {pt['surprise']:.2f} {pt['pulse']:.2f} {pt['movement']:.2f} {pt['loudness']:.2f} "
                  f"{pt['fullness']:.2f}   {pt['onsetsPerSec']:5.2f}  {pt['perStem']}")
        return
    print(f"{'track':20s} {'LUFS':>5s} {'peak':>5s}  bands <80/80-300/.3-1.5k/1.5-5k/>5k   width  on/step  "
          f"cycle-ac (4, C, 2C, 16)        bright-spread lvl-spread")
    for d in dirs:
        n, r = d.name, evaluate(d)
        ac = r["cycleAc"]
        print(f"{n:20s} {r['lufs']:5.1f} {r['peak']:5.1f}  {'/'.join(f'{b:.0f}' for b in r['bands']):34s} {r['width']:6.1f}  "
              f"{r['onsetsPerStep']:6.2f}   {str(ac):28s} {r['centroidSpread']:8.2f} {r['levelSpreadDb']:9.1f}")


if __name__ == "__main__":
    main()
