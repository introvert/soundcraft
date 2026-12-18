"""Synthesised voices: formant singing (solo, choir, whisper) and crowd murmur. No samples, no words.

A voice = a glottal source (band-limited saw, tilted, with vibrato, drift and breath noise) through
five parallel formant band-passes for a vowel. Choirs stack detuned, offset voices. Murmur is many
speech-like voices (short syllables, falling pitch, random vowels) far away.
"""
import numpy as np
from numba import njit
from scipy.signal import butter, lfilter, sosfilt

# (freqs Hz, amps dB, bandwidths Hz) per voice type and vowel: standard formant tables
VOWELS = {
    "soprano": {
        "a": ((800, 1150, 2900, 3900, 4950), (0, -6, -32, -20, -50), (80, 90, 120, 130, 140)),
        "e": ((350, 2000, 2800, 3600, 4950), (0, -20, -15, -40, -56), (60, 100, 120, 150, 200)),
        "i": ((270, 2140, 2950, 3900, 4950), (0, -12, -26, -26, -44), (60, 90, 100, 120, 120)),
        "o": ((450, 800, 2830, 3800, 4950), (0, -11, -22, -22, -50), (70, 80, 100, 130, 135)),
        "u": ((325, 700, 2700, 3800, 4950), (0, -16, -35, -40, -60), (50, 60, 170, 180, 200)),
    },
    "alto": {
        "a": ((800, 1150, 2800, 3500, 4950), (0, -4, -20, -36, -60), (80, 90, 120, 130, 140)),
        "e": ((400, 1600, 2700, 3300, 4950), (0, -24, -30, -35, -60), (60, 80, 120, 150, 200)),
        "i": ((350, 1700, 2700, 3700, 4950), (0, -20, -30, -36, -60), (50, 100, 120, 150, 200)),
        "o": ((450, 800, 2830, 3500, 4950), (0, -9, -16, -28, -55), (70, 80, 100, 130, 135)),
        "u": ((325, 700, 2530, 3500, 4950), (0, -12, -30, -40, -64), (50, 60, 170, 180, 200)),
    },
    "tenor": {
        "a": ((650, 1080, 2650, 2900, 3250), (0, -6, -7, -8, -22), (80, 90, 120, 130, 140)),
        "e": ((400, 1700, 2600, 3200, 3580), (0, -14, -12, -14, -20), (70, 80, 100, 120, 120)),
        "i": ((290, 1870, 2800, 3250, 3540), (0, -15, -18, -20, -30), (40, 90, 100, 120, 120)),
        "o": ((400, 800, 2600, 2800, 3000), (0, -10, -12, -12, -26), (40, 80, 100, 120, 120)),
        "u": ((350, 600, 2700, 2900, 3300), (0, -20, -17, -14, -26), (40, 60, 100, 120, 120)),
    },
}


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, dtype=float) - 69) / 12)


@njit(cache=True)
def _saw(f0, sr, ph0):
    """PolyBLEP saw from a per-sample frequency array."""
    n = len(f0)
    y = np.empty(n)
    ph = ph0
    for i in range(n):
        dt = f0[i] / sr
        v = 2.0 * ph - 1.0
        if ph < dt:
            t = ph / dt
            v -= t + t - t * t - 1.0
        elif ph > 1.0 - dt:
            t = (ph - 1.0) / dt
            v -= t * t + t + t + 1.0
        y[i] = v
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return y


def _bp_coefs(f, bw, sr):
    w0 = 2 * np.pi * f / sr
    alpha = np.sin(w0) * bw / (2 * f)
    a0 = 1 + alpha
    return np.array([alpha, 0, -alpha]) / a0, np.array([1, -2 * np.cos(w0) / a0, (1 - alpha) / a0])


def formant(src, voice, vowel, sr):
    freqs, amps, bws = VOWELS[voice][vowel]
    y = np.zeros_like(src)
    for f, a, bw in zip(freqs, amps, bws):
        if f < sr * 0.45:
            b, aa = _bp_coefs(f, bw, sr)
            y += 10 ** (a / 20) * lfilter(b, aa, src)
    return y


def _source(f0, sr, rng, breath):
    """Glottal-ish source: saw tilted to ~-12 dB/oct, plus breath noise pulsed with the cycle."""
    saw = _saw(f0, sr, rng.uniform())
    b, a = butter(1, 700, "lowpass", fs=sr)
    voiced = lfilter(b, a, saw) * 3.0
    noise = sosfilt(butter(2, 1200, "highpass", fs=sr, output="sos"), rng.standard_normal(len(f0)))
    ph = np.cumsum(f0) / sr
    pulse = 0.4 + 0.6 * (0.5 + 0.5 * np.cos(2 * np.pi * ph))
    return (1 - breath) * voiced + breath * 0.5 * noise * pulse


def sing(midi, dur, sr, rng, vowel="a", voice="alto", breath=0.25, vib=0.22, attack=0.35, release=0.9,
         glide_from=None, whisper=False):
    """One sung note (mono): slow attack, delayed vibrato, slight drift, optional glide in."""
    n = int((dur + release) * sr)
    t = np.arange(n) / sr
    semis = np.zeros(n)
    if glide_from is not None:
        semis += (glide_from - midi) * np.exp(-t / 0.08)
    rate = rng.uniform(4.6, 5.6)
    semis += vib * np.sin(2 * np.pi * rate * t + rng.uniform(0, 6.28)) * np.clip((t - 0.35) / 0.8, 0, 1)
    drift = np.interp(t, np.arange(0, t[-1] + 0.5, 0.5), rng.normal(0, 0.06, len(np.arange(0, t[-1] + 0.5, 0.5))))
    f0 = hz(midi) * 2 ** ((semis + drift) / 12)
    src = (sosfilt(butter(2, 900, "highpass", fs=sr, output="sos"), rng.standard_normal(n)) if whisper
           else _source(f0, sr, rng, breath))
    y = formant(src, voice, vowel, sr)
    env = np.clip(t / attack, 0, 1) ** 1.5
    tail = np.clip((dur + release - t) / release, 0, 1)
    env *= np.where(t < dur, 1.0, tail ** 2)
    y *= env
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


def choir(notes, dur, sr, rng, vowel="a", voice="alto", per_note=3, cents=12, breath=0.3, attack=1.2,
          release=2.0):
    """A held chord sung by a small ensemble: detuned, offset and spread across the stereo field."""
    n = int((dur + release + 0.2) * sr)
    out = np.zeros((n, 2))
    for m in notes:
        for _ in range(per_note):
            y = sing(m + rng.normal(0, cents / 100), dur, sr, rng, vowel, voice, breath=breath,
                     vib=rng.uniform(0.1, 0.22), attack=attack * rng.uniform(0.8, 1.3), release=release)
            off = int(rng.uniform(0, 0.15) * sr)
            p = rng.uniform(-0.75, 0.75)
            e = min(n, off + len(y))
            out[off:e, 0] += y[: e - off] * np.sqrt((1 - p) / 2)
            out[off:e, 1] += y[: e - off] * np.sqrt((1 + p) / 2)
    return out / max(1, len(notes) * per_note) ** 0.5


def _babble_segment(seconds, sr, rng, voices):
    n = int(seconds * sr)
    out = np.zeros((n, 2))
    for v in range(voices):
        female = rng.uniform() < 0.5
        vt, base = ("alto", rng.uniform(185, 235)) if female else ("tenor", rng.uniform(100, 140))
        pan, lvl = rng.uniform(-0.9, 0.9), rng.uniform(0.3, 1.0)
        pos = rng.uniform(0, 1.0)
        while pos < seconds - 1.0:
            syl = int(rng.integers(2, 6))                  # a "word": falling pitch over its syllables
            for s in range(syl):
                d = rng.uniform(0.09, 0.22)
                m = int(d * sr)
                tt = np.arange(m) / sr
                f0 = base * (1.1 - 0.15 * s / syl) * (1 + 0.08 * np.sin(np.pi * tt / d)) * rng.uniform(0.95, 1.05)
                src = _source(np.full(m, 1.0) * f0, sr, rng, 0.2)
                y = formant(src, vt, "aeiou"[rng.integers(5)], sr) * np.sin(np.pi * tt / d) ** 0.8
                y /= np.sqrt(np.mean(y ** 2)) + 1e-9
                i = int(pos * sr)
                e = min(n, i + m)
                out[i:e, 0] += y[: e - i] * lvl * np.sqrt((1 - pan) / 2)
                out[i:e, 1] += y[: e - i] * lvl * np.sqrt((1 + pan) / 2)
                pos += d + rng.uniform(0.0, 0.05)
            pos += rng.uniform(0.15, 1.4)
    return sosfilt(butter(2, 2800, "lowpass", fs=sr, output="sos"), out, axis=0)


def babble(n, sr, rng, voices=12, seg_s=40.0, fade_s=3.0):
    """Crowd murmur of length n: a few different segments chained with crossfades (no words)."""
    segs = [_babble_segment(seg_s, sr, rng, voices) for _ in range(3)]
    out = np.zeros((n, 2))
    f = int(fade_s * sr)
    ramp = np.linspace(0, 1, f)[:, None]
    pos, i = 0, 0
    while pos < n:
        s = segs[i % 3].copy()
        s[:f] *= ramp
        s[-f:] *= ramp[::-1]
        e = min(n, pos + len(s))
        out[pos:e] += s[: e - pos]
        pos += len(s) - f
        i += 1 + int(rng.integers(0, 2))
    return out
