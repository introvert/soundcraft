# SoundCraft experiments

Ambient/meditative pieces built by driving [SoundCraft](https://storyteller.ai) (Storyteller's DAW) from scripts through its local control server.

## Studio: design soundscapes in the browser

`studio/` is a local web UI over the compose theme renderer: edit a soundscape
(key, chords, instruments, air, texture, events, arp), sketch it instantly,
render it through Surge XT into a real pack + audition mix, and save the recipe
to `programs/<slug>.json`.

```sh
~/code/mobile/soundfocus-app/generation/.venv/bin/python studio/server.py   # → http://127.0.0.1:8765
```

See [`studio/README.md`](studio/README.md) and the program format in [`programs/README.md`](programs/README.md).

## Polymeter soundscapes

`scripts/hypno.py` renders soundscapes built on the [polymeter interlock](docs/concepts/polymeter-interlock.md)
concept: melodic loops in 5 or 7 against a 16-step grid, voices that take turns, a filter as the
arrangement. There's a hypnotic techno version, meditative ones without beats, and themes that put
the interlock in a synthesized place (rain, jungle, city) with voices above it.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/hypno.py --all          # → tracks/<preset>/{mix.wav, stems/, sequence.json}
.venv/bin/python scripts/hypno.py jungle --minutes 1 --out /tmp/jungle   # a quick look at one preset
.venv/bin/python scripts/evaluate_tracks.py --fun                        # measure the renders
.venv/bin/python -m pytest scripts/test_soundscapes.py -q                # fast checks (~10 s)
```

| File | What's in it |
|---|---|
| `scripts/hypno.py` | the renderer and CLI: score (events on the cycle), instruments, layers, mix |
| `scripts/presets.py` | every preset, as data: overrides on the techno original |
| `scripts/textures.py`, `scripts/voices.py` | synthesized environments, and formant voices |
| `scripts/dsp.py` | shared filters, oscillators, noise, pan, levels, reverb, mastering |
| `scripts/evaluate_tracks.py` | loudness, balance, cycle audibility, entertainment level of a render |

Each soundscape type is described in [`docs/soundscapes/`](docs/soundscapes/README.md); start at [`docs/`](docs/README.md).

## Driving SoundCraft

Start it with the control server enabled:

```sh
SOUNDCRAFT_CONTROL_PORT=47124 /Applications/SoundCraft.app/Contents/MacOS/SoundCraft --control
```

It speaks newline-delimited JSON on `127.0.0.1:<port>`: `{"id", "method", "params"}` → `{"id", "ok", "result" | "error"}`.
`session.inspect` works as a method directly; every menu command runs through `engine.execute`:

```sh
python3 scripts/sc.py engine.commands '{}'          # all ~530 commands with their params
python3 scripts/sc.py track.new '{"kind":"instrument","name":"Pad"}'
```

`scripts/sc.py` is the one client; the v1–v3 scripts import it, and `scripts/paths.py` holds the Surge and SoundCraft audio locations (`SURGE_VST3`, `SURGE_DATA`, `SOUNDCRAFT_AUDIO`).

Notes from 0.6.1:
- Positions accept samples or `{"seconds": n}`; MIDI is 960 ticks per quarter note.
- Third-party **effects** (VST3/CLAP) process fine, but third-party **instruments** load and stay silent, so plugin synths are rendered outside SoundCraft (below) and imported as audio.
- Plugin state can be written (`mix.insert_state`) but not read.

## Rendering Surge XT patches

`scripts/render*.py` use Spotify's [pedalboard](https://github.com/spotify/pedalboard) to host Surge XT, load factory `.fxp` patches
(`jucestate.py` wraps the patch chunk in the JUCE VST3 state format) and render MIDI to WAV loops, with the release tail wrapped onto the start so they loop seamlessly.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt mido   # mido: the v1–v3 render scripts
```

## Versions

| | Session | Sound |
|---|---|---|
| v1 | `v1/Meditative Pad.scraft` | built-in synth pad → layered → Surge (MKS-70 / Growth / Distant) |
| v2 | `v2/Meditative Pad v2.scraft` | Surge Utopia / Smooth Chorus / Planetarium / Sorrowful, wider voicings |
| v3 | `v3/Tibetan Bowls v3.scraft` | synthesized singing bowls (`scripts/bowls.py`): struck + rubbed bowls, tingsha, Surge drone, temple reverb bus — 96 s loop |

v1–v2: D → B♭ → F → C at 60 BPM, 64 s loops, plus sub, glass bells, wind and an octave-up shimmer reverb bus.
Audio (renders, mixes, stems, session audio) is not committed; re-render with the scripts.
