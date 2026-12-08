"""Soundscape programs: the saved recipe for one soundscape, as JSON.

The format, conversion (`from_theme` / `to_theme`) and validation live in the
app repo now, next to the renderer that consumes them:
`soundfocus-app/generation/compose/program.py` (reference:
`compose/programs/README.md` there). This module re-exports it so the Studio
server, render jobs and tests keep importing `program`.

`generation/` (SOUNDFOCUS_GENERATION) must be on sys.path, as for every render.
"""
from __future__ import annotations

try:
    from compose.program import (AIR_PROCS, CATEGORIES, DEFAULT_PACK_VERSION, EVENT_SYNTHS,  # noqa: F401
                                 FORMAT, SCAPES, SLUG, VERSION, ProgramError, from_theme, to_theme,
                                 validate)
except ImportError as e:                                # pragma: no cover — checkout missing or too old
    raise SystemExit(
        "SoundCraft Studio needs soundfocus-app's generation/ on main (compose/program.py). "
        "Set SOUNDFOCUS_GENERATION to that folder and pull main.") from e
