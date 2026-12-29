# SoundCraft Studio

A local browser UI for designing soundscapes with `compose` (the theme-pack
renderer in soundfocus-app). Pick a theme or start a new one, tweak it, hear
it, render it for real, and save the **program** (the recipe) to
`programs/<slug>.json`. Format and how the app gets it: [`programs/README.md`](../programs/README.md).

```sh
cd ~/code/experiments/soundcraft
~/code/mobile/soundfocus-app/generation/.venv/bin/python studio/server.py
open http://127.0.0.1:8765
```

It runs with the generation venv (the one from HANDOVER §1) because renders
import `compose`. It needs a soundfocus-app checkout of `main` (compose, the
program format and `release.py` live there), Surge XT and ffmpeg, the same as
`compose.build`. Surge's location is found per platform; set `SURGE_VST3` /
`SURGE_DATA` if yours is elsewhere. Approving needs the Dart SDK on PATH
(`dwpack validate`).

| Env var | Default |
|---|---|
| `SOUNDFOCUS_GENERATION` | `~/code/mobile/soundfocus-app/generation` |
| `SURGE_DATA` / `SURGE_VST3` | the platform's Surge XT install (compose/surge.py) |
| `STUDIO_PORT` | `8765` (binds 127.0.0.1 only) |

## What it does

- **Library.** Saved programs (`programs/`) and the built-in themes from
  `compose/themes.py` (or the approved program that replaced one, in
  `compose/programs/`), loaded live, as starting points. A dot marks slugs
  that have a render.
- **Editor**, in tabs (Sound, Harmony, Layers, Space, Events, Arp, Advanced):
  - Chords: type a chord name (`Am9`, `Fmaj7`, `G6/9`, `C/E`) for a spread
    voicing like the built-in themes, click a keyboard to add or remove notes
    (alt-click sets the top line), move by semitone or octave, copy to the next
    chord. Each chord shows its detected name.
  - Change key in one click: tonic, chords, top lines, air and arp tones and
    event pitches move together.
  - Patches are picked from a searchable list grouped by folder, with the ones
    the built-in themes use marked.
  - "Fit to chords" fills air or arp tones with notes shared by the four chords.
  - Undo and redo (⌘Z / ⇧⌘Z), with each click its own step.
  - It validates as you type (a tab with a problem is underlined) and shows the
    engine's resulting whole-mix low-pass. The raw program JSON is under Advanced.
- **Sketch.** An instant Web Audio stand-in: the chords in order with the
  crossfade, halo, top line and breath, the drone, air, texture, events and arp,
  through the program's bands and reverb. Edits are heard live. Instruments are
  simple oscillators and noise, so use it for harmony, pacing and balance, not
  timbre.
- **Render.** Runs compose in a subprocess, one at a time, with the log
  streamed into the page:
  - *Audition one loop*: a single pad (chord), air or arp loop through Surge,
    raw and before mastering, in a few seconds →
    `compose/<slug>/audition/`.
  - *Build + preview*: the real pipeline, `compose.build` (render, master,
    encode, manifest, QA) into `generation/output/packs/deepwave.<slug>/<packVersion>/`,
    then `compose.preview` of *that* build → `compose/<slug>/` (`mix.wav`,
    `mix_open.wav`, `mix_shipped.wav`, `stems/`, `layers/`, `preview.json`), plus
    the QA verdict with the build's version and `manifestSha256` (`qa.json`) and
    the program it was rendered from (`program.json`). A packVersion that is
    already approved or published is refused (raise `packVersion`): it is what
    was signed off or shipped. Previews are at most 10 minutes.
- **Listen.** Players for the mixes, every stem (with its in-mix LUFS) and loop,
  with a warning when the program has changed since that render.
- **Save / Download / Import / Duplicate.** Save writes `programs/<slug>.json`
  (⌘S). Saving under a built-in theme's slug keeps your edit as a program and
  leaves `themes.py` unchanged, but rendering it rebuilds `deepwave.<slug>`
  from your edit: duplicate first to keep both.

- **Approve for release.** After you have listened to a *Build + preview* of
  exactly the current program, this records the sign-off with
  `release.py approve` (it runs the release gates: QA, `dwpack validate`,
  licence) for the build that preview played — refused if that build has been
  replaced since (its `manifestSha256` no longer matches `qa.json`) — and copies
  the program into the app repo's `generation/compose/programs/` (refused if a
  higher `packVersion` is already committed there). The panel shows whether the latest build is
  approved, rebuilt since its approval, and which version is live. Commit the
  program and `generation/catalog/approvals.json` in soundfocus-app.

Shipping itself (`release.py publish` for remote, `release.py bundle` for the
app binary) stays a command: see soundfocus-app `docs/SOUNDSCAPE_PIPELINE.md`.

## Files

| | |
|---|---|
| `server.py` | stdlib HTTP server + JSON API, job runner |
| `render_job.py` | one job (subprocess): `full`, a single `pad`/`air`/`arp` loop, or `approve` |
| `program.py` | re-exports the program format from soundfocus-app `generation/compose/program.py` |
| `web/` | the UI (no build step, ES modules): `app.js` entry (library, save, validation), `state.js` undo/redo, `editor.js` tabs, `widgets.js` controls, `model.js` program rules, `sketch.js` Web Audio sketch, `jobs.js` renders and Listen, `music.js` note and chord names |
| `web_smoke.mjs` | browser smoke test against a running server: `node studio/web_smoke.mjs http://127.0.0.1:8765` (needs Playwright) |
| `test_studio.py` | round-trips every built-in theme, validation, API, file serving, render jobs with a fake renderer (`python -m pytest studio/`) |

API: `GET /api/env`, `GET /api/programs`, `GET|PUT|DELETE /api/programs/<slug>`
(`?source=builtin` to read a theme), `POST /api/validate`, `POST /api/jobs`
`{program, kind: full|pad|air|arp|approve, index, minutes, notes}` (`index`:
pad 0–3, air 0–1, arp 0–3; `minutes` 0.5–10, default 3; `notes` for approve),
`GET /api/jobs` (the last 20), `GET /api/jobs/<id>`, `DELETE /api/jobs/<id>`
(cancel: stops the job and its child processes; it ends `failed` with stage
`cancelled`), `GET /api/renders/<slug>`, `GET /renders/<slug>/<file>` (with
`Range`, so players can seek). Errors are JSON: `{"error": …}` or
`{"errors": […]}`; bodies over 2 MB get 413. Requests whose `Host` or `Origin`
isn't localhost get 403 (DNS rebinding, other sites' pages).
