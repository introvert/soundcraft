"""Machine-specific locations for the legacy v1–v3 scripts, overridable by env var.

    SURGE_VST3       Surge XT plugin      default /Library/Audio/Plug-Ins/VST3/Surge XT.vst3
    SURGE_DATA       Surge XT data dir    default /Library/Application Support/Surge XT
    SOUNDCRAFT_AUDIO SoundCraft's audio   default ~/Music/SoundCraft/Audio Files
"""
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SURGE_VST3 = os.environ.get("SURGE_VST3", "/Library/Audio/Plug-Ins/VST3/Surge XT.vst3")
SURGE_DATA = os.environ.get("SURGE_DATA", "/Library/Application Support/Surge XT").rstrip("/") + "/"
SC_AUDIO = str(Path(os.environ.get("SOUNDCRAFT_AUDIO", "~/Music/SoundCraft/Audio Files")).expanduser()) + "/"
