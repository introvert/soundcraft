#!/usr/bin/env python3
"""One Studio render, run as a subprocess of server.py (so Surge, numpy and a
crash stay out of the server). Prints progress lines; the server streams them.

    python render_job.py <program.json> <out_dir> full  [--minutes 3]
    python render_job.py <program.json> <out_dir> pad   --index 0     # one chord, raw (unmastered)
    python render_job.py <program.json> <out_dir> air   --index 0
    python render_job.py <program.json> <out_dir> arp   --index 0
    python render_job.py <program.json> <out_dir> approve --notes="what was checked"

`full` is the real pipeline: compose.build (render, master, encode, manifest,
QA) into generation/output/packs/deepwave.<slug>/<packVersion>/, then
compose.preview *of that build* into <out_dir> (mix.wav, mix_open.wav,
mix_shipped.wav, stems/, layers/, preview.json). The program used is copied next
to the audio as program.json, and qa.json records the build's version and
manifestSha256: what was heard.
`approve` runs release.py approve (its gates) on the build of this program's
packVersion, refusing unless it is still the build that was previewed (same
manifestSha256), and then commits the program into the app repo's
compose/programs/ (never over a higher committed packVersion).
Exit status 0 = done; anything else = failed (the log says why).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEN = Path(os.environ.get("SOUNDFOCUS_GENERATION",
                          Path.home() / "code" / "mobile" / "soundfocus-app" / "generation")).expanduser()
sys.path.insert(0, str(GEN))
sys.path.insert(0, str(HERE))

import program as programs                             # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("program", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("kind", choices=("full", "pad", "air", "arp", "approve"))
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--minutes", type=float, default=3.0)
    ap.add_argument("--kbps", type=int, default=None, help="default: the app's shipping bitrate")
    ap.add_argument("--notes", default="", help="approve: what was checked (pass as --notes=…)")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    prog = json.loads(args.program.read_text())
    theme = programs.to_theme(prog)
    args.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    if args.kind == "approve":
        return approve(args, prog, theme, t0)

    if args.kind == "full":
        from compose import build, preview
        # What's on record is about to stop describing what's on disk: drop it first,
        # so a failed or cancelled render can't leave an old "heard" record behind.
        for stale in ("program.json", "qa.json"):
            (args.out / stale).unlink(missing_ok=True)
        print(f"@stage build {theme.slug}", flush=True)
        try:
            pack_dir, report = build.build(theme, args.kbps or build.PAD_KBPS)
        except getattr(build, "BuildError", ()) as e:
            print(f"✗ {e}", flush=True)
            return 1
        sha = hashlib.sha256((pack_dir / "pack.json").read_bytes()).hexdigest()   # = release.manifest_sha
        print(f"@stage preview {pack_dir.name}, {args.minutes:g} min", flush=True)
        preview.preview(theme.slug, args.minutes, args.out, pack_dir)
        issues = [f"{asset}: {name} {c.get('value')} ({c['status']})"
                  for asset, a in report.get("assets", {}).items()
                  for name, c in a.get("checks", {}).items() if c.get("status") != "pass"]
        (args.out / "qa.json").write_text(json.dumps({
            "pack": str(pack_dir), "version": pack_dir.name, "manifestSha256": sha,
            "verdict": report.get("verdict"), "issues": issues,
        }, indent=2, default=str) + "\n")
        (args.out / "program.json").write_text(json.dumps(prog, indent=2, ensure_ascii=False) + "\n")
        print(f"@done {time.time() - t0:.0f}s  QA {report.get('verdict')}", flush=True)
        return 0

    import soundfile as sf
    from compose import render
    fn, n = {"pad": (render.render_pad, render.N_PADS), "air": (render.render_air, render.N_AIRS),
             "arp": (render.render_arp, render.N_ARPS)}[args.kind]
    if args.kind == "arp" and not theme.arp:
        print("✗ this program has no arp", flush=True)
        return 1
    if not 0 <= args.index < n:
        print(f"✗ {args.kind} index {args.index}: there are {n} ({args.kind}1–{args.kind}{n})", flush=True)
        return 1
    print(f"@stage render {args.kind}{args.index + 1}", flush=True)
    y = fn(theme, args.index)
    peak = float(abs(y).max()) or 1.0
    path = args.out / "audition" / f"{args.kind}{args.index + 1}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, (y / peak * 0.7).T.astype("float32"), render.SR, subtype="PCM_24")
    print(f"@done {time.time() - t0:.0f}s → {path.name} (raw loop, peak-normalised, before mastering)", flush=True)
    return 0


def _semver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def approve(args: argparse.Namespace, prog: dict, theme, t0: float) -> int:
    """Record the listening sign-off (release.py gates: QA, dwpack validate, licence)
    for the build that was previewed, and commit the program as the pack's source."""
    import release
    from compose import library
    pid = f"deepwave.{theme.slug}"
    print(f"@stage approve {pid} {theme.version}", flush=True)
    heard = _read_json(args.out / "qa.json") or {}
    if _read_json(args.out / "program.json") != prog or heard.get("version") != theme.version \
            or not heard.get("manifestSha256"):
        print(f"✗ no preview of {pid} {theme.version} built from this exact program is on record: "
              "Build + preview it and listen before approving", flush=True)
        return 1
    committed = library.PROGRAMS / f"{theme.slug}.json"
    old_version = ((_read_json(committed) or {}).get("packVersion") or "1.0.0") if committed.is_file() else None
    if old_version and _semver(theme.version) < _semver(old_version):
        print(f"✗ compose/programs/{theme.slug}.json is already at packVersion {old_version}; "
              f"approving {theme.version} would replace it with an older program", flush=True)
        return 1
    library.PROGRAMS.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{theme.slug}.", suffix=".json", dir=library.PROGRAMS)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(prog, indent=2, ensure_ascii=False) + "\n")
        try:
            rec = release.approve(pid, theme.version, None, args.notes, expect_sha=heard["manifestSha256"])
        except release.GateError as e:
            print(f"✗ {e}", flush=True)
            return 1
        os.replace(tmp, committed)                       # the approval and its program, together
    finally:
        Path(tmp).unlink(missing_ok=True)
    print(f"✓ approved {pid} {theme.version} by {rec['approvedBy']}", flush=True)
    print(f"  program → {committed} (commit it with approvals.json)", flush=True)
    print(f"@done {time.time() - t0:.0f}s  approved", flush=True)
    return 0


if __name__ == "__main__":
    # Studio cancels with SIGTERM: exit through Python so `finally` blocks run (a
    # build's staging folder is removed, ffmpeg temp files are cleaned up).
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(128 + signal.SIGTERM))
    raise SystemExit(main())
