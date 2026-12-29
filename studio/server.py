#!/usr/bin/env python3
"""SoundCraft Studio: a local browser UI for designing soundscapes with compose.

    cd ~/code/experiments/soundcraft
    ~/code/mobile/soundfocus-app/generation/.venv/bin/python studio/server.py
    open http://127.0.0.1:8765

Edit a soundscape program (key, chords, instruments, air, bands, texture,
events, arp), sketch it instantly in the browser, render it for real through
compose (Surge XT → master → pack → audition mix + stems), listen, and save the
program to programs/<slug>.json. See studio/README.md and programs/README.md.

Environment:
    SOUNDFOCUS_GENERATION  soundfocus-app/generation checkout (main)
                           default ~/code/mobile/soundfocus-app/generation
    SURGE_DATA / SURGE_VST3  Surge XT data dir / plug-in, if not where
                           compose/surge.py looks on this platform
    STUDIO_PORT            default 8765
Binds to 127.0.0.1 only.
"""
from __future__ import annotations

import argparse
import json
import math
import mimetypes
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
from collections import deque
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
WEB = HERE / "web"
PROGRAMS = REPO / "programs"
RENDERS = REPO / "compose"                            # same place compose.preview writes auditions
GEN = Path(os.environ.get("SOUNDFOCUS_GENERATION",
                          Path.home() / "code" / "mobile" / "soundfocus-app" / "generation")).expanduser()
sys.path.insert(0, str(GEN))
sys.path.insert(0, str(HERE))
import program as programs                             # noqa: E402

try:                                                   # the renderer's own per-platform defaults
    from compose.surge import SURGE_DATA, SURGE_VST3  # noqa: E402
except Exception:                                      # noqa: BLE001 — audio stack missing
    SURGE_DATA = Path(os.environ.get("SURGE_DATA", "/Library/Application Support/Surge XT")).expanduser()
    SURGE_VST3 = Path(os.environ.get("SURGE_VST3", "/Library/Audio/Plug-Ins/VST3/Surge XT.vst3"))

SLUG = programs.SLUG.pattern.strip("^$")              # the program format's slug, for URL routes
KINDS = ("full", "pad", "air", "arp", "approve")
LOOPS = {"pad": 4, "air": 2, "arp": 4}                 # variants per layer (compose.render.N_PADS/N_AIRS/N_ARPS;
                                                       # render_job checks against the real ones)
MAX_BODY = 2_000_000                                   # bytes: a program is a few kB
KEEP_JOBS = 20                                         # finished jobs remembered (with their logs)
LOG_LINES = 400                                        # log lines kept per job
LOG_LINE_CHARS = 2000
KILL_GRACE_SEC = 5                                     # SIGTERM → SIGKILL on cancel
MAX_MINUTES = 10.0                                     # compose.preview.MAX_MINUTES: every stem is held in memory


def _read_json(path: Path):
    """A JSON file's content; None when it is missing, unreadable or not JSON."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


# ── environment probes ─────────────────────────────────────────────────────────
# Recomputed on every call (cheap; picks up a new checkout or Surge install
# without restarting).

def _builtin_themes(errors: list[str] | None = None) -> dict[str, dict]:
    """Built-in themes, as shipped: a program committed in the app repo
    (compose/programs/, written by Approve) replaces its theme. An invalid committed
    program is skipped (its theme shows as built in) and reported in `errors`."""
    found: dict = {}
    try:
        from compose.library import all_themes
        themes = all_themes(found)
    except Exception:                                    # noqa: BLE001 — no generation checkout
        return {}
    if errors is not None:
        errors += sorted(found.values())
    return {t.slug: programs.from_theme(t) for t in themes}


def _textures() -> list[str]:
    try:
        import texture_synth
        presets = sorted(texture_synth.PRESETS)
    except Exception:                                    # noqa: BLE001 — numpy missing / no checkout
        presets = ["fire", "hush", "rain_heavy", "rain_soft", "stream", "surf", "wind"]
    return presets + list(programs.SCAPES)


def _patches() -> list[str]:
    out = []
    for root in ("patches_factory", "patches_3rdparty"):
        base = SURGE_DATA / root
        if base.is_dir():
            out += sorted(str(p.relative_to(SURGE_DATA).with_suffix("")) for p in base.rglob("*.fxp"))
    return out


def environment() -> dict:
    program_errors: list[str] = []
    themes = _builtin_themes(program_errors)
    # the Surge library, plus every patch a built-in theme uses (so the picker
    # works, and shows what's proven, even where the Surge data dir isn't found)
    used = {p for d in themes.values() for p in (d["instruments"]["body"], d["instruments"]["halo"],
                                                   d["air"].get("surge"), (d["arp"] or {}).get("patch")) if p}
    patches = sorted(set(_patches()) | used)
    return {
        "generation": str(GEN), "generationFound": (GEN / "compose" / "build.py").is_file(),
        "surgeInstalled": SURGE_VST3.exists(), "surgeData": str(SURGE_DATA),
        "python": sys.executable,
        "options": {
            "categories": list(programs.CATEGORIES), "airProcs": list(programs.AIR_PROCS),
            "eventSynths": list(programs.EVENT_SYNTHS), "textures": _textures(), "patches": patches,
            "usedPatches": sorted(used),
        },
        "builtinCount": len(themes),
        "programErrors": program_errors,                 # invalid compose/programs/*.json (skipped)
    }


# ── programs on disk ───────────────────────────────────────────────────────────

def _rendered(slug: str) -> bool:
    return (RENDERS / slug / "mix.wav").exists()


def list_programs() -> dict:
    saved = []
    for p in sorted(PROGRAMS.glob("*.json")):
        d = _read_json(p)
        if isinstance(d, dict):                          # skip a broken file rather than the library
            saved.append({"slug": d.get("slug", p.stem), "name": d.get("name", p.stem),
                          "category": d.get("category"), "color": d.get("color"), "rendered": _rendered(p.stem)})
    builtin = [{"slug": s, "name": d["name"], "category": d["category"], "color": d["color"],
                "rendered": _rendered(s)} for s, d in _builtin_themes().items()]
    return {"saved": saved, "builtin": builtin}


def load_program(slug: str, source: str = "saved") -> dict | None:
    if source == "builtin":
        return _builtin_themes().get(slug)
    prog = _read_json(PROGRAMS / f"{slug}.json")
    return prog if isinstance(prog, dict) else None


def save_program(slug: str, prog) -> list[str]:
    """Validate and write programs/<slug>.json atomically; → the errors (none = saved)."""
    errors = programs.validate(prog, set(_textures()))
    if not errors and prog["slug"] != slug:
        errors = [f"slug in body ({prog['slug']}) doesn't match the URL ({slug})"]
    if errors:
        return errors
    PROGRAMS.mkdir(exist_ok=True)
    # A temp file of its own: the server is threaded, and two saves of one slug
    # sharing `.<slug>.json.tmp` could interleave or rename each other's file away.
    fd, tmp = tempfile.mkstemp(prefix=f".{slug}.", suffix=".json.tmp", dir=PROGRAMS)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(prog, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, PROGRAMS / f"{slug}.json")
    finally:
        Path(tmp).unlink(missing_ok=True)
    return []


def delete_program(slug: str) -> bool:
    f = PROGRAMS / f"{slug}.json"
    if not f.is_file():
        return False
    f.unlink()
    return True


# ── render jobs ────────────────────────────────────────────────────────────────

def render_command(program_file: str, out: Path, kind: str, index: int, minutes: float, notes: str) -> list[str]:
    """The render_job.py subprocess for one job (tests swap in a fake)."""
    return [sys.executable, "-u", str(HERE / "render_job.py"), program_file, str(out), kind,
            "--index", str(index), "--minutes", str(minutes), f"--notes={notes}"]   # `=`: notes may start with "-"


class Busy(RuntimeError):
    pass


@dataclass
class Job:
    slug: str
    kind: str
    index: int
    minutes: float
    proc: subprocess.Popen
    tmp: Path
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = "running"                              # running | done | failed (a cancel is "failed")
    stage: str = "starting"
    log: deque = field(default_factory=lambda: deque(maxlen=LOG_LINES))
    started: float = field(default_factory=time.time)
    ended: float | None = None
    cancelled: bool = False

    def public(self) -> dict:
        return {"id": self.id, "slug": self.slug, "kind": self.kind, "index": self.index,
                "minutes": self.minutes, "status": self.status, "stage": self.stage, "log": list(self.log),
                "started": self.started, "ended": self.ended,
                "elapsed": round((self.ended or time.time()) - self.started, 1)}


def _signal_group(proc: subprocess.Popen, kill: bool = False) -> None:
    """Stop a job and everything it started (ffmpeg, …): it runs in its own process group."""
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL if kill else signal.SIGTERM)
        elif proc.poll() is None:
            proc.kill() if kill else proc.terminate()
    except OSError:                                      # already gone
        pass


def _kill_if_running(proc: subprocess.Popen) -> None:
    """The cancel's SIGKILL, only if the job hasn't exited in the grace period: once
    it has (and been reaped), its pid — and so its process-group id — can be reused
    by an unrelated process, which killpg would then kill."""
    if proc.poll() is None:
        _signal_group(proc, kill=True)


class Jobs:
    """One render at a time (Surge renders are CPU-bound); each a subprocess.
    Every read and write of a job goes through `lock` (handlers and the pump
    threads run concurrently)."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self._jobs: dict[str, Job] = {}                  # insertion order = start order

    def _running(self) -> Job | None:
        return next((j for j in self._jobs.values() if j.status == "running"), None)

    def running(self) -> dict | None:
        with self.lock:
            job = self._running()
            return job.public() if job else None

    def get(self, job_id: str) -> dict | None:
        with self.lock:
            job = self._jobs.get(job_id)
            return job.public() if job else None

    def list(self) -> list[dict]:
        with self.lock:
            return [j.public() for j in self._jobs.values()][-KEEP_JOBS:]

    def start(self, prog: dict, kind: str, index: int, minutes: float, notes: str = "") -> dict:
        with self.lock:
            if (busy := self._running()) is not None:
                raise Busy(f"a render is already running ({busy.kind} {busy.slug})")
            fd, tmp = tempfile.mkstemp(prefix="studio-", suffix=".json")
            try:
                with os.fdopen(fd, "w") as f:
                    json.dump(prog, f)
                proc = subprocess.Popen(
                    render_command(tmp, RENDERS / prog["slug"], kind, index, minutes, notes),
                    cwd=GEN, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                    env={**os.environ, "SOUNDFOCUS_GENERATION": str(GEN)},
                    start_new_session=os.name == "posix")
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
            job = Job(slug=prog["slug"], kind=kind, index=index, minutes=minutes, proc=proc, tmp=Path(tmp))
            self._jobs[job.id] = job
            finished = [j for j in self._jobs.values() if j.status != "running"]
            for old in finished[:-KEEP_JOBS]:
                del self._jobs[old.id]
            snapshot = job.public()
        threading.Thread(target=self._pump, args=(job,), daemon=True).start()
        return snapshot

    def _pump(self, job: Job) -> None:
        try:
            for line in job.proc.stdout:
                line = line.rstrip("\n")[:LOG_LINE_CHARS]
                with self.lock:
                    if line.startswith("@stage "):
                        job.stage = line[7:]
                    job.log.append(line)
        finally:                                         # whatever happens, the job ends (or no render could start again)
            code = job.proc.wait()
            with self.lock:
                job.ended = time.time()
                job.status = "done" if code == 0 and not job.cancelled else "failed"
                job.stage = ("cancelled" if job.cancelled else "done" if code == 0 else f"failed (exit {code})")
            job.tmp.unlink(missing_ok=True)

    def cancel(self, job_id: str) -> bool:
        with self.lock:
            job = self._jobs.get(job_id)
            if not job or job.status != "running":
                return False
            job.cancelled = True
        _signal_group(job.proc)
        timer = threading.Timer(KILL_GRACE_SEC, _kill_if_running, args=(job.proc,))
        timer.daemon = True
        timer.start()
        return True

    def shutdown(self, wait: float = KILL_GRACE_SEC) -> None:
        """Stop a running render (server exit): don't leave Surge rendering headless."""
        with self.lock:
            job = self._running()
            if job:
                job.cancelled = True
        if job:
            _signal_group(job.proc)
            try:
                job.proc.wait(wait)
            except subprocess.TimeoutExpired:
                _signal_group(job.proc, kill=True)


JOBS = Jobs()


# ── renders and release state ──────────────────────────────────────────────────

def renders_for(slug: str) -> dict:
    """What has been rendered for a slug: mixes, stems, auditions, preview + QA info."""
    d = RENDERS / slug

    def wavs(paths) -> list[dict]:
        out = []
        for p in sorted(paths):
            try:
                v = int(p.stat().st_mtime)                # cache-buster: a re-render is a new URL
            except OSError:                              # removed meanwhile
                continue
            out.append({"name": p.stem, "url": f"/renders/{slug}/{p.relative_to(d).as_posix()}?v={v}"})
        return out

    return {
        "mixes": wavs(d.glob("mix*.wav")),
        "stems": wavs((d / "stems").glob("*.wav")), "layers": wavs((d / "layers").glob("*.wav")),
        "auditions": wavs((d / "audition").glob("*.wav")),
        "preview": _read_json(d / "preview.json"), "qa": _read_json(d / "qa.json"),
        "program": _read_json(d / "program.json"),
        "approval": approval_for(slug),
    }


def approval_for(slug: str) -> dict | None:
    """Release state of deepwave.<slug>'s latest build (generation/release.py):
    approved (this exact build), stale (approved earlier, rebuilt since) or none."""
    try:
        import release
        d = release.pack_dir(f"deepwave.{slug}")
        sha = release.manifest_sha(d)
        rec = release.approvals()["packs"].get(f"deepwave.{slug}", {}).get(d.name)
        pub = (release.published()["packs"].get(f"deepwave.{slug}") or {}).get("current") or {}
    except Exception:                                    # noqa: BLE001 — not built / old checkout
        return None
    state = "none" if not rec else "approved" if rec["manifestSha256"] == sha else "stale"
    return {"state": state, "version": d.name, "published": pub.get("version"),
            **({k: rec[k] for k in ("approvedBy", "approvedAt", "notes")} if rec else {})}


def heard(prog: dict) -> bool:
    """Is the last full render of this slug a preview of exactly this program, with
    the build it played on record (qa.json: version + manifestSha256)? Approve then
    signs off that build only: render_job passes the sha to release.approve."""
    d = RENDERS / prog["slug"]
    qa = _read_json(d / "qa.json")
    return (_read_json(d / "program.json") == prog and isinstance(qa, dict)
            and qa.get("version") == prog.get("packVersion", programs.DEFAULT_PACK_VERSION)
            and bool(qa.get("manifestSha256")))


def _finite(x):
    """JSON for the browser: Python writes -Infinity/NaN (a silent stem's LUFS), JSON.parse rejects them."""
    if isinstance(x, float) and not math.isfinite(x):
        return None
    if isinstance(x, dict):
        return {k: _finite(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_finite(v) for v in x]
    return x


def job_request(body) -> tuple[dict, str, int, float, str] | list[str]:
    """POST /api/jobs body → (program, kind, index, minutes, notes), or the errors."""
    if not isinstance(body, dict):
        return ["body must be a JSON object: {program, kind, index, minutes, notes}"]
    prog, kind = body.get("program"), body.get("kind", "full")
    errors = programs.validate(prog, set(_textures()))
    if kind not in KINDS:
        errors.append("kind: " + " | ".join(KINDS))
    try:
        index = int(body.get("index") or 0)
    except (TypeError, ValueError):
        index = -1
    if kind in LOOPS:
        if not 0 <= index < LOOPS[kind]:
            errors.append(f"index: 0–{LOOPS[kind] - 1} for {kind}")
        if kind == "arp" and isinstance(prog, dict) and not prog.get("arp"):
            errors.append("this program has no arp")
    else:
        index = max(index, 0)
    minutes = body.get("minutes")
    try:
        minutes = 3.0 if minutes is None else float(minutes)
        if not math.isfinite(minutes):
            raise ValueError
    except (TypeError, ValueError):
        errors.append("minutes: a number")
        minutes = 3.0
    if errors:
        return errors
    return prog, kind, index, max(0.5, min(MAX_MINUTES, minutes)), str(body.get("notes") or "")[:500]


# ── HTTP ───────────────────────────────────────────────────────────────────────

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
          ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
          ".svg": "image/svg+xml", ".wav": "audio/wav", ".ogg": "audio/ogg"}
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def host_name(host: str) -> str:
    """A Host header's name: '127.0.0.1:8765' → '127.0.0.1', '[::1]:8765' and '[::1]' → '::1'."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[1:host.index("]")] if "]" in host else ""
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


class RangeNotSatisfiable(Exception):
    pass


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """The (first, last) byte a Range header asks for, or None to send the whole
    file: no header, or one to ignore (malformed, several ranges, last < first;
    RFC 9110 §14.2). Raises RangeNotSatisfiable past the end."""
    m = _RANGE.fullmatch((header or "").strip())
    if not m or not (m[1] or m[2]):
        return None
    if m[1]:
        first = int(m[1])
        if m[2] and int(m[2]) < first:
            return None
        last = min(int(m[2]), size - 1) if m[2] else size - 1
    else:                                                # bytes=-N: the last N bytes
        first, last = max(0, size - int(m[2])), size - 1
    if first >= size or first > last:
        raise RangeNotSatisfiable
    return first, last


class ApiError(Exception):
    def __init__(self, status: HTTPStatus, body: dict):
        super().__init__(body)
        self.status, self.body = status, body


def _not_found(what: str = "not found") -> ApiError:
    return ApiError(HTTPStatus.NOT_FOUND, {"error": what})


class Handler(BaseHTTPRequestHandler):
    server_version = "SoundCraftStudio/1"
    head = False                                         # HEAD: headers only

    # (method, path pattern, handler); paths are normalised (no empty segments)
    ROUTES = [
        ("GET", r"/api/env", "get_env"),
        ("GET", r"/api/programs", "get_programs"),
        ("GET", rf"/api/programs/({SLUG})", "get_program"),
        ("PUT", rf"/api/programs/({SLUG})", "put_program"),
        ("DELETE", rf"/api/programs/({SLUG})", "delete_program"),
        ("POST", r"/api/validate", "post_validate"),
        ("GET", r"/api/jobs", "get_jobs"),
        ("POST", r"/api/jobs", "post_job"),
        ("GET", r"/api/jobs/([^/]+)", "get_job"),
        ("DELETE", r"/api/jobs/([^/]+)", "delete_job"),
        ("GET", rf"/api/renders/({SLUG})", "get_renders"),
        ("GET", rf"/renders/({SLUG})/(.+)", "get_render_file"),
        ("GET", r"/api/.*", None),                      # unknown API paths are 404, not static files
        ("GET", r"/(.*)", "get_static"),
    ]
    ROUTES = [(m, re.compile(p), name) for m, p, name in ROUTES]

    # ── plumbing ──
    def log_request(self, code="-", size="-"):           # quiet: only errors
        if isinstance(code, int) and code >= 400:         # (HTTPStatus is an int)
            super().log_request(code, size)

    def do_GET(self):
        self.head = False
        self._dispatch("GET")

    def do_HEAD(self):
        self.head = True
        self._dispatch("GET")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_POST(self):
        self._dispatch("POST")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        try:
            if self._foreign():
                raise ApiError(HTTPStatus.FORBIDDEN, {"error": "local requests only"})
            u = urlparse(self.path)
            self.query = parse_qs(u.query)
            path = "/" + "/".join(p for p in u.path.split("/") if p)
            for m, pattern, name in self.ROUTES:
                if m == method and (match := pattern.fullmatch(path)):
                    if name is None:
                        break
                    return getattr(self, name)(*match.groups())
            raise _not_found()
        except ApiError as e:
            self._json(e.body, e.status)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:                                # noqa: BLE001 — answer, don't drop the connection
            traceback.print_exc()
            try:
                self._json({"error": "internal error (see the Studio server's terminal)"},
                           HTTPStatus.INTERNAL_SERVER_ERROR)
            except OSError:
                pass

    def _foreign(self) -> bool:
        """A request not from this machine's own pages: a Host other than
        localhost (DNS rebinding) or a cross-site Origin (another tab posting to
        127.0.0.1)."""
        origin = self.headers.get("Origin")
        ok_host = host_name(self.headers.get("Host") or "") in _LOCAL_HOSTS
        ok_origin = origin is None or (urlparse(origin).hostname or "").lower() in _LOCAL_HOSTS
        return not (ok_host and ok_origin)

    def _json(self, body, status=HTTPStatus.OK) -> None:
        data = json.dumps(_finite(body), ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not self.head:
            self.wfile.write(data)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0:
            raise ApiError(HTTPStatus.BAD_REQUEST, {"errors": ["bad Content-Length"]})
        if n > MAX_BODY:
            self.close_connection = True                 # the unread body must not be parsed as a request
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"errors": [f"body too large (max {MAX_BODY} bytes)"]})
        try:
            return json.loads(self.rfile.read(n) or b"null")
        except ValueError as e:
            raise ApiError(HTTPStatus.BAD_REQUEST, {"errors": [f"invalid JSON: {e}"]}) from None

    def _file(self, path: Path | None) -> None:
        """A static file or render, with single-range support (browsers seek audio with Range)."""
        if path is None:
            raise ApiError(HTTPStatus.BAD_REQUEST, {"error": "bad path"})
        if not path.is_file():
            raise _not_found()
        size = path.stat().st_size
        ctype = _TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        try:
            rng = byte_range(self.headers.get("Range"), size)
        except RangeNotSatisfiable:
            self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        first, last = rng or (0, size - 1)
        self.send_response(HTTPStatus.PARTIAL_CONTENT if rng else HTTPStatus.OK)
        if rng:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(last - first + 1))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.head:
            return
        with path.open("rb") as f:
            f.seek(first)
            left = last - first + 1
            while left > 0 and (chunk := f.read(min(1 << 16, left))):
                self.wfile.write(chunk)
                left -= len(chunk)

    @staticmethod
    def _safe_under(base: Path, rel: str) -> Path | None:
        """base/rel (URL-decoded) if it stays inside base once symlinks and .. are resolved."""
        try:
            p = (base / unquote(rel)).resolve()
        except (ValueError, OSError):                    # NUL byte, symlink loop
            return None
        return p if p.is_relative_to(base.resolve()) else None

    # ── routes ──
    def get_env(self):
        self._json(environment())

    def get_programs(self):
        self._json(list_programs())

    def get_program(self, slug):
        prog = load_program(slug, self.query.get("source", ["saved"])[0])
        if prog is None:
            raise _not_found("no such program")
        self._json(prog)

    def put_program(self, slug):
        if errors := save_program(slug, self._body()):
            raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, {"errors": errors})
        self._json({"saved": f"programs/{slug}.json"})

    def delete_program(self, slug):
        if not delete_program(slug):
            raise _not_found("no such program")
        self._json({"deleted": f"programs/{slug}.json"})

    def post_validate(self):
        self._json({"errors": programs.validate(self._body(), set(_textures()))})

    def get_jobs(self):
        self._json(JOBS.list())

    def get_job(self, job_id):
        if (job := JOBS.get(job_id)) is None:
            raise _not_found("no such job")
        self._json(job)

    def delete_job(self, job_id):
        self._json({"cancelled": JOBS.cancel(job_id)})

    def post_job(self):
        req = job_request(self._body())
        if isinstance(req, list):
            raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, {"errors": req})
        prog, kind, index, minutes, notes = req
        if kind == "approve" and not heard(prog):
            raise ApiError(HTTPStatus.CONFLICT, {"errors": [      # approve only what was heard
                "Build + preview this exact program and listen to it before approving it."]})
        try:
            job = JOBS.start(prog, kind, index, minutes, notes)
        except Busy as e:
            raise ApiError(HTTPStatus.CONFLICT, {"errors": [str(e)]}) from None
        self._json(job, HTTPStatus.ACCEPTED)

    def get_renders(self, slug):
        self._json(renders_for(slug))

    def get_render_file(self, slug, rel):
        self._file(self._safe_under(RENDERS / slug, rel))

    def get_static(self, rel):
        self._file(self._safe_under(WEB, rel or "index.html"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=int(os.environ.get("STUDIO_PORT", 8765)))
    args = ap.parse_args(argv)
    env = environment()
    print(f"SoundCraft Studio → http://127.0.0.1:{args.port}")
    print(f"  generation: {env['generation']} ({'ok' if env['generationFound'] else 'NOT FOUND'}), "
          f"{env['builtinCount']} built-in themes")
    print(f"  Surge XT:   {'installed' if env['surgeInstalled'] else 'not found'}; "
          f"{len(env['options']['patches'])} patches under {env['surgeData']}")
    for err in env["programErrors"]:
        print(f"  ⚠ skipped an invalid committed program: {err}")
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        JOBS.shutdown()
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
