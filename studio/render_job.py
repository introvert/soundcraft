#!/usr/bin/env python3
"""One Studio render, run as a subprocess of server.py (so Surge, numpy and a
crash stay out of the server). Prints progress lines; the server streams them.

    python render_job.py <program.json> <out_dir> full  [--minutes 3]
    python render_job.py <program.json> <out_dir> pad   --index 0     # one chord, raw (unmastered)
    python render_job.py <program.json> <out_dir> air   --index 0
    python render_job.py <program.json> <out_dir> arp   --index 0
    python render_job.py <program.json> <out_dir> approve --notes="what was checked"

`full` is the real pipeline: compose.build (render, master, encode, manifest,
QA) into generation/output/packs/deepwave.<slug>/, then compose.preview into
<out_dir> (mix.wav, mix_open.wav, mix_shipped.wav, stems/, layers/,
preview.json). The program used is copied next to the audio as program.json.
`approve` runs release.py approve (its gates) on the build of this program's
packVersion and copies the program into the app repo's compose/programs/.
Exit status 0 = done; anything else = failed (the log says why).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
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
        # Record the listening sign-off (release.py gates: QA, dwpack validate, licence) and
        # commit the program as the pack's source in the app repo.
        import release
        from compose import library
        print(f"@stage approve deepwave.{theme.slug} {theme.version}", flush=True)
        try:
            rec = release.approve(f"deepwave.{theme.slug}", theme.version, None, args.notes)
        except release.GateError as e:
            print(f"✗ {e}", flush=True)
            return 1
        library.PROGRAMS.mkdir(parents=True, exist_ok=True)
        (library.PROGRAMS / f"{theme.slug}.json").write_text(json.dumps(prog, indent=2, ensure_ascii=False) + "\n")
        print(f"✓ approved deepwave.{theme.slug} {theme.version} by {rec['approvedBy']}", flush=True)
        print(f"  program → {library.PROGRAMS / (theme.slug + '.json')} (commit it with approvals.json)", flush=True)
        print(f"@done {time.time() - t0:.0f}s  approved", flush=True)
        return 0

    if args.kind == "full":
        from compose import build, library, preview
        print(f"@stage build {theme.slug}", flush=True)
        pack_dir, report = build.build(theme, args.kbps or build.PAD_KBPS)
        if (latest := library.pack_dir(theme.slug)) != pack_dir:   # preview plays the highest built version
            print(f"⚠ preview plays {latest.name}, not the {pack_dir.name} just built: a higher packVersion "
                  f"was built before (remove {latest} or raise packVersion)", flush=True)
        print(f"@stage preview {args.minutes:g} min", flush=True)
        preview.preview(theme.slug, args.minutes, args.out)
        (args.out / "program.json").write_text(json.dumps(prog, indent=2, ensure_ascii=False) + "\n")
        issues = [f"{asset}: {name} {c.get('value')} ({c['status']})"
                  for asset, a in report.get("assets", {}).items()
                  for name, c in a.get("checks", {}).items() if c.get("status") != "pass"]
        (args.out / "qa.json").write_text(json.dumps({
            "pack": str(pack_dir), "verdict": report.get("verdict"), "issues": issues,
        }, indent=2, default=str) + "\n")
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


if __name__ == "__main__":
    raise SystemExit(main())
