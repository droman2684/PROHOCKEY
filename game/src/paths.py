"""Where the game's files live (M9).

Read-only data and assets sit next to the code: the repo's game/ folder in development, or
PyInstaller's bundle folder (sys._MEIPASS) in a release build. Saves must be writable, so a
release build keeps them in %LOCALAPPDATA%/FrontPageSportsHockeyPro/saves; development keeps
using game/saves. HOCKEY_SAVES overrides both (tests, portable installs).
"""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) if FROZEN else Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ASSETS = ROOT / "assets"


def saves_dir():
    env = os.environ.get("HOCKEY_SAVES")
    if env:
        return Path(env)
    if FROZEN:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
        return base / "FrontPageSportsHockeyPro" / "saves"
    return ROOT / "saves"


SAVES = saves_dir()


def logos_dir():
    """Team logo images the user supplies (render/logos.py); HOCKEY_LOGOS overrides."""
    env = os.environ.get("HOCKEY_LOGOS")
    if env:
        return Path(env)
    if FROZEN:
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "FrontPageSportsHockeyPro" / "logos"
    return ROOT / "logos"


LOGOS = logos_dir()
