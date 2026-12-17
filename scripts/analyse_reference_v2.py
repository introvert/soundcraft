"""Deeper reference analysis: drum sub-stems, MIDI transcription, exact cycle search, plots.

    <bp-venv>/bin/python scripts/analyse_reference_v2.py reference/<id> [--stems htdemucs_ft]

Needs Basic Pitch (Python 3.10/3.11: `uv venv -p 3.11 && uv pip install "basic-pitch[onnx]" matplotlib`).
Reads <dir>/source.wav and <dir>/<stems>/source/{drums,bass,other}.wav. Writes <dir>/v2/:

  drums_kick.wav, drums_perc.wav, drums_hats.wav   NMF split of the drum stem (soft masks)
  bass.mid, other.mid                              Basic Pitch transcription, quantised to the kick grid
  drums_grid.png        every bar × 16 steps per drum part: how the groove changes over the track
  bass_roll.png, other_roll.png   piano rolls of a representative 16 bars, bar lines and beats
  spectrograms.png      each stem over the whole track (filter movement, arrangement)
  report.json           steps, notes, exact repetition periods per section
"""
import argparse
import json
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

SR = 22050
HOP = 256


def load(p, sr=SR):
    y, s = sf.read(str(p), dtype="float32")
    y = y.mean(axis=1) if y.ndim == 2 else y
    return librosa.resample(y, orig_sr=s, target_sr=sr) if s != sr else y


# ── grid: follow the kick ─────────────────────────────────────────────────────
def kick_grid(drums, bpm_guess=136.0):
    S = np.abs(librosa.stft(drums, n_fft=2048, hop_length=HOP))
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    env = librosa.onset.onset_strength(S=librosa.amplitude_to_db(S[(f >= 30) & (f < 120)]), sr=SR, hop_length=HOP)
    on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP, units="time")
    tempo = float(np.atleast_1d(librosa.beat.tempo(onset_envelope=env, sr=SR, hop_length=HOP, start_bpm=bpm_guess))[0])
    period, t, beats = 60.0 / tempo, float(on[0]), []
    dur = len(drums) / SR
    while t < dur:
        near = on[np.abs(on - t) < period / 12]
        if len(near):
            t = float(near[np.argmin(np.abs(near - t))])
            if beats:
                period = 0.9 * period + 0.1 * float(np.clip(t - beats[-1], period * 0.9, period * 1.1))
        beats.append(t)
        t += period
    beats = np.array(beats)
    grid = np.concatenate([a + (b - a) * np.arange(4) / 4 for a, b in zip(beats[:-1], beats[1:])])
    et = librosa.times_like(env, sr=SR, hop_length=HOP)
    k = np.interp(grid, et, env)
    phase = int(np.argmax([k[p * 4::16].mean() for p in range(4)]))
    grid = grid[phase * 4:]
    return grid, 60.0 / float(np.median(np.diff(beats)))


def to_step(t, grid):
    i = np.searchsorted(grid, t)
    i = np.clip(i, 1, len(grid) - 1)
    return np.where(np.abs(grid[i - 1] - t) <= np.abs(grid[i] - t), i - 1, i)


# ── drums: NMF into parts ─────────────────────────────────────────────────────
def split_drums(drums, out_dir, n_comp=10):
    D = librosa.stft(drums, n_fft=2048, hop_length=HOP)
    S = np.abs(D)
    W, H = librosa.decompose.decompose(S, n_components=n_comp, sort=True, max_iter=400, random_state=0)
    f = librosa.fft_frequencies(sr=SR, n_fft=2048)
    cents = (W * f[:, None]).sum(0) / (W.sum(0) + 1e-9)
    groups = {"kick": cents < 250, "perc": (cents >= 250) & (cents < 4500), "hats": cents >= 4500}
    recon = W @ H + 1e-9
    parts, acts = {}, {}
    for name, m in groups.items():
        if not m.any():
            continue
        mask = (W[:, m] @ H[m]) / recon
        y = librosa.istft(D * mask, hop_length=HOP, length=len(drums))
        sf.write(out_dir / f"drums_{name}.wav", y, SR, subtype="PCM_24")
        parts[name] = y
        acts[name] = H[m].sum(0)
    return parts, acts, cents


def step_hits(y, grid, lo=None, hi=None):
    """Per-step onset strength (0–1) of a part."""
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
    t = librosa.times_like(env, sr=SR, hop_length=HOP)
    v = np.array([env[(t >= g - 0.025) & (t < g + 0.035)].max(initial=0) for g in grid])
    return v / (np.percentile(v, 99) + 1e-9)


# ── transcription ─────────────────────────────────────────────────────────────
def transcribe(wav, midi_out, grid, fmin, fmax, onset_thr=0.5, frame_thr=0.3):
    from basic_pitch.inference import predict
    _, midi, notes = predict(str(wav), onset_threshold=onset_thr, frame_threshold=frame_thr,
                             minimum_note_length=40, minimum_frequency=fmin, maximum_frequency=fmax,
                             melodia_trick=True)
    midi.write(str(midi_out))
    out = []
    for start, end, pitch, amp, _ in notes:
        s = int(to_step(start, grid))
        e = max(s + 1, int(to_step(end, grid)))
        out.append({"step": s, "len": e - s, "pitch": int(pitch), "vel": round(float(amp), 2),
                    "offsetMs": round(1000 * (start - grid[min(s, len(grid) - 1)]), 1)})
    return sorted(out, key=lambda n: (n["step"], n["pitch"]))


def step_sequence(notes, n_steps, mono=True):
    """One symbol per step: the loudest note starting there (or None)."""
    seq = [None] * n_steps
    best = [0.0] * n_steps
    for n in notes:
        if n["step"] < n_steps and n["vel"] > best[n["step"]]:
            seq[n["step"]], best[n["step"]] = n["pitch"], n["vel"]
    return seq


def exact_period(seq, a, b, max_p=160, pitch=True):
    """The smallest period P whose shifted sequence matches best in steps [a, b).
    Returns [(P, match ratio)], best first. pitch=False compares rhythm only."""
    seg = seq[a:b]
    res = []
    for p in range(2, min(max_p, (b - a) // 2)):
        x, y = seg[:-p], seg[p:]
        if pitch:
            both = [(u, v) for u, v in zip(x, y) if u is not None or v is not None]
            m = sum(u == v for u, v in both) / max(1, len(both))
        else:
            both = [(u, v) for u, v in zip(x, y) if u is not None or v is not None]
            m = sum((u is None) == (v is None) for u, v in both) / max(1, len(both))
        res.append((p, round(m, 3)))
    res.sort(key=lambda r: (-r[1], r[0]))
    # prefer the shortest period within 2% of the best (multiples match equally well)
    top = res[0][1]
    short = min((r for r in res if r[1] >= top - 0.02), key=lambda r: r[0])
    return [short] + [r for r in res[:6] if r != short][:5]


# ── plots ─────────────────────────────────────────────────────────────────────
def plot_drum_grid(hits, n_bars, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(hits), figsize=(4 * len(hits), 12), sharey=True)
    for ax, (name, v) in zip(axes, hits.items()):
        g = v[: n_bars * 16].reshape(n_bars, 16)
        ax.imshow(np.clip(g, 0, 1), aspect="auto", cmap="magma", interpolation="nearest")
        ax.set_title(name)
        ax.set_xticks(range(0, 16, 4), ["1", "2", "3", "4"])
        ax.set_xlabel("beat")
    axes[0].set_ylabel("bar")
    fig.suptitle("drum parts: every bar (rows) × 16 steps")
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def plot_roll(notes, a_step, n_steps, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sel = [n for n in notes if a_step <= n["step"] < a_step + n_steps]
    if not sel:
        return
    lo, hi = min(n["pitch"] for n in sel) - 2, max(n["pitch"] for n in sel) + 2
    fig, ax = plt.subplots(figsize=(18, 0.22 * (hi - lo) + 2))
    for n in sel:
        ax.add_patch(plt.Rectangle((n["step"] - a_step, n["pitch"] - 0.4), n["len"], 0.8,
                                   color=plt.cm.viridis(min(1, n["vel"] * 1.5))))
    for s in range(0, n_steps + 1):
        ax.axvline(s, color="k", lw=1.5 if s % 16 == 0 else 0.6 if s % 4 == 0 else 0.15, alpha=0.6)
    ax.set_xlim(0, n_steps)
    ax.set_ylim(lo, hi)
    ax.set_yticks(range(lo, hi + 1), [librosa.midi_to_note(p, unicode=False) for p in range(lo, hi + 1)], fontsize=7)
    ax.set_xticks(range(0, n_steps, 16), [f"bar {a_step // 16 + i + 1}" for i in range(n_steps // 16)])
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=90)
    plt.close(fig)


def plot_specs(stems, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(stems), 1, figsize=(18, 3 * len(stems)), sharex=True)
    for ax, (name, y) in zip(axes, stems.items()):
        S = librosa.amplitude_to_db(np.abs(librosa.stft(y, n_fft=4096, hop_length=2048)), ref=np.max)
        librosa.display.specshow(S, sr=SR, hop_length=2048, x_axis="time", y_axis="log", ax=ax, vmin=-80)
        ax.set_title(name)
    fig.tight_layout()
    fig.savefig(path, dpi=80)
    plt.close(fig)


def name(p):
    return librosa.midi_to_note(p, unicode=False) if p is not None else "·"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--stems", default="htdemucs_ft")
    a = ap.parse_args()
    d = Path(a.dir)
    src = d / a.stems / "source"
    out = d / "v2"
    out.mkdir(exist_ok=True)
    import librosa.display  # noqa: F401

    drums, bass, other = (load(src / f"{k}.wav") for k in ("drums", "bass", "other"))
    grid, bpm = kick_grid(drums)
    n_bars = len(grid) // 16
    n_steps = n_bars * 16
    print(f"tempo {bpm:.2f} BPM, {n_bars} bars")

    parts, _, cents = split_drums(drums, out)
    hits = {k: step_hits(v, grid) for k, v in parts.items()}
    plot_drum_grid(hits, n_bars, out / "drums_grid.png")
    drum_report = {}
    for k, v in hits.items():
        g = v[:n_steps].reshape(n_bars, 16)
        on = (g > 0.35).astype(int)
        # distinct bar patterns and how often each occurs
        pats = {}
        for row in on:
            key = "".join("x" if x else "." for x in row)
            pats[key] = pats.get(key, 0) + 1
        drum_report[k] = {"meanPerStep": [round(float(x), 2) for x in g.mean(0)],
                          "barPatterns": dict(sorted(pats.items(), key=lambda kv: -kv[1])[:6]),
                          "period16ths": exact_period([int(x) if x else None for x in on.ravel()], 0, n_steps, 64, pitch=False)}
    print("drums", json.dumps({k: {"top": list(v["barPatterns"].items())[:3], "period": v["period16ths"][:2]}
                              for k, v in drum_report.items()}, indent=1))

    bn = transcribe(src / "bass.wav", out / "bass.mid", grid, 30, 400, 0.45, 0.3)
    on_ = transcribe(src / "other.wav", out / "other.mid", grid, 100, 4000, 0.5, 0.3)
    bseq, oseq = step_sequence(bn, n_steps), step_sequence(on_, n_steps)

    # sections: 32-bar windows; exact periods for pitch+rhythm and rhythm only
    sec = []
    for b0 in range(0, n_bars - 16, 32):
        a_, b_ = b0 * 16, min(n_steps, (b0 + 32) * 16)
        sec.append({"bars": [b0 + 1, b0 + 32],
                    "bassPeriod": exact_period(bseq, a_, b_)[:3],
                    "bassRhythmPeriod": exact_period(bseq, a_, b_, pitch=False)[:3],
                    "otherPeriod": exact_period(oseq, a_, b_)[:3],
                    "otherRhythmPeriod": exact_period(oseq, a_, b_, pitch=False)[:3],
                    "bassNotes": len([n for n in bn if a_ <= n["step"] < b_]),
                    "otherNotes": len([n for n in on_ if a_ <= n["step"] < b_])})
    for s in sec:
        print(s)

    # high echo line (≥ C6) on its own, and the chord timeline (template match per step)
    high = [n for n in on_ if n["pitch"] >= 84]
    hseq = step_sequence(high, n_steps)
    for s_ in sec:
        a_, b_ = (s_["bars"][0] - 1) * 16, min(n_steps, s_["bars"][1] * 16)
        s_["highPeriod"] = exact_period(hseq, a_, b_)[:3]
        s_["highRhythmPeriod"] = exact_period(hseq, a_, b_, pitch=False)[:3]
    chroma = librosa.feature.chroma_cqt(y=other, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C3"), n_octaves=5)
    ct = librosa.times_like(chroma, sr=SR, hop_length=HOP)
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    tmpl = {}
    for r in range(12):
        for q, iv in (("m", (0, 3, 7)), ("", (0, 4, 7)), ("m7", (0, 3, 7, 10)), ("sus4", (0, 5, 7)), ("5", (0, 7))):
            v = np.zeros(12)
            v[[(r + i) % 12 for i in iv]] = 1
            tmpl[names[r] + q] = v / np.linalg.norm(v)
    chords = []
    for k in range(n_steps):
        m = (ct >= grid[k]) & (ct < grid[min(k + 1, len(grid) - 1)])
        c = chroma[:, m].mean(1) if m.any() else np.zeros(12)
        c = c / (np.linalg.norm(c) + 1e-9)
        chords.append(max(tmpl, key=lambda n_: float(tmpl[n_] @ c)))
    # smooth over 4 steps (majority), then list the changes
    sm = [max(set(chords[max(0, k - 2): k + 2]), key=chords[max(0, k - 2): k + 2].count) for k in range(n_steps)]
    changes = [(0, sm[0])] + [(k, sm[k]) for k in range(1, n_steps) if sm[k] != sm[k - 1]]
    runs = [(c, (changes[i + 1][0] if i + 1 < len(changes) else n_steps) - k) for i, (k, c) in enumerate(changes)]
    runs = [r for r in runs if r[1] >= 8]
    chord_info = {"timeline": [{"bar": round(k / 16 + 1, 2), "chord": c} for k, c in changes][:200],
                  "runLengths16ths": [r[1] for r in runs][:80],
                  "chordCounts": dict(sorted({c: sum(1 for x in sm if x == c) for c in set(sm)}.items(), key=lambda kv: -kv[1])[:8])}
    print("chords", chord_info["chordCounts"], "run lengths", chord_info["runLengths16ths"][:40])

    # representative windows: the busiest 16 bars of each line
    def busiest(notes):
        c = np.zeros(n_bars)
        for n in notes:
            if n["step"] < n_steps:
                c[n["step"] // 16] += n["vel"]
        w = np.convolve(c, np.ones(16), "valid")
        return int(np.argmax(w)) * 16
    ba, oa = busiest(bn), busiest(on_)
    plot_roll(bn, ba, 256, out / "bass_roll.png", f"bass (Basic Pitch), bars {ba // 16 + 1}–{ba // 16 + 16}")
    plot_roll(on_, oa, 256, out / "other_roll.png", f"synth/other (Basic Pitch), bars {oa // 16 + 1}–{oa // 16 + 16}")
    plot_specs({"mix": load(d / "source.wav"), "drums": drums, "bass": bass, "other": other}, out / "spectrograms.png")

    def bars_txt(seq, a_, n=8):
        return [f"{a_ // 16 + i + 1:4d} " + " ".join(f"{name(p):>4s}" for p in seq[a_ + i * 16: a_ + i * 16 + 16]) for i in range(n)]
    hist = lambda ns: dict(sorted({name(p): sum(1 for n in ns if n["pitch"] == p) for p in {n["pitch"] for n in ns}}.items(),
                                  key=lambda kv: -kv[1])[:12])
    lens = lambda ns: dict(sorted({l: sum(1 for n in ns if n["len"] == l) for l in {n["len"] for n in ns}}.items())[:10])
    rep = {"tempoBpm": round(bpm, 2), "bars": n_bars, "nmfCentroidsHz": [int(c) for c in cents],
           "drums": drum_report, "sections": sec, "chords": chord_info,
           "bass": {"notes": len(bn), "pitches": hist(bn), "lengths16ths": lens(bn),
                    "timingMsMedianAbs": round(float(np.median([abs(n["offsetMs"]) for n in bn])), 1),
                    "busiest": bars_txt(bseq, ba)},
           "other": {"notes": len(on_), "pitches": hist(on_), "lengths16ths": lens(on_),
                     "timingMsMedianAbs": round(float(np.median([abs(n["offsetMs"]) for n in on_])), 1),
                     "busiest": bars_txt(oseq, oa)}}
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    for k in ("bass", "other"):
        print(k, {x: rep[k][x] for x in ("notes", "pitches", "lengths16ths", "timingMsMedianAbs")})
        print("\n".join(rep[k]["busiest"]))


if __name__ == "__main__":
    main()
