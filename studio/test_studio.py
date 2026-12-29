"""Studio tests: program format round-trip + the HTTP API (no audio rendering).

    SOUNDFOCUS_GENERATION=~/code/mobile/soundfocus-app/generation \
        ~/code/mobile/soundfocus-app/generation/.venv/bin/python -m pytest studio/
"""
from __future__ import annotations

import http.client
import json
import os
import sys
import textwrap
import threading
import time
import urllib.error
import urllib.request

import pytest

import server                                          # first: puts generation/ on sys.path
import program as programs                             # noqa: E402,I001
import render_job                                      # noqa: E402

themes = pytest.importorskip("compose.themes", reason="needs the soundfocus-app generation checkout")


@pytest.mark.parametrize("theme", themes.THEMES, ids=lambda t: t.slug)
def test_every_theme_round_trips(theme):
    prog = json.loads(json.dumps(programs.from_theme(theme)))      # through real JSON
    assert programs.validate(prog) == []
    assert programs.to_theme(prog) == theme


def _prog(**changes):
    p = programs.from_theme(themes.BY_SLUG["neural_drift"])
    p.update(changes)
    return p


@pytest.mark.parametrize("change, needle", [
    ({"slug": "Bad Slug"}, "slug"),
    ({"category": "party"}, "category"),
    ({"color": "#123456"}, "color"),
    ({"chords": [{"notes": [45, 52]}] * 3}, "four chords"),
    ({"chords": [{"notes": [45, 200]}] * 4}, "MIDI note"),
    ({"air": {"proc": "lasers"}}, "air"),
    ({"bands": {"padLowPassHz": 50, "airHighPassHz": 1500}}, "padLowPassHz"),
    ({"events": {"x": {"kind": "interval", "asset": "tibetan_bowl", "everySec": 60, "gain": 0.3}}}, "asset"),
    ({"texture": {"preset": "lava", "gain": 0.2}}, "texture.preset"),
])
def test_validation_catches(change, needle):
    errors = programs.validate(_prog(**change), textures={"surf", "hush"})
    assert any(needle in e for e in errors), errors


def test_to_theme_refuses_invalid():
    with pytest.raises(programs.ProgramError):
        programs.to_theme(_prog(chords=[]))


@pytest.fixture()
def studio(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "PROGRAMS", tmp_path / "programs")
    monkeypatch.setattr(server, "RENDERS", tmp_path / "renders")
    monkeypatch.setattr(server, "JOBS", server.Jobs())
    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", tmp_path
    server.JOBS.shutdown(wait=2)
    srv.shutdown()
    srv.server_close()


def _call(url, method="GET", body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_api_save_and_list(studio):
    base, tmp = studio
    status, lib = _call(f"{base}/api/programs")
    assert status == 200 and len(lib["builtin"]) == len(themes.THEMES) and lib["saved"] == []
    status, prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")
    prog.update(slug="my_ocean", name="My Ocean")
    assert _call(f"{base}/api/programs/my_ocean", "PUT", prog)[0] == 200
    assert json.loads((tmp / "programs" / "my_ocean.json").read_text())["name"] == "My Ocean"
    assert _call(f"{base}/api/programs")[1]["saved"][0]["slug"] == "my_ocean"
    assert _call(f"{base}/api/programs/my_ocean")[1] == prog


def test_api_rejects_bad_programs(studio):
    base, _ = studio
    prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")[1]
    status, body = _call(f"{base}/api/programs/other_slug", "PUT", prog)
    assert status == 422 and "doesn't match" in body["errors"][0]
    status, body = _call(f"{base}/api/jobs", "POST", {"program": {**prog, "chords": []}, "kind": "full"})
    assert status == 422
    assert _call(f"{base}/api/programs/..%2Fetc")[0] == 404
    assert _call(f"{base}/renders/deep_ocean/..%2F..%2Fserver.py")[0] in (400, 404)


def test_api_delete(studio):
    base, tmp = studio
    prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")[1]
    prog.update(slug="gone_soon")
    _call(f"{base}/api/programs/gone_soon", "PUT", prog)
    assert _call(f"{base}/api/programs/gone_soon", "DELETE")[0] == 200
    assert not (tmp / "programs" / "gone_soon.json").exists()
    assert _call(f"{base}/api/programs/gone_soon", "DELETE")[0] == 404


def test_api_approve_needs_the_heard_render(studio):
    base, tmp = studio
    prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")[1]
    status, body = _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "approve"})
    assert status == 409 and "listen" in body["errors"][0]
    # A render of a different program doesn't count either.
    (tmp / "renders" / "deep_ocean").mkdir(parents=True)
    (tmp / "renders" / "deep_ocean" / "program.json").write_text(json.dumps({**prog, "breathDb": 1.0}))
    assert _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "approve"})[0] == 409
    # The right program, but no record of which build its preview played (or another version's).
    (tmp / "renders" / "deep_ocean" / "program.json").write_text(json.dumps(prog))
    assert _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "approve"})[0] == 409
    (tmp / "renders" / "deep_ocean" / "qa.json").write_text(json.dumps({"version": "2.0.0", "manifestSha256": "ab"}))
    assert _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "approve"})[0] == 409
    (tmp / "renders" / "deep_ocean" / "qa.json").write_text(json.dumps({"version": "1.0.0", "manifestSha256": "ab"}))
    assert server.heard(prog)


def test_renders_report_release_state(studio):
    base, _ = studio
    status, r = _call(f"{base}/api/renders/deep_ocean")
    assert status == 200 and "approval" in r


def test_api_refuses_other_sites(studio):
    """Another tab in the browser, or a rebound DNS name, can't drive Studio."""
    base, _ = studio
    url = base + "/api/programs"
    for headers in ({"Origin": "https://evil.example"}, {"Host": "evil.example"}):
        req = urllib.request.Request(url, headers=headers)
        try:
            urllib.request.urlopen(req)
            raise AssertionError(f"accepted {headers}")
        except urllib.error.HTTPError as e:
            assert e.code == 403
    ok = urllib.request.Request(url, headers={"Origin": base})
    with urllib.request.urlopen(ok) as r:
        assert r.status == 200


# ── request handling ───────────────────────────────────────────────────────────

def _raw(base, method, path, headers=None, body=b""):
    """A request with exactly these headers (urllib would fix Content-Length up)."""
    host, port = base.removeprefix("http://").split(":")
    c = http.client.HTTPConnection(host, int(port), timeout=10)
    c.putrequest(method, path, skip_host="Host" in (headers or {}))
    for k, v in (headers or {}).items():
        c.putheader(k, v)
    c.endheaders(body or None)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, dict(r.getheaders()), data


def test_body_limits(studio):
    base, _ = studio
    status, _, data = _raw(base, "POST", "/api/validate", {"Content-Length": str(server.MAX_BODY + 1)})
    assert status == 413 and "too large" in json.loads(data)["errors"][0]
    assert _raw(base, "POST", "/api/validate", {"Content-Length": "-1"})[0] == 400
    assert _raw(base, "POST", "/api/validate", {"Content-Length": "abc"})[0] == 400
    status, _, data = _raw(base, "PUT", "/api/programs/my_ocean", {"Content-Length": "5"}, b"{nope")
    assert status == 400 and "invalid JSON" in json.loads(data)["errors"][0]


def test_unknown_routes_and_errors_are_json(studio, monkeypatch):
    base, _ = studio
    assert _call(f"{base}/api/nope") == (404, {"error": "not found"})
    assert _call(f"{base}/api/jobs/doesnotexist")[0] == 404
    assert _call(f"{base}/api/programs", "POST", {})[0] == 404
    monkeypatch.setattr(server, "list_programs", lambda: 1 / 0)
    status, body = _call(f"{base}/api/programs")
    assert status == 500 and "internal error" in body["error"]


def test_broken_saved_program_does_not_break_the_library(studio):
    base, tmp = studio
    (tmp / "programs").mkdir()
    (tmp / "programs" / "broken.json").write_text("{not json")
    (tmp / "programs" / "listy.json").write_text("[1, 2]")
    status, lib = _call(f"{base}/api/programs")
    assert status == 200 and lib["saved"] == []
    assert _call(f"{base}/api/programs/broken")[0] == 404


def test_save_does_not_share_a_temp_file(studio):
    """Two PUTs of one slug used to write the same `.<slug>.json.tmp` (threaded server)."""
    base, tmp = studio
    (tmp / "programs" / ".deep_ocean.json.tmp").mkdir(parents=True)   # the old shared path, taken
    prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")[1]
    assert _call(f"{base}/api/programs/deep_ocean", "PUT", prog)[0] == 200
    assert json.loads((tmp / "programs" / "deep_ocean.json").read_text()) == prog
    assert sorted(p.name for p in (tmp / "programs").iterdir()) == [".deep_ocean.json.tmp", "deep_ocean.json"]


def test_concurrent_saves_all_succeed(studio):
    base, tmp = studio
    prog = _call(f"{base}/api/programs/deep_ocean?source=builtin")[1]
    results = []
    threads = [threading.Thread(target=lambda i=i: results.append(
        _call(f"{base}/api/programs/deep_ocean", "PUT", {**prog, "breathDb": float(i)})[0])) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == [200] * 8
    assert json.loads((tmp / "programs" / "deep_ocean.json").read_text())["slug"] == "deep_ocean"


def test_late_kill_skips_a_finished_job(monkeypatch):
    """The cancel's SIGKILL fires after the grace period: if the job has exited by
    then its pid may belong to someone else, so nothing is signalled."""
    import subprocess
    sent = []
    monkeypatch.setattr(server, "_signal_group", lambda proc, kill=False: sent.append(kill))
    done = subprocess.Popen([sys.executable, "-c", "pass"])
    done.wait()
    server._kill_if_running(done)
    assert sent == []
    alive = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        server._kill_if_running(alive)
        assert sent == [True]
    finally:
        alive.kill()
        alive.wait()


def test_invalid_committed_program_is_reported_not_fatal(studio, monkeypatch, tmp_path):
    from compose import library
    app_programs = tmp_path / "app_programs"
    app_programs.mkdir()
    bad = programs.from_theme(themes.BY_SLUG["sunrise"]) | {"category": "party"}
    (app_programs / "sunrise.json").write_text(json.dumps(bad))
    monkeypatch.setattr(library, "PROGRAMS", app_programs)
    base, _ = studio
    env = _call(f"{base}/api/env")[1]
    assert env["builtinCount"] == len(themes.THEMES)        # was 0: every built-in theme vanished
    assert len(env["programErrors"]) == 1 and "category" in env["programErrors"][0]
    assert _call(f"{base}/api/programs")[1]["builtin"]


def test_host_name():
    assert server.host_name("127.0.0.1:8765") == "127.0.0.1"
    assert server.host_name("LOCALHOST") == "localhost"
    assert server.host_name("[::1]:8765") == "::1"
    assert server.host_name("[::1]") == "::1"
    assert server.host_name("evil.example:80") == "evil.example"


def test_ipv6_host_without_port_is_local(studio):
    base, _ = studio
    assert _raw(base, "GET", "/api/jobs", {"Host": "[::1]"})[0] == 200


# ── files: traversal, symlinks, ranges ─────────────────────────────────────────

@pytest.fixture()
def wav(studio):
    base, tmp = studio
    d = tmp / "renders" / "deep_ocean"
    d.mkdir(parents=True)
    data = bytes(range(256)) * 4                       # 1024 bytes
    (d / "mix.wav").write_bytes(data)
    return base, tmp, data


def test_render_paths_stay_inside_the_render_dir(wav):
    base, tmp, _ = wav
    (tmp / "secret.txt").write_text("secret")
    (tmp / "renders" / "deep_ocean" / "link.txt").symlink_to(tmp / "secret.txt")
    for path in ("/renders/deep_ocean/..%2F..%2Fsecret.txt", "/renders/deep_ocean/%2e%2e/%2e%2e/secret.txt",
                 "/renders/deep_ocean/link.txt", "/renders/deep_ocean/x%00.wav",
                 "/renders/deep_ocean/%2Fetc%2Fpasswd", "/..%2Fserver.py", "/%2e%2e/server.py"):
        status, _, data = _raw(base, "GET", path)
        assert status in (400, 404) and b"secret" not in data and b"import" not in data, path
    assert _raw(base, "GET", "/renders/deep_ocean/nothing.wav")[0] == 404
    (tmp / "renders" / "deep_ocean" / "stems").mkdir()
    assert _raw(base, "GET", "/renders/deep_ocean/stems")[0] == 404       # a directory


def test_wav_range_requests(wav):
    base, _, data = wav
    url = "/renders/deep_ocean/mix.wav"
    status, h, body = _raw(base, "GET", url)
    assert status == 200 and body == data and h["Content-Type"] == "audio/wav" and h["Accept-Ranges"] == "bytes"
    status, h, body = _raw(base, "GET", url, {"Range": "bytes=10-19"})
    assert status == 206 and body == data[10:20] and h["Content-Range"] == "bytes 10-19/1024"
    status, h, body = _raw(base, "GET", url, {"Range": "bytes=1000-"})
    assert status == 206 and body == data[1000:] and h["Content-Length"] == "24"
    status, h, body = _raw(base, "GET", url, {"Range": "bytes=-4"})
    assert status == 206 and body == data[-4:]
    status, h, body = _raw(base, "GET", url, {"Range": "bytes=1000-5000"})
    assert status == 206 and body == data[1000:]
    status, h, _ = _raw(base, "GET", url, {"Range": "bytes=1024-"})
    assert status == 416 and h["Content-Range"] == "bytes */1024"
    for ignored in ("bytes=20-10", "bytes=0-1,5-6", "items=0-1", "bytes=-"):
        status, _, body = _raw(base, "GET", url, {"Range": ignored})
        assert status == 200 and body == data, ignored
    status, h, body = _raw(base, "HEAD", url)
    assert status == 200 and body == b"" and h["Content-Length"] == "1024"


def test_static_files(studio):
    base, _ = studio
    status, h, body = _raw(base, "GET", "/")
    assert status == 200 and h["Content-Type"].startswith("text/html") and b"<" in body
    status, h, _ = _raw(base, "GET", "/app.js")
    assert status == 200 and h["Content-Type"].startswith("text/javascript")


# ── render jobs (a fake render_job: no Surge here) ─────────────────────────────

@pytest.fixture()
def fake_render(monkeypatch):
    """Jobs run a Python snippet instead of render_job.py, with render_job's
    real arguments in sys.argv[1:]. Call the fixture with the snippet."""
    real, snippet = server.render_command, {}

    def command(*args):
        return [sys.executable, "-c", snippet["code"], *real(*args)[3:]]
    monkeypatch.setattr(server, "render_command", command)
    return lambda code: snippet.__setitem__("code", textwrap.dedent(code))


def _wait(base, job_id, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        job = _call(f"{base}/api/jobs/{job_id}")[1]
        if job["status"] != "running":
            return job
        time.sleep(0.05)
    raise AssertionError(f"job still running: {job}")


def _builtin(base, slug="deep_ocean"):
    return _call(f"{base}/api/programs/{slug}?source=builtin")[1]


def test_job_runs_and_reports(studio, fake_render):
    base, _ = studio
    fake_render(r"""
        import json, sys
        prog = json.load(open(sys.argv[1]))
        print("@stage build", prog["slug"]); print(" ".join(sys.argv[3:]))
        sys.stdout.flush(); sys.stdout.buffer.write(b"bad utf-8: \xff\n")
    """)
    status, job = _call(f"{base}/api/jobs", "POST", {"program": _builtin(base), "kind": "pad", "index": 2,
                                                       "minutes": None, "notes": "-loud"})
    assert status == 202 and job["status"] == "running" and job["minutes"] == 3.0
    job = _wait(base, job["id"])
    assert job["status"] == "done" and job["stage"] == "done", job
    assert job["log"][:2] == ["@stage build deep_ocean", "pad --index 2 --minutes 3.0 --notes=-loud"]
    assert job["log"][2].startswith("bad utf-8")      # undecodable output doesn't stall the job
    assert [j["id"] for j in _call(f"{base}/api/jobs")[1]] == [job["id"]]


def test_job_failure(studio, fake_render):
    base, _ = studio
    fake_render("import sys; print('boom'); sys.exit(3)")
    job = _call(f"{base}/api/jobs", "POST", {"program": _builtin(base), "kind": "full"})[1]
    job = _wait(base, job["id"])
    assert job["status"] == "failed" and job["stage"] == "failed (exit 3)" and job["log"] == ["boom"]


def test_one_job_at_a_time_and_cancel_stops_the_whole_job(studio, fake_render):
    base, _ = studio
    fake_render("""
        import subprocess, sys, time
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        print("@stage rendering"); print(child.pid, flush=True)
        time.sleep(60)
    """)
    prog = _builtin(base)
    job = _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "full"})[1]
    status, body = _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "air", "index": 1})
    assert status == 409 and "already running" in body["errors"][0]
    for _ in range(200):                               # wait for the grandchild's pid
        log = _call(f"{base}/api/jobs/{job['id']}")[1]["log"]
        if len(log) >= 2:
            break
        time.sleep(0.05)
    child = int(log[1])
    assert _call(f"{base}/api/jobs/{job['id']}", "DELETE")[1] == {"cancelled": True}
    done = _wait(base, job["id"])
    assert done["status"] == "failed" and done["stage"] == "cancelled"
    assert _call(f"{base}/api/jobs/{job['id']}", "DELETE")[1] == {"cancelled": False}
    if os.name == "posix":                             # its process group went too (ffmpeg & co.)
        for _ in range(100):
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("the render's child process survived the cancel")
    fake_render("print('ok')")                         # and the slot is free again
    assert _call(f"{base}/api/jobs", "POST", {"program": prog, "kind": "full"})[0] == 202


def test_old_jobs_are_forgotten(studio, fake_render, monkeypatch):
    base, _ = studio
    monkeypatch.setattr(server, "KEEP_JOBS", 2)
    fake_render("print('ok')")
    ids = []
    for _ in range(4):
        job = _call(f"{base}/api/jobs", "POST", {"program": _builtin(base), "kind": "full"})[1]
        ids.append(_wait(base, job["id"])["id"])
    assert [j["id"] for j in _call(f"{base}/api/jobs")[1]] == ids[-2:]
    assert _call(f"{base}/api/jobs/{ids[0]}")[0] == 404


@pytest.mark.parametrize("change, needle", [
    ({"kind": "pad", "index": 4}, "index: 0–3"),
    ({"kind": "air", "index": 2}, "index: 0–1"),
    ({"kind": "pad", "index": -1}, "index"),
    ({"kind": "pad", "index": "x"}, "index"),
    ({"kind": "arp", "index": 0}, "no arp"),
    ({"kind": "lasers"}, "kind"),
    ({"kind": "full", "minutes": "long"}, "minutes"),
])
def test_job_requests_are_checked(studio, change, needle):
    base, _ = studio
    prog = {**_builtin(base), "arp": None}
    status, body = _call(f"{base}/api/jobs", "POST", {"program": prog, **change})
    assert status == 422 and any(needle in e for e in body["errors"]), body


def test_job_body_must_be_an_object(studio):
    base, _ = studio
    status, body = _call(f"{base}/api/jobs", "POST", [1, 2])
    assert status == 422 and "JSON object" in body["errors"][0]


def test_job_request_clamps_minutes_and_notes():
    prog = programs.from_theme(themes.BY_SLUG["deep_ocean"])
    assert server.job_request({"program": prog, "minutes": 999})[3] == 10.0      # compose.preview.MAX_MINUTES
    assert server.job_request({"program": prog, "minutes": 0})[3] == 0.5
    assert server.job_request({"program": prog, "notes": "x" * 900})[4] == "x" * 500


@pytest.mark.parametrize("notes", ["-checked on headphones", "--index", "-x"])
def test_render_job_takes_notes_that_look_like_options(notes):
    cmd = server.render_command("p.json", server.RENDERS / "x", "approve", 0, 3.0, notes)
    args = render_job.parse_args(cmd[3:])
    assert args.notes == notes and args.kind == "approve" and args.index == 0


# ── render_job against fakes of the compose API it calls ───────────────────────

@pytest.fixture()
def fake_compose(monkeypatch, tmp_path):
    """Stand-ins for compose.render / build / preview / library with the
    signatures render_job uses (the real ones need Surge)."""
    import types

    import compose
    np = pytest.importorskip("numpy")
    pytest.importorskip("soundfile")
    calls = []

    def mod(name, **attrs):
        m = types.SimpleNamespace(**attrs)
        monkeypatch.setitem(sys.modules, f"compose.{name}", m)
        monkeypatch.setattr(compose, name, m, raising=False)
        return m

    def loop(theme, i):
        calls.append(("loop", theme.slug, i))
        return np.full((2, 480), 0.5)
    mod("render", N_PADS=4, N_AIRS=2, N_ARPS=4, SR=48000, render_pad=loop, render_air=loop, render_arp=loop)
    packs = tmp_path / "packs"

    class BuildError(RuntimeError):
        pass

    def build(theme, kbps):
        calls.append(("build", theme.slug, theme.version, kbps))
        if theme.version == "7.0.0":
            raise BuildError("deepwave.deep_ocean 7.0.0 is published: … raise the version")
        d = packs / theme.version
        d.mkdir(parents=True, exist_ok=True)
        (d / "pack.json").write_text(json.dumps({"pack": {"version": theme.version}}))
        return d, {"verdict": "warn", "assets": {"pad1": {"checks": {
            "lufs": {"status": "warn", "value": -20}, "peak": {"status": "pass", "value": -2}}}}}
    mod("build", build=build, PAD_KBPS=96, BuildError=BuildError)
    mod("preview", preview=lambda slug, minutes, out, pack=None: calls.append(("preview", slug, minutes, out, pack)))
    mod("library", pack_dir=lambda slug: packs / "9.0.0", PROGRAMS=tmp_path / "app_programs")
    prog = programs.from_theme(themes.BY_SLUG["deep_ocean"])
    (tmp_path / "p.json").write_text(json.dumps(prog))
    return tmp_path, calls


def test_render_job_loop(fake_compose, capsys):
    tmp, calls = fake_compose
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), "air", "--index", "1"]) == 0
    assert calls == [("loop", "deep_ocean", 1)]
    assert (tmp / "out" / "audition" / "air2.wav").is_file()
    assert "@stage render air2" in capsys.readouterr().out


@pytest.mark.parametrize("kind, index, needle", [("pad", 4, "there are 4"), ("air", -1, "there are 2"),
                                                 ("arp", 0, "no arp")])
def test_render_job_refuses_bad_loops(fake_compose, capsys, kind, index, needle):
    tmp, calls = fake_compose
    prog = json.loads((tmp / "p.json").read_text())
    (tmp / "p.json").write_text(json.dumps({**prog, "arp": None}))
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), kind, "--index", str(index)]) == 1
    assert needle in capsys.readouterr().out and calls == []


def test_render_job_full(fake_compose, capsys):
    import hashlib
    tmp, calls = fake_compose
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), "full", "--minutes", "2"]) == 0
    built = tmp / "packs" / "1.0.0"
    # the preview plays the build just made — not the highest built version (9.0.0)
    assert calls == [("build", "deep_ocean", "1.0.0", 96), ("preview", "deep_ocean", 2.0, tmp / "out", built)]
    qa = json.loads((tmp / "out" / "qa.json").read_text())
    assert qa["verdict"] == "warn" and qa["issues"] == ["pad1: lufs -20 (warn)"]
    assert qa["version"] == "1.0.0"
    assert qa["manifestSha256"] == hashlib.sha256((built / "pack.json").read_bytes()).hexdigest()
    assert json.loads((tmp / "out" / "program.json").read_text())["slug"] == "deep_ocean"
    assert "@done" in capsys.readouterr().out


def test_render_job_full_refused_build_leaves_no_heard_record(fake_compose, capsys):
    tmp, calls = fake_compose
    out = tmp / "out"
    out.mkdir()
    (out / "program.json").write_text("{}")                 # an earlier render's record
    (out / "qa.json").write_text("{}")
    prog = json.loads((tmp / "p.json").read_text())
    (tmp / "p.json").write_text(json.dumps({**prog, "packVersion": "7.0.0"}))
    assert render_job.main([str(tmp / "p.json"), str(out), "full"]) == 1
    assert "is published" in capsys.readouterr().out
    assert not (out / "program.json").exists() and not (out / "qa.json").exists()
    assert [c[0] for c in calls] == ["build"]


def _heard(tmp, sha="abc123", version="1.0.0", prog=None):
    """What a full render leaves in <out>: the program and the build it previewed."""
    out = tmp / "out"
    out.mkdir(exist_ok=True)
    prog = prog or json.loads((tmp / "p.json").read_text())
    (out / "program.json").write_text(json.dumps(prog))
    (out / "qa.json").write_text(json.dumps({"version": version, "manifestSha256": sha, "verdict": "pass"}))


@pytest.fixture()
def fake_release(monkeypatch, fake_compose):
    import types
    tmp, calls = fake_compose

    class GateError(Exception):
        pass
    state = {"fail": None}

    def approve(pid, version, by, notes, *, expect_sha=None):
        calls.append(("approve", pid, version, by, notes, expect_sha))
        if state["fail"]:
            raise GateError(state["fail"])
        return {"approvedBy": "me"}
    monkeypatch.setitem(sys.modules, "release", types.SimpleNamespace(approve=approve, GateError=GateError))
    return tmp, calls, state


@pytest.mark.parametrize("gate_fails", [False, True])
def test_render_job_approve(fake_release, capsys, gate_fails):
    tmp, calls, state = fake_release
    state["fail"] = "QA failed: pad1: lufs" if gate_fails else None
    _heard(tmp, sha="feedbeef")
    code = render_job.main([str(tmp / "p.json"), str(tmp / "out"), "approve", "--notes=-ok on headphones"])
    # the sign-off is tied to the build the preview played
    assert calls == [("approve", "deepwave.deep_ocean", "1.0.0", None, "-ok on headphones", "feedbeef")]
    committed = tmp / "app_programs" / "deep_ocean.json"
    if gate_fails:
        assert code == 1 and "QA failed" in capsys.readouterr().out and not committed.exists()
        assert list((tmp / "app_programs").iterdir()) == []      # no temp file left behind
    else:
        assert code == 0 and json.loads(committed.read_text())["slug"] == "deep_ocean"


@pytest.mark.parametrize("heard", [
    None,                                                   # never previewed
    {"version": "0.9.0"},                                   # a preview of another packVersion
    {"prog": {"slug": "deep_ocean", "breathDb": 1.0}},      # a preview of another program
    {"sha": ""},                                            # a record from before the sha was kept
])
def test_render_job_approve_needs_the_previewed_build(fake_release, capsys, heard):
    tmp, calls, _ = fake_release
    if heard is not None:
        _heard(tmp, **heard)
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), "approve"]) == 1
    assert "Build + preview" in capsys.readouterr().out
    assert calls == []


def test_render_job_approve_never_downgrades_the_committed_program(fake_release, capsys):
    tmp, calls, _ = fake_release
    committed = tmp / "app_programs" / "deep_ocean.json"
    committed.parent.mkdir()
    committed.write_text(json.dumps({"slug": "deep_ocean", "packVersion": "1.2.0"}))
    _heard(tmp)
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), "approve"]) == 1
    assert "already at packVersion 1.2.0" in capsys.readouterr().out
    assert calls == [] and json.loads(committed.read_text())["packVersion"] == "1.2.0"
    prog = json.loads((tmp / "p.json").read_text()) | {"packVersion": "1.2.0"}   # same version: fine
    (tmp / "p.json").write_text(json.dumps(prog))
    _heard(tmp, version="1.2.0", prog=prog)
    assert render_job.main([str(tmp / "p.json"), str(tmp / "out"), "approve"]) == 0
