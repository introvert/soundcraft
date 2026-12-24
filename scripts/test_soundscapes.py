"""Fast checks for the polymeter soundscape pipeline (dsp, presets, hypno, textures, voices, evaluate_tracks).

    python3 -m pytest scripts/test_soundscapes.py -q

No long renders: a few seconds of audio per test, all in memory or under pytest's tmp_path.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dsp  # noqa: E402
import evaluate_tracks  # noqa: E402
import hypno  # noqa: E402
import presets  # noqa: E402
import textures  # noqa: E402
import voices  # noqa: E402

SR = 48000
ROOT = Path(__file__).resolve().parent.parent
NAMES = sorted(presets.VARIATIONS)


# ── dsp ────────────────────────────────────────────────────────────────────────
def sine(f, seconds=1.0, amp=1.0):
    return amp * np.sin(2 * np.pi * f * np.arange(int(seconds * SR)) / SR)


def test_hz():
    assert dsp.hz(69) == pytest.approx(440.0)
    assert dsp.hz(57) == pytest.approx(220.0)
    assert np.allclose(dsp.hz(np.array([60, 72])), [261.6256, 523.2511], atol=1e-3)


def test_levels():
    assert dsp.rms_db(sine(1000)) == pytest.approx(-3.01, abs=0.01)
    assert dsp.rms_db(np.zeros(100)) < -200
    assert dsp.rms_db(dsp.normalize(sine(300, amp=0.01), -20)) == pytest.approx(-20)
    x = np.stack([sine(100), sine(5000)], 1)
    assert dsp.rms_db(dsp.set_level(x, -30, SR).mean(1)) == pytest.approx(-30)
    # measured in a band: only the 5 kHz half counts
    y = dsp.set_level(x, -30, SR, lo=2000)
    assert dsp.rms_db(dsp.filt(y.mean(1), SR, lo=2000, order=4)) == pytest.approx(-30, abs=0.05)


def test_pan_and_put():
    y = sine(200, 0.1)
    for p in (-1, -0.3, 0, 0.8):
        st = dsp.pan(y, p)
        assert np.allclose(st[:, 0] ** 2 + st[:, 1] ** 2, y ** 2)     # equal power
    assert np.allclose(dsp.pan(y, 0)[:, 0], dsp.pan(y, 0)[:, 1])
    assert not dsp.pan(y, -1)[:, 1].any()
    buf = np.zeros(10)
    dsp.put(buf, 8, np.ones(5))
    dsp.put(buf, 12, np.ones(5))                                     # past the end: ignored
    assert buf.tolist() == [0] * 8 + [1, 1]


def test_filters():
    lo, hi = sine(100), sine(8000)
    assert dsp.rms_db(dsp.filt(hi, SR, hi=1000)) < -40
    assert dsp.rms_db(dsp.filt(lo, SR, hi=1000)) == pytest.approx(-3.01, abs=0.1)
    assert dsp.rms_db(dsp.filt(lo, SR, lo=1000)) < -40
    assert dsp.rms_db(dsp.filt(sine(1000), SR, 500, 2000)) == pytest.approx(-3.01, abs=0.3)
    # svf: passes far below the cutoff, cuts far above
    cut = np.full(SR, 1000.0)
    assert dsp.rms_db(dsp.svf_lp(lo, cut, 0.0, SR)) == pytest.approx(-3.01, abs=0.2)
    assert dsp.rms_db(dsp.svf_lp(hi, cut, 0.0, SR)) < -30
    # RBJ band-pass: unity at the centre
    b, a = dsp.bp_coefs(1000, 100, SR)
    from scipy.signal import freqz
    _, h = freqz(b, a, worN=[1000], fs=SR)
    assert abs(h[0]) == pytest.approx(1.0, abs=1e-6)


def test_oscillators():
    f = np.full(SR, 220.0)
    saw = dsp.blep_saw(f, SR, 0.0)
    assert np.abs(saw).max() < 1.1 and abs(saw.mean()) < 0.01
    assert np.allclose(dsp.blep_osc(f, 0.0, 0.5, SR, 0.0), saw)       # mix 0 is the plain saw
    spec = np.abs(np.fft.rfft(saw))
    assert np.argmax(spec) == 220                                     # 1 s → 1 Hz bins


def test_noise_and_curves():
    rng = np.random.default_rng(0)
    p = dsp.pink(SR * 4, rng)
    spec = np.abs(np.fft.rfft(p)) ** 2
    low, high = spec[100 * 4:200 * 4].mean(), spec[6400 * 4:12800 * 4].mean()
    assert 10 * np.log10(low / high) == pytest.approx(18, abs=3)      # −3 dB/oct over 6 octaves
    c = dsp.random_curve(SR * 10, SR, 2.0, 0.2, 0.9, rng)
    assert len(c) == SR * 10 and c.min() >= 0.2 and c.max() <= 0.9
    t = dsp.poisson_times(SR * 100, SR, 2.0, rng)
    assert np.all(np.diff(t) >= 0) and t.max() < SR * 100 and 140 < len(t) < 260


def test_asym_drive_and_pingpong():
    y = dsp.asym_drive(sine(50), 3.0, 0.4)
    assert np.abs(y).max() == pytest.approx(1.0) and abs(y.mean()) < 1e-9
    imp = np.zeros(1000)
    imp[0] = 1.0
    L, R = dsp.pingpong(imp, np.zeros(1000), 100, 300, 0.5, 1.0)
    assert L[0] == 1.0 and R[100] == pytest.approx(0.5) and L[400] == pytest.approx(0.25)


# ── presets ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("name", NAMES)
def test_preset_is_consistent(name):
    p = presets.build(name)
    C = p["cycle"]
    assert C in (5, 7) and p["windowSteps"] % C == 0
    assert 0 <= p["energy"] <= 10 and -24 < p["lufs"] < -8 and 40 <= p["bpm"] <= 160
    for w in p["harmony"]:
        assert len(w["bass"]) == 2 and len(w["fifth"]) == 2 and len(w["high"]) == 2 and w["chord"]
    for slot, idx, vel in p["bass"]["slots"]:
        assert 0 <= slot < C and idx in (0, 1) and 0 < vel <= 1
    if p["bass"].get("ghostEvery"):
        assert p["bass"]["ghostEvery"] % C == 0
    for slot, kind, vel in p["stab"]["slots"]:
        assert 0 <= slot < C and kind in ("chord", "root", "fifth") and 0 < vel <= 1
    for slot, idx, vel in p["high"]["slots"]:
        assert 0 <= slot < p["high"]["cycle"] and idx in (0, 1)
    for rules in (p["bass"].get("every", {}), p["stab"].get("every", {})):
        assert all(0 <= int(s) < C and n >= 2 for s, n in rules.items())
    bars = [b for b, _ in p["macro"]]
    assert bars == sorted(bars) and bars[0] == 0 and bars[-1] == presets.MACRO_BARS
    assert p["voices"]["stab"]["kind"] in ("saw", "mallet", "soft")
    if "texture" in p:
        assert p["texture"]["kind"] in textures.SCENES
    if "vox" in p:
        v = p["vox"]
        assert v["style"] in ("choir", "solo", "whisper") and set(v["vowels"]) <= set(voices.VOWELS[v["voice"]])
        assert hypno._vox_pitches(p["harmony"][0]["chord"], *v["range"])
    if not p["beats"]:
        layers = {k for _, ch in p["form"] for k in ch}
        assert layers <= {"tex", "pads", "bass", "stabs", "high", "vox", "perc", "air"}
        assert [f for f, _ in p["form"]] == sorted(f for f, _ in p["form"])


def test_presets_are_documented():
    table = (ROOT / "docs" / "soundscapes" / "README.md").read_text()
    assert set(re.findall(r"\| `(\w+)` \|", table)) == set(NAMES)


def test_build_beats_override():
    assert presets.build("dream_cycle")["beats"] and "form" not in presets.build("dream_cycle")
    nb = presets.build("dream_cycle", beats=False)
    assert not nb["beats"] and nb["form"] is presets.AUTO_FORM and nb["accents"] == presets.ACCENTS
    assert presets.build("jungle")["form"] is presets.THEME_FORM


# ── score ──────────────────────────────────────────────────────────────────────
def test_interlock_events():
    """The techno original: the stab rests on slot 0 where the bass lands, events follow the cycle,
    and the bass ghost note comes every 20 steps."""
    s = hypno.song("dream_cycle", minutes=1.0)
    C = s.piece["cycle"]
    bass, stabs = hypno.bass_events(s), hypno.stab_events(s)
    assert {k % C for k, *_ in stabs} <= {sl for sl, *_ in s.piece["stab"]["slots"]}
    assert all(k % C != 0 for k, *_ in stabs)
    assert any(k % C == 0 for k, *_ in bass)
    ghosts = [k for k, note, v in bass if v == 0.7 and k % C == 1]
    assert ghosts and all((k // C) % 4 == 3 for k in ghosts)
    # harmony changes every windowSteps
    assert s.window(0) is s.piece["harmony"][0] and s.window(s.piece["windowSteps"]) is s.piece["harmony"][1]


def test_form_gains_snap_to_realignment():
    """Layers only change during one realignment (lcm(C, 16) steps) after a snapped boundary."""
    s = hypno.song("still_water", minutes=2.0)
    R = 80                                                            # lcm(5, 16)
    starts = [int(round(f * s.n_bars * 16 / R)) * R for f, _ in s.piece["form"]]
    assert all(st % R == 0 for st in starts)
    for layer, curve in hypno.form_gains(s).items():
        assert curve.min() >= 0 and curve.max() <= 1, layer
        steps = np.flatnonzero(np.diff(curve)) / SR / s.step
        assert all(any(st - 0.01 <= k <= st + R for st in starts) for k in steps), layer


# ── renders ────────────────────────────────────────────────────────────────────
def check_render(r, minutes):
    assert r.mix.ndim == 2 and r.mix.shape[1] == 2
    assert abs(len(r.mix) / SR / 60 - minutes) < 0.05
    assert np.isfinite(r.mix).all() and np.abs(r.mix).max() <= 1.0
    for k, v in r.stems.items():
        assert v.shape == r.mix.shape and np.isfinite(v).all(), k
    assert r.sequence["bars"] >= 1


def test_render_with_beats():
    r = hypno.render("dream_cycle", minutes=0.12)
    check_render(r, 0.12)
    assert {"kick", "rumble", "hats", "bass", "stabs", "pads"} <= set(r.stems)
    import pyloudnorm as pyln
    assert pyln.Meter(SR).integrated_loudness(r.mix) == pytest.approx(r.sequence["lufs"], abs=1.0)


def test_render_tiny_has_no_nan():
    """Two bars: no kicks or hats at all; used to turn every stem into NaN."""
    r = hypno.render("dream_cycle", minutes=0.07)
    check_render(r, 0.06)


def test_render_beatless_theme_deterministic():
    a = hypno.render("rain_forest", minutes=0.1, seed=3)
    check_render(a, 0.1)
    assert {"tex", "vox", "air", "stabs"} <= set(a.stems) and "kick" not in a.stems
    b = hypno.render("rain_forest", minutes=0.1, seed=3)
    assert np.array_equal(a.mix, b.mix)


def test_write_and_cli_paths(tmp_path):
    r = hypno.render("glass_rain", minutes=0.08)
    hypno.write(r, tmp_path / "gr")
    seq = json.loads((tmp_path / "gr" / "sequence.json").read_text())
    assert seq["variation"] == "glass_rain" and seq["bars"] == r.sequence["bars"]
    assert seq["bassNotes"] == 0 and not (tmp_path / "gr" / "stems" / "bass.wav").exists()   # no bass in glass_rain
    y, sr = sf.read(tmp_path / "gr" / "mix.wav")
    assert sr == SR and y.shape == r.mix.shape


def test_textures_and_voices_shapes():
    rng = np.random.default_rng(1)
    for kind in ("rain", "wind", "night"):
        x = textures.render(kind, SR * 3, SR, rng)
        assert x.shape == (SR * 3, 2) and np.isfinite(x).all() and dsp.rms_db(x) == pytest.approx(0, abs=0.1)
    with pytest.raises(ValueError):
        textures.render("nowhere", SR, SR, rng)
    y = voices.sing(60, 1.0, SR, rng, "a", "tenor")
    assert y.ndim == 1 and np.isfinite(y).all() and dsp.rms_db(y) == pytest.approx(0, abs=0.1)
    c = voices.choir([57, 64], 1.0, SR, rng, "o", "alto", per_note=2)
    assert c.shape[1] == 2 and np.isfinite(c).all()


# ── evaluation ─────────────────────────────────────────────────────────────────
def test_evaluate_synthetic(tmp_path):
    """A 20 s click track in 5 against 16 at 120 BPM: the cycle shows at lag C, numbers are finite."""
    bpm, C = 120.0, 5
    step = 15.0 / bpm
    n = int(20 * SR)
    m = np.zeros(n)
    click = sine(2000, 0.03) * np.exp(-np.arange(int(0.03 * SR)) / SR / 0.005)
    for k in range(int(20 / step)):
        if k % C == 0:
            dsp.put(m, int(k * step * SR), click)
    m += 0.01 * np.random.default_rng(0).standard_normal(n)
    d = tmp_path / "t"
    (d / "stems").mkdir(parents=True)
    sf.write(d / "mix.wav", np.stack([m, m], 1) * 0.5, SR)
    sf.write(d / "stems" / "stabs.wav", np.stack([m, m], 1) * 0.5, SR)
    (d / "sequence.json").write_text(json.dumps({"bpm": bpm, "cycle": C, "energy": 3}))
    r = evaluate_tracks.evaluate(d)
    ac = r["cycleAc"]
    assert ac[C] > 0.3 and ac[4] < 0.1 and ac[16] < 0.1
    assert np.isfinite(r["entertainment"]) and 0 <= r["entertainment"] <= 10
    assert evaluate_tracks.label(r["entertainment"])
    assert evaluate_tracks.track_dir(str(d)) == d
