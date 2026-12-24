"""Quick A/B of short renders (loops, test notes): brightness, stereo width, tail and loudest bins.

    python3 scripts/cmp.py a.wav b.wav …

Per file: spectral centroid and L/R correlation over 2–7 s, rms of the tail from 9 s on (does a
release ring past the loop?), and the five strongest FFT bins. Expects stereo files of 9 s or more.
"""
import sys

import numpy as np
import soundfile as sf

BODY = (2.0, 7.0)               # seconds: the steady part
TAIL = 9.0                      # seconds: from here to the end is the tail


def describe(path):
    a, sr = sf.read(path)
    m = a.mean(axis=1)
    i, j = int(BODY[0] * sr), int(BODY[1] * sr)
    seg = m[i:j]
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    fr = np.fft.rfftfreq(len(seg), 1 / sr)
    cen = (spec * fr).sum() / spec.sum()
    lr = np.corrcoef(a[i:j, 0], a[i:j, 1])[0, 1]
    top = fr[np.argsort(spec)[-5:]]
    tail = np.sqrt((m[int(TAIL * sr):] ** 2).mean())
    return (f"{path:20s} centroid {cen:7.0f} Hz  L/R corr {lr:.2f}  tail rms(>9s) {tail:.5f}  "
            f"top bins {np.round(top)}")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        print(describe(f))
