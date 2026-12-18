"""Synthesised environments: rain, thunder, insects, birds, frogs, wind, waves, city. No samples.

Every function returns stereo float64 (n, 2). Components are balanced inside each environment;
the caller sets the environment's overall level. render(kind, n, sr, rng) builds a named scene.
"""
import numpy as np
from pedalboard import Pedalboard, Reverb
from scipy.signal import butter, lfilter, oaconvolve, sosfilt

from voices import babble


# ── helpers ────────────────────────────────────────────────────────────────────
def _f(x, sr, lo=None, hi=None, order=2):
    if lo and hi:
        sos = butter(order, [lo, hi], "bandpass", fs=sr, output="sos")
    elif lo:
        sos = butter(order, lo, "highpass", fs=sr, output="sos")
    else:
        sos = butter(order, hi, "lowpass", fs=sr, output="sos")
    return sosfilt(sos, x, axis=0)


def _pink(shape, rng):
    w = rng.standard_normal(shape)
    return lfilter([0.049922035, -0.095993537, 0.050612699, -0.004408786],
                   [1, -2.494956002, 2.017265875, -0.522189400], w, axis=0) * 8


def _brown(shape, rng):
    return lfilter([1], [1, -0.997], rng.standard_normal(shape), axis=0) * 0.08


def _smooth(n, sr, every_s, lo, hi, rng):
    """A slow random curve between lo and hi, one new point every `every_s` seconds."""
    k = int(n / sr / every_s) + 3
    pts = rng.uniform(lo, hi, k)
    x = np.interp(np.arange(n) / sr / every_s, np.arange(k), pts)
    w = max(1, int(every_s * sr / 2))
    c = np.cumsum(np.concatenate([[0], x]))
    sm = (c[w:] - c[:-w]) / w
    return np.concatenate([sm, np.full(n - len(sm), sm[-1])])


def _norm(x, db=0.0):
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12) * 10 ** (db / 20)


def _pan(y, p):
    return np.stack([y * np.sqrt((1 - p) / 2), y * np.sqrt((1 + p) / 2)], 1)


def _put(buf, start, sig):
    if start >= len(buf):
        return
    e = min(len(buf), start + len(sig))
    buf[start:e] += sig[: e - start]


def _poisson_times(n, sr, rate, rng):
    k = rng.poisson(rate * n / sr)
    return np.sort(rng.integers(0, n, k))


def _space(x, sr, room, wet, damping=0.5):
    return Pedalboard([Reverb(room_size=room, damping=damping, wet_level=wet, dry_level=1.0, width=1.0)])(
        x.T.astype(np.float32), sr).T.astype(np.float64)


# ── water ──────────────────────────────────────────────────────────────────────
def rain(n, sr, rng, intensity=1.0):
    """Steady rain: a hiss bed, thousands of tiny droplets, and a few bigger drops on leaves."""
    bed = _f(_pink((n, 2), rng), sr, 350, 9000) * _smooth(n, sr, 12, 0.7, 1.0, rng)[:, None]
    drops = np.zeros((n, 2))
    t = np.arange(int(0.02 * sr)) / sr
    for f in (1900, 2700, 3500, 4400, 5600, 7000):
        kern = np.sin(2 * np.pi * f * (1 + 2 * t) * t) * np.exp(-t / rng.uniform(0.003, 0.006))
        for c in range(2):
            imp = np.zeros(n)
            idx = _poisson_times(n, sr, 35 * intensity, rng)
            imp[idx] = rng.exponential(1.0, len(idx))
            drops[:, c] += oaconvolve(imp, kern)[:n]
    big = np.zeros((n, 2))
    tb = np.arange(int(0.08 * sr)) / sr
    for s in _poisson_times(n, sr, 2.5 * intensity, rng):
        f0 = rng.uniform(700, 1300)
        y = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.4 * np.clip(tb / 0.03, 0, 1))) / sr) * np.exp(-tb / 0.018)
        _put(big, s, _pan(y * rng.uniform(0.3, 1.0), rng.uniform(-0.9, 0.9)))
    return _norm(bed) + _norm(drops, -6) + _norm(big, -14)


def thunder(n, sr, rng, every=(70, 160)):
    """Distant rolling thunder, a few times per ten minutes."""
    out = np.zeros((n, 2))
    pos = int(rng.uniform(20, every[0]) * sr)
    while pos < n:
        d = int(rng.uniform(7, 12) * sr)
        t = np.arange(d) / sr
        env = np.zeros(d)
        for _ in range(int(rng.integers(2, 5))):                   # several rolls
            c, w = rng.uniform(0.5, 4.0), rng.uniform(0.6, 1.8)
            env += rng.uniform(0.4, 1.0) * np.exp(-((t - c) / w) ** 2)
        env *= np.exp(-t / 5)
        y = _f(_brown((d, 2), rng), sr, 25, rng.uniform(180, 320)) * env[:, None]
        _put(out, pos, y * rng.uniform(0.4, 1.0))
        pos += int(rng.uniform(*every) * sr)
    return _norm(out) if np.any(out) else out


def waves(n, sr, rng, period=(7, 12)):
    """Ocean: overlapping swells that rise, break bright and wash back."""
    out = np.zeros((n, 2))
    pos = 0
    while pos < n:
        d = int(rng.uniform(9, 14) * sr)
        t = np.arange(d) / sr
        crest = rng.uniform(2.5, 4.0)
        env = np.where(t < crest, (t / crest) ** 2, np.exp(-(t - crest) / rng.uniform(2.0, 3.5)))
        low = _f(_pink((d, 2), rng), sr, 40, 600) * env[:, None]
        high = _f(_pink((d, 2), rng), sr, 1200, 7000) * (env ** 4)[:, None]
        _put(out, pos, (low + 0.6 * high) * rng.uniform(0.6, 1.0))
        pos += int(rng.uniform(*period) * sr)
    return _norm(out)


# ── air ────────────────────────────────────────────────────────────────────────
def wind(n, sr, rng, strength=1.0):
    """Gusting wind: two noise bands with their own gusts, and a faint moving whistle."""
    g1 = _smooth(n, sr, 6, 0.2, 1.0, rng) ** 2
    g2 = _smooth(n, sr, 9, 0.1, 1.0, rng) ** 2
    low = _f(_pink((n, 2), rng), sr, 120, 700) * g1[:, None]
    mid = _f(_pink((n, 2), rng), sr, 700, 2600) * g2[:, None]
    # whistle: narrow band-pass whose centre drifts, block by block
    src = rng.standard_normal(n)
    y, blk, zi = np.zeros(n), int(0.1 * sr), np.zeros(2)
    fc = _smooth(n, sr, 7, 500, 1400, rng)
    for i in range(0, n, blk):
        f = fc[i]
        w0 = 2 * np.pi * f / sr
        al = np.sin(w0) / (2 * 25)
        b = np.array([al, 0, -al]) / (1 + al)
        a = np.array([1, -2 * np.cos(w0) / (1 + al), (1 - al) / (1 + al)])
        y[i:i + blk], zi = lfilter(b, a, src[i:i + blk], zi=zi)
    whistle = _pan(y * g2, 0.3)
    return (_norm(low) + _norm(mid, -4) + _norm(whistle, -16)) * strength


# ── creatures ──────────────────────────────────────────────────────────────────
def insects(n, sr, rng, crickets=4, cicadas=0):
    """Crickets (chirps of pulses on a high carrier) and cicadas (buzzing swells)."""
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    for _ in range(crickets):
        f, period = rng.uniform(3800, 5200), rng.uniform(0.45, 1.1)
        pulses, rate = int(rng.integers(2, 5)), rng.uniform(25, 40)
        ph = (t + rng.uniform(0, period)) % period
        gate = (ph < pulses / rate) * np.sin(np.pi * ((ph * rate) % 1)) ** 2
        y = np.sin(2 * np.pi * f * t) * gate * _smooth(n, sr, 20, 0.3, 1.0, rng)
        out += _pan(y * rng.uniform(0.3, 1.0), rng.uniform(-0.9, 0.9))
    for _ in range(cicadas):
        env = np.zeros(n)
        pos = int(rng.uniform(0, 20) * sr)
        while pos < n:
            d = int(rng.uniform(10, 22) * sr)
            tt = np.arange(d) / sr
            e = np.clip(tt / 3, 0, 1) * np.clip((tt[-1] - tt) / 4, 0, 1)
            _put(env, pos, e)
            pos += d + int(rng.uniform(5, 30) * sr)
        buzz = _f(rng.standard_normal(n), sr, 4200, 7800) * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(90, 140) * t)) ** 2
        out += _pan(buzz * env, rng.uniform(-0.7, 0.7)) * 0.6
    return _norm(out)


def _bird_phrase(species, base, sr, rng):
    notes = []
    if species == "whistle":                 # 2–4 clear glides
        for _ in range(int(rng.integers(2, 5))):
            d = rng.uniform(0.15, 0.4)
            f0, f1 = base * rng.uniform(0.8, 1.3), base * rng.uniform(0.8, 1.3)
            notes.append((d, lambda tt, d=d, f0=f0, f1=f1: f0 + (f1 - f0) * tt / d, 0.05, rng.uniform(0.04, 0.12)))
    elif species == "chirp":                 # a run of quick down-sweeps
        for _ in range(int(rng.integers(3, 9))):
            d = rng.uniform(0.03, 0.06)
            notes.append((d, lambda tt, d=d: base * 1.6 - base * 0.8 * tt / d, 0.0, rng.uniform(0.05, 0.1)))
    elif species == "trill":                 # one fast warble
        d = rng.uniform(0.6, 1.5)
        r = rng.uniform(25, 40)
        notes.append((d, lambda tt: base + 0.15 * base * np.sin(2 * np.pi * r * tt), 0.1, 0.0))
    elif species == "whoop":                 # rising glides, each a little higher
        for i in range(int(rng.integers(2, 5))):
            d = rng.uniform(0.3, 0.5)
            lo = base * 0.25 * (1 + 0.12 * i)
            notes.append((d, lambda tt, d=d, lo=lo: lo * (1 + 1.6 * (tt / d) ** 1.5), 0.3, rng.uniform(0.15, 0.3)))
    elif species == "call":                  # two notes falling a third, soft and hollow
        for f in (base * 0.3, base * 0.3 / 1.19):
            notes.append((0.28, lambda tt, f=f: np.full_like(tt, f), 0.25, 0.12))
    out = []
    for d, ftraj, harm, gap in notes:
        tt = np.arange(int(d * sr)) / sr
        ph = 2 * np.pi * np.cumsum(ftraj(tt)) / sr
        y = np.sin(ph) + harm * np.sin(2 * ph) + harm * 0.4 * np.sin(3 * ph)
        out += [y * np.sin(np.pi * tt / d) ** 1.5, np.zeros(int(gap * sr))]
    return np.concatenate(out)


def birds(n, sr, rng, rate=0.2, palette=("whistle", "chirp", "trill", "call"), individuals=7):
    """A few individual birds, each with its own song and place, singing on and off."""
    out = np.zeros((n, 2))
    pool = [(palette[rng.integers(len(palette))], rng.uniform(1800, 4200), rng.uniform(-0.9, 0.9),
             rng.uniform(0.25, 1.0)) for _ in range(individuals)]
    for s in _poisson_times(n, sr, rate, rng):
        species, base, pan, lvl = pool[rng.integers(len(pool))]
        for r in range(int(rng.integers(1, 4))):            # a bird often repeats itself
            y = _bird_phrase(species, base, sr, rng)
            _put(out, s + int(r * (len(y) / sr + rng.uniform(0.3, 1.2)) * sr), _pan(y * lvl, pan))
    out = _f(out, sr, 400, 9000)
    return _norm(_space(out, sr, 0.75, 0.35)) if np.any(out) else out


def frogs(n, sr, rng, croakers=3, peepers=5):
    """Low croaks in slow groups, and a chorus of high peeps."""
    out = np.zeros((n, 2))
    for _ in range(croakers):
        carrier, pr, pan = rng.uniform(300, 800), rng.uniform(22, 40), rng.uniform(-0.8, 0.8)
        pos = int(rng.uniform(0, 8) * sr)
        while pos < n:
            for _r in range(int(rng.integers(2, 6))):
                d = rng.uniform(0.2, 0.5)
                tt = np.arange(int(d * sr)) / sr
                pulses = (np.sin(np.pi * ((tt * pr) % 1)) ** 6) * np.sin(2 * np.pi * carrier * tt)
                _put(out, pos, _pan(pulses * np.sin(np.pi * tt / d), pan))
                pos += int((d + rng.uniform(0.3, 0.7)) * sr)
            pos += int(rng.uniform(3, 15) * sr)
    for _ in range(peepers):
        f, per, pan = rng.uniform(2400, 3200), rng.uniform(0.6, 1.2), rng.uniform(-0.9, 0.9)
        on = _smooth(n, sr, 15, -0.5, 1.0, rng).clip(0, 1)
        tt = np.arange(int(0.1 * sr)) / sr
        peep = np.sin(2 * np.pi * np.cumsum(f * (0.85 + 0.15 * tt / 0.1)) / sr) * np.sin(np.pi * tt / 0.1)
        for s in np.arange(rng.uniform(0, per) * sr, n, per * sr * rng.uniform(0.97, 1.03)).astype(int):
            if on[s] > 0.05:
                _put(out, s, _pan(peep * on[s] * 0.5, pan))
    return _norm(out)


# ── city ───────────────────────────────────────────────────────────────────────
def _car(sr, rng):
    d = rng.uniform(4, 8)
    m = int(d * sr)
    t = np.arange(m) / sr
    env = np.exp(-((t - d / 2) / (d / 5)) ** 2)
    tyre = _f(_pink(m, rng), sr, 300, 1800)
    f_eng = rng.uniform(55, 110) * (1 + 0.04 * np.tanh(-(t - d / 2) * 2))          # doppler
    ph = 2 * np.pi * np.cumsum(f_eng) / sr
    eng = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
    y = (_norm(tyre) + _norm(eng, -6)) * env
    pan = np.linspace(-0.9, 0.9, m) * (1 if rng.uniform() < 0.5 else -1)
    return np.stack([y * np.sqrt((1 - pan) / 2), y * np.sqrt((1 + pan) / 2)], 1)


def _horn(sr, rng):
    d = rng.uniform(0.2, 0.8)
    t = np.arange(int(d * sr)) / sr
    f = rng.uniform(330, 480)
    y = sum(np.sin(2 * np.pi * f * r * k * t) / k for r in (1.0, 1.26) for k in range(1, 8))
    y = _f(y * np.clip(t / 0.02, 0, 1) * np.clip((d - t) / 0.05, 0, 1), sr, hi=1800)
    if rng.uniform() < 0.35:                                                        # double honk
        y = np.concatenate([y, np.zeros(int(0.12 * sr)), y[: len(y) // 2]])
    return _pan(y, rng.uniform(-0.8, 0.8))


def _siren(sr, rng):
    d = rng.uniform(12, 22)
    t = np.arange(int(d * sr)) / sr
    f = 650 + 600 * (0.5 + 0.5 * np.sin(2 * np.pi * t / rng.uniform(3, 5)))
    y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.sin(np.pi * t / d) ** 2
    return _pan(_f(y, sr, hi=2000), rng.uniform(-0.6, 0.6))


def _clank(sr, rng):
    t = np.arange(int(0.6 * sr)) / sr
    f = rng.uniform(300, 900)
    y = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (0.25 * dk))
            for r, a, dk in ((1, 1, 1), (2.76, 0.5, 0.5), (5.4, 0.3, 0.3), (8.9, 0.2, 0.2)))
    return _pan(y * np.minimum(1, t / 0.001), rng.uniform(-0.9, 0.9))


def city(n, sr, rng, busy=1.0, crowd=True):
    """Street from a window: traffic bed, passing cars, horns, far sirens, clatter, a murmuring crowd."""
    bed = _f(_brown((n, 2), rng), sr, 30, 300) + 0.3 * _f(_pink((n, 2), rng), sr, 300, 2000)
    bed *= _smooth(n, sr, 15, 0.6, 1.0, rng)[:, None]
    ev = np.zeros((n, 2))
    for s in _poisson_times(n, sr, 0.18 * busy, rng):
        _put(ev, s, _car(sr, rng) * rng.uniform(0.3, 1.0))
    hn = np.zeros((n, 2))
    for s in _poisson_times(n, sr, 0.05 * busy, rng):
        _put(hn, s, _horn(sr, rng) * rng.uniform(0.2, 1.0))
    sn = np.zeros((n, 2))
    for s in _poisson_times(n, sr, 0.006 * busy, rng):
        _put(sn, s, _siren(sr, rng))
    cl = np.zeros((n, 2))
    for s in _poisson_times(n, sr, 0.06 * busy, rng):
        _put(cl, s, _clank(sr, rng) * rng.uniform(0.2, 1.0))
    out = _norm(bed) + _norm(ev, -3) + (_norm(hn, -10) if np.any(hn) else 0) \
        + (_norm(sn, -20) if np.any(sn) else 0) + (_norm(cl, -18) if np.any(cl) else 0)
    if crowd:
        out = out + _norm(babble(n, sr, rng, voices=int(8 + 6 * busy)), -5)
    return _norm(_space(out, sr, 0.7, 0.3, damping=0.6))


# ── scenes ─────────────────────────────────────────────────────────────────────
def render(kind, n, sr, rng):
    if kind == "rain":
        return _norm(rain(n, sr, rng))
    if kind == "rainforest":
        return _norm(_norm(rain(n, sr, rng, 0.8)) + _norm(birds(n, sr, rng, 0.08), -9)
                     + _norm(frogs(n, sr, rng, 1, 5), -14) + _norm(thunder(n, sr, rng), -4))
    if kind == "jungle":
        humid = _f(_pink((n, 2), rng), sr, 150, 2500)
        return _norm(_norm(insects(n, sr, rng, 5, 2)) + _norm(birds(n, sr, rng, 0.35,
                     ("whistle", "chirp", "trill", "whoop", "call"), 10), 1) + _norm(frogs(n, sr, rng, 3, 4), -8)
                     + _norm(humid, -14))
    if kind == "night":
        return _norm(_norm(insects(n, sr, rng, 6, 0)) + _norm(frogs(n, sr, rng, 2, 6), -4) + _norm(wind(n, sr, rng), -14))
    if kind == "wind":
        return _norm(wind(n, sr, rng))
    if kind == "ocean":
        return _norm(_norm(waves(n, sr, rng)) + _norm(wind(n, sr, rng, 0.5), -12))
    if kind == "city":
        return city(n, sr, rng, busy=1.0)
    if kind == "city_chaos":
        return city(n, sr, rng, busy=1.8)
    if kind == "city_rain":
        return _norm(_norm(city(n, sr, rng, busy=0.6)) + _norm(rain(n, sr, rng, 0.7), -2))
    raise ValueError(f"unknown texture {kind}")
