"""Shared DSP for the polymeter soundscapes (hypno.py, textures.py, voices.py, evaluate_tracks.py).

Plain numpy/scipy helpers plus a few numba kernels for the per-sample loops. Signals are float64,
mono (n,) or stereo (n, 2); filters run along axis 0. Nothing here keeps state between calls.
"""
import numpy as np
import pyloudnorm as pyln
from numba import njit
from pedalboard import Limiter, Pedalboard, Reverb
from scipy.signal import butter, lfilter, sosfilt


# ── pitch and level ────────────────────────────────────────────────────────────
def hz(m):
    """MIDI note (int, float or array) → Hz."""
    return 440.0 * 2 ** ((np.asarray(m, dtype=float) - 69) / 12)


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


def rms_db(x):
    return 20 * np.log10(rms(x) + 1e-12)


def normalize(x, db=0.0, eps=1e-12):
    """Scale to an rms of `db` dBFS (over all samples and channels)."""
    return x / (rms(x) + eps) * 10 ** (db / 20)


def set_level(x, target_db, sr, n=None, lo=None, hi=None):
    """Scale x so the rms of its first n samples (mid channel, optionally band-limited) is target_db.
    Measuring a band keeps a stem's level about the part that matters (a kick's sub, a hat's top)."""
    m = x[:n].mean(axis=1) if x.ndim == 2 else x[:n]
    if lo or hi:
        m = filt(m, sr, lo, hi, order=4)
    return x * 10 ** ((target_db - rms_db(m)) / 20)


# ── placing sounds ─────────────────────────────────────────────────────────────
def put(buf, start, sig):
    """Mix sig into buf at sample `start`, cropped at the end of buf."""
    e = min(len(buf), start + len(sig))
    if e > start:
        buf[start:e] += sig[: e - start]


def pan(y, p):
    """Equal-power pan of a mono signal, p in −1 (left) … 1 (right), scalar or per sample → (n, 2)."""
    return np.stack([y * np.sqrt((1 - p) / 2), y * np.sqrt((1 + p) / 2)], 1)


def poisson_times(n, sr, rate, rng):
    """Sorted random sample positions, `rate` per second on average."""
    k = rng.poisson(rate * n / sr)
    return np.sort(rng.integers(0, n, k))


# ── noise and slow modulation ──────────────────────────────────────────────────
def pink(shape, rng):
    """Pink (−3 dB/oct) noise, Kellet-style IIR on white noise, rms ≈ 0.5."""
    w = rng.standard_normal(shape)
    return lfilter([0.049922035, -0.095993537, 0.050612699, -0.004408786],
                   [1, -2.494956002, 2.017265875, -0.522189400], w, axis=0) * 8


def brown(shape, rng):
    """Brown (−6 dB/oct) noise, a leaky integrator on white noise."""
    return lfilter([1], [1, -0.997], rng.standard_normal(shape), axis=0) * 0.08


def random_curve(n, sr, every_s, lo, hi, rng):
    """A slow random curve between lo and hi, one new point every `every_s` seconds, smoothed."""
    k = int(n / sr / every_s) + 3
    pts = rng.uniform(lo, hi, k)
    x = np.interp(np.arange(n) / sr / every_s, np.arange(k), pts)
    w = max(1, min(int(every_s * sr / 2), n))         # (capped: a curve shorter than the window)
    c = np.cumsum(np.concatenate([[0], x]))
    sm = (c[w:] - c[:-w]) / w
    return np.concatenate([sm, np.full(n - len(sm), sm[-1])])


# ── filters ────────────────────────────────────────────────────────────────────
def filt(x, sr, lo=None, hi=None, order=2):
    """Butterworth band-pass (lo and hi), high-pass (lo) or low-pass (hi), along axis 0."""
    if lo and hi:
        sos = butter(order, [lo, hi], "bandpass", fs=sr, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=sr, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=sr, output="sos")
    return sosfilt(sos, x, axis=0)


def bp_coefs(f, bw, sr):
    """RBJ constant-skirt band-pass biquad (b, a) at f Hz with bandwidth bw Hz (Q = f / bw)."""
    w0 = 2 * np.pi * f / sr
    alpha = np.sin(w0) * bw / (2 * f)
    a0 = 1 + alpha
    return np.array([alpha, 0, -alpha]) / a0, np.array([1, -2 * np.cos(w0) / a0, (1 - alpha) / a0])


@njit(cache=True)
def svf_lp(x, cutoff, res, sr):
    """TPT state-variable low-pass, per-sample cutoff (Hz), resonance 0–1."""
    y = np.empty_like(x)
    ic1 = 0.0
    ic2 = 0.0
    k = 2.0 - 1.9 * res
    for n in range(x.shape[0]):
        g = np.tan(np.pi * min(cutoff[n], sr * 0.45) / sr)
        a1 = 1.0 / (1.0 + g * (g + k))
        v3 = x[n] - ic2
        v1 = a1 * ic1 + g * a1 * v3
        v2 = ic2 + g * v1
        ic1 = 2.0 * v1 - ic1
        ic2 = 2.0 * v2 - ic2
        y[n] = v2
    return y


# ── oscillators ────────────────────────────────────────────────────────────────
@njit(cache=True)
def _polyblep(ph, dt):
    """PolyBLEP residual for a falling saw edge at phase 0/1 (0 away from the edge)."""
    if ph < dt:
        t = ph / dt
        return t + t - t * t - 1.0
    if ph > 1.0 - dt:
        t = (ph - 1.0) / dt
        return t * t + t + t + 1.0
    return 0.0


@njit(cache=True)
def blep_saw(freq, sr, ph0):
    """Band-limited saw from a per-sample frequency array (Hz), starting at phase ph0 (0–1)."""
    out = np.empty_like(freq)
    ph = ph0
    for n in range(freq.shape[0]):
        dt = freq[n] / sr
        out[n] = 2.0 * ph - 1.0 - _polyblep(ph, dt)
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return out


@njit(cache=True)
def blep_osc(freq, mix, pw, sr, ph0):
    """Band-limited saw/pulse blend: mix 0 = saw, 1 = pulse of width pw (a saw minus a shifted saw)."""
    out = np.empty_like(freq)
    ph = ph0
    for n in range(freq.shape[0]):
        dt = freq[n] / sr
        saw = 2.0 * ph - 1.0 - _polyblep(ph, dt)
        p2 = ph + (1.0 - pw)
        if p2 >= 1.0:
            p2 -= 1.0
        s2 = 2.0 * p2 - 1.0 - _polyblep(p2, dt)
        out[n] = (1.0 - mix) * saw + mix * (saw - s2) * 0.5
        ph += dt
        if ph >= 1.0:
            ph -= 1.0
    return out


# ── drive, delay, room, master ─────────────────────────────────────────────────
def asym_drive(x, drive, bias):
    """Asymmetric tanh saturation (even + odd harmonics), DC removed, peak-normalised."""
    y = np.tanh(drive * (x + bias)) - np.tanh(drive * bias)
    y = y - np.mean(y)
    return y / (np.abs(y).max() + 1e-9)


@njit(cache=True)
def pingpong(xl, xr, d_l, d_r, fb, damp):
    """Stereo cross-feedback delay with different L/R times (samples), one-pole damping in the loop."""
    n = xl.shape[0]
    L = np.zeros(n)
    R = np.zeros(n)
    lpL = 0.0
    lpR = 0.0
    for i in range(n):
        inL = xl[i] + (R[i - d_r] * fb if i >= d_r else 0.0)
        inR = xr[i] + (L[i - d_l] * fb if i >= d_l else 0.0)
        lpL += damp * (inL - lpL)
        lpR += damp * (inR - lpR)
        L[i] = lpL
        R[i] = lpR
    return L, R


def reverb(x, sr, room, wet, dry=1.0, damping=0.5, width=1.0):
    """Freeverb-style room (pedalboard) on a stereo (n, 2) float64 signal."""
    rv = Pedalboard([Reverb(room_size=room, damping=damping, wet_level=wet, dry_level=dry, width=width)])
    return rv(x.T.astype(np.float32), sr).T.astype(np.float64)


def master(raw, sr, lufs, ceiling_db=-1.0, release_ms=60, passes=3):
    """Gain + brickwall limiter to an integrated loudness. The limiter lowers loudness, so the gain
    is corrected a few times. Returns (mix float32 (n, 2), gain applied before the limiter)."""
    meter = pyln.Meter(sr)
    lim = Pedalboard([Limiter(threshold_db=ceiling_db, release_ms=release_ms)])
    gain = 10 ** ((lufs - meter.integrated_loudness(raw)) / 20)
    for _ in range(passes):
        mix = lim((raw * gain).T.astype(np.float32), sr).T
        gain *= 10 ** ((lufs - meter.integrated_loudness(mix)) / 20)
    return lim((raw * gain).T.astype(np.float32), sr).T, gain
