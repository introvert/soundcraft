"""Synthesised environments: rain, thunder, insects, birds, frogs, wind, waves, city. No samples.

Every function returns stereo float64 (n, 2). Components are balanced inside each environment;
the caller sets the environment's overall level. render(kind, n, sr, rng) builds a named scene.
"""
import numpy as np
from scipy.signal import lfilter, oaconvolve

from dsp import bp_coefs, brown, filt, normalize, pan, pink, poisson_times, put, random_curve, reverb
from voices import babble


# ── water ──────────────────────────────────────────────────────────────────────
def rain(n, sr, rng, intensity=1.0):
    """Steady rain: a hiss bed, thousands of tiny droplets, and a few bigger drops on leaves."""
    bed = filt(pink((n, 2), rng), sr, 350, 9000) * random_curve(n, sr, 12, 0.7, 1.0, rng)[:, None]
    drops = np.zeros((n, 2))
    t = np.arange(int(0.02 * sr)) / sr
    for f in (1900, 2700, 3500, 4400, 5600, 7000):
        kern = np.sin(2 * np.pi * f * (1 + 2 * t) * t) * np.exp(-t / rng.uniform(0.003, 0.006))
        for c in range(2):
            imp = np.zeros(n)
            idx = poisson_times(n, sr, 35 * intensity, rng)
            imp[idx] = rng.exponential(1.0, len(idx))
            drops[:, c] += oaconvolve(imp, kern)[:n]
    big = np.zeros((n, 2))
    tb = np.arange(int(0.08 * sr)) / sr
    for s in poisson_times(n, sr, 2.5 * intensity, rng):
        f0 = rng.uniform(700, 1300)
        y = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 1.4 * np.clip(tb / 0.03, 0, 1))) / sr) * np.exp(-tb / 0.018)
        put(big, s, pan(y * rng.uniform(0.3, 1.0), rng.uniform(-0.9, 0.9)))
    return normalize(bed) + normalize(drops, -6) + normalize(big, -14)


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
        y = filt(brown((d, 2), rng), sr, 25, rng.uniform(180, 320)) * env[:, None]
        put(out, pos, y * rng.uniform(0.4, 1.0))
        pos += int(rng.uniform(*every) * sr)
    return normalize(out) if np.any(out) else out


def waves(n, sr, rng, period=(7, 12)):
    """Ocean: overlapping swells that rise, break bright and wash back."""
    out = np.zeros((n, 2))
    pos = 0
    while pos < n:
        d = int(rng.uniform(9, 14) * sr)
        t = np.arange(d) / sr
        crest = rng.uniform(2.5, 4.0)
        env = np.where(t < crest, (t / crest) ** 2, np.exp(-(t - crest) / rng.uniform(2.0, 3.5)))
        low = filt(pink((d, 2), rng), sr, 40, 600) * env[:, None]
        high = filt(pink((d, 2), rng), sr, 1200, 7000) * (env ** 4)[:, None]
        put(out, pos, (low + 0.6 * high) * rng.uniform(0.6, 1.0))
        pos += int(rng.uniform(*period) * sr)
    return normalize(out)


# ── air ────────────────────────────────────────────────────────────────────────
def wind(n, sr, rng, strength=1.0):
    """Gusting wind: two noise bands with their own gusts, and a faint moving whistle."""
    g1 = random_curve(n, sr, 6, 0.2, 1.0, rng) ** 2
    g2 = random_curve(n, sr, 9, 0.1, 1.0, rng) ** 2
    low = filt(pink((n, 2), rng), sr, 120, 700) * g1[:, None]
    mid = filt(pink((n, 2), rng), sr, 700, 2600) * g2[:, None]
    # whistle: narrow band-pass whose centre drifts, block by block
    src = rng.standard_normal(n)
    y, blk, zi = np.zeros(n), int(0.1 * sr), np.zeros(2)
    fc = random_curve(n, sr, 7, 500, 1400, rng)
    for i in range(0, n, blk):
        b, a = bp_coefs(fc[i], fc[i] / 25, sr)                      # Q = 25
        y[i:i + blk], zi = lfilter(b, a, src[i:i + blk], zi=zi)
    whistle = pan(y * g2, 0.3)
    return (normalize(low) + normalize(mid, -4) + normalize(whistle, -16)) * strength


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
        y = np.sin(2 * np.pi * f * t) * gate * random_curve(n, sr, 20, 0.3, 1.0, rng)
        out += pan(y * rng.uniform(0.3, 1.0), rng.uniform(-0.9, 0.9))
    for _ in range(cicadas):
        env = np.zeros(n)
        pos = int(rng.uniform(0, 20) * sr)
        while pos < n:
            d = int(rng.uniform(10, 22) * sr)
            tt = np.arange(d) / sr
            e = np.clip(tt / 3, 0, 1) * np.clip((tt[-1] - tt) / 4, 0, 1)
            put(env, pos, e)
            pos += d + int(rng.uniform(5, 30) * sr)
        hiss = filt(rng.standard_normal(n), sr, 4200, 7800)
        buzz = hiss * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(90, 140) * t)) ** 2
        out += pan(buzz * env, rng.uniform(-0.7, 0.7)) * 0.6
    return normalize(out)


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
    for s in poisson_times(n, sr, rate, rng):
        species, base, place, lvl = pool[rng.integers(len(pool))]
        for r in range(int(rng.integers(1, 4))):            # a bird often repeats itself
            y = _bird_phrase(species, base, sr, rng)
            put(out, s + int(r * (len(y) / sr + rng.uniform(0.3, 1.2)) * sr), pan(y * lvl, place))
    out = filt(out, sr, 400, 9000)
    return normalize(reverb(out, sr, 0.75, 0.35)) if np.any(out) else out


def frogs(n, sr, rng, croakers=3, peepers=5):
    """Low croaks in slow groups, and a chorus of high peeps."""
    out = np.zeros((n, 2))
    for _ in range(croakers):
        carrier, pr, place = rng.uniform(300, 800), rng.uniform(22, 40), rng.uniform(-0.8, 0.8)
        pos = int(rng.uniform(0, 8) * sr)
        while pos < n:
            for _r in range(int(rng.integers(2, 6))):
                d = rng.uniform(0.2, 0.5)
                tt = np.arange(int(d * sr)) / sr
                pulses = (np.sin(np.pi * ((tt * pr) % 1)) ** 6) * np.sin(2 * np.pi * carrier * tt)
                put(out, pos, pan(pulses * np.sin(np.pi * tt / d), place))
                pos += int((d + rng.uniform(0.3, 0.7)) * sr)
            pos += int(rng.uniform(3, 15) * sr)
    for _ in range(peepers):
        f, per, place = rng.uniform(2400, 3200), rng.uniform(0.6, 1.2), rng.uniform(-0.9, 0.9)
        on = random_curve(n, sr, 15, -0.5, 1.0, rng).clip(0, 1)
        tt = np.arange(int(0.1 * sr)) / sr
        peep = np.sin(2 * np.pi * np.cumsum(f * (0.85 + 0.15 * tt / 0.1)) / sr) * np.sin(np.pi * tt / 0.1)
        for s in np.arange(rng.uniform(0, per) * sr, n, per * sr * rng.uniform(0.97, 1.03)).astype(int):
            if on[s] > 0.05:
                put(out, s, pan(peep * on[s] * 0.5, place))
    return normalize(out)


# ── city ───────────────────────────────────────────────────────────────────────
def _car(sr, rng):
    d = rng.uniform(4, 8)
    m = int(d * sr)
    t = np.arange(m) / sr
    env = np.exp(-((t - d / 2) / (d / 5)) ** 2)
    tyre = filt(pink(m, rng), sr, 300, 1800)
    f_eng = rng.uniform(55, 110) * (1 + 0.04 * np.tanh(-(t - d / 2) * 2))          # doppler
    ph = 2 * np.pi * np.cumsum(f_eng) / sr
    eng = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)
    y = (normalize(tyre) + normalize(eng, -6)) * env
    return pan(y, np.linspace(-0.9, 0.9, m) * (1 if rng.uniform() < 0.5 else -1))   # drives across


def _horn(sr, rng):
    d = rng.uniform(0.2, 0.8)
    t = np.arange(int(d * sr)) / sr
    f = rng.uniform(330, 480)
    y = sum(np.sin(2 * np.pi * f * r * k * t) / k for r in (1.0, 1.26) for k in range(1, 8))
    y = filt(y * np.clip(t / 0.02, 0, 1) * np.clip((d - t) / 0.05, 0, 1), sr, hi=1800)
    if rng.uniform() < 0.35:                                                        # double honk
        y = np.concatenate([y, np.zeros(int(0.12 * sr)), y[: len(y) // 2]])
    return pan(y, rng.uniform(-0.8, 0.8))


def _siren(sr, rng):
    d = rng.uniform(12, 22)
    t = np.arange(int(d * sr)) / sr
    f = 650 + 600 * (0.5 + 0.5 * np.sin(2 * np.pi * t / rng.uniform(3, 5)))
    y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.sin(np.pi * t / d) ** 2
    return pan(filt(y, sr, hi=2000), rng.uniform(-0.6, 0.6))


def _clank(sr, rng):
    t = np.arange(int(0.6 * sr)) / sr
    f = rng.uniform(300, 900)
    y = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (0.25 * dk))
            for r, a, dk in ((1, 1, 1), (2.76, 0.5, 0.5), (5.4, 0.3, 0.3), (8.9, 0.2, 0.2)))
    return pan(y * np.minimum(1, t / 0.001), rng.uniform(-0.9, 0.9))


def city(n, sr, rng, busy=1.0, crowd=True):
    """Street from a window: traffic bed, passing cars, horns, far sirens, clatter, a murmuring crowd."""
    bed = filt(brown((n, 2), rng), sr, 30, 300) + 0.3 * filt(pink((n, 2), rng), sr, 300, 2000)
    bed *= random_curve(n, sr, 15, 0.6, 1.0, rng)[:, None]
    ev = np.zeros((n, 2))
    for s in poisson_times(n, sr, 0.18 * busy, rng):
        put(ev, s, _car(sr, rng) * rng.uniform(0.3, 1.0))
    hn = np.zeros((n, 2))
    for s in poisson_times(n, sr, 0.05 * busy, rng):
        put(hn, s, _horn(sr, rng) * rng.uniform(0.2, 1.0))
    sn = np.zeros((n, 2))
    for s in poisson_times(n, sr, 0.006 * busy, rng):
        put(sn, s, _siren(sr, rng))
    cl = np.zeros((n, 2))
    for s in poisson_times(n, sr, 0.06 * busy, rng):
        put(cl, s, _clank(sr, rng) * rng.uniform(0.2, 1.0))
    out = normalize(bed) + normalize(ev, -3) + (normalize(hn, -10) if np.any(hn) else 0) \
        + (normalize(sn, -20) if np.any(sn) else 0) + (normalize(cl, -18) if np.any(cl) else 0)
    if crowd:
        out = out + normalize(babble(n, sr, rng, voices=int(8 + 6 * busy)), -5)
    return normalize(reverb(out, sr, 0.7, 0.3, damping=0.6))


# ── scenes ─────────────────────────────────────────────────────────────────────
SCENES = ("rain", "rainforest", "jungle", "night", "wind", "ocean", "city", "city_chaos", "city_rain")


def _blend(*parts):
    """(signal, dB) parts, each normalised to its level against the others, then the sum normalised."""
    return normalize(sum(normalize(x, db) for x, db in parts))


def render(kind, n, sr, rng):
    """A named scene (one of SCENES), stereo (n, 2) at 0 dBFS rms."""
    if kind == "rain":
        return normalize(rain(n, sr, rng))
    if kind == "rainforest":            # steady rain, far birds, a few peepers, distant thunder
        return _blend((rain(n, sr, rng, 0.8), 0), (birds(n, sr, rng, 0.08), -9), (frogs(n, sr, rng, 1, 5), -14),
                      (thunder(n, sr, rng), -4))
    if kind == "jungle":                # dense: insects, many birds, frogs, a humid low hiss
        humid = filt(pink((n, 2), rng), sr, 150, 2500)
        return _blend((insects(n, sr, rng, 5, 2), 0),
                      (birds(n, sr, rng, 0.35, ("whistle", "chirp", "trill", "whoop", "call"), 10), 1),
                      (frogs(n, sr, rng, 3, 4), -8), (humid, -14))
    if kind == "night":                 # crickets, frogs, a little wind
        return _blend((insects(n, sr, rng, 6, 0), 0), (frogs(n, sr, rng, 2, 6), -4), (wind(n, sr, rng), -14))
    if kind == "wind":
        return normalize(wind(n, sr, rng))
    if kind == "ocean":
        return _blend((waves(n, sr, rng), 0), (wind(n, sr, rng, 0.5), -12))
    if kind == "city":
        return city(n, sr, rng, busy=1.0)
    if kind == "city_chaos":
        return city(n, sr, rng, busy=1.8)
    if kind == "city_rain":             # a quieter street in the rain
        return _blend((city(n, sr, rng, busy=0.6), 0), (rain(n, sr, rng, 0.7), -2))
    raise ValueError(f"unknown texture {kind}")
