# Front Page Sports Hockey Pro

An original 16-bit-style hockey game for Windows:

- A vertical-scrolling rink and classic 3-button controls.
- 3D-rendered hockey players.
- Exhibition, season and franchise modes (trades, free agents, a draft, development, history).
- Two leagues: our own Front Page Hockey League, or the 32 NHL teams with generated, fictional players.

The skating and puck feel were tuned from measurements of a classic 16-bit hockey game. No code, art, audio or menus from it are used. The game runs on its own, and this repository contains no ROM or ROM-derived data.

## Download
Get the installer or the portable zip from [Releases](../../releases). No Python needed. See [RELEASE_NOTES.md](RELEASE_NOTES.md).

**Team logos:** the game ships with original crests. To use your own logo images, put `<team id>.png` files in `%LOCALAPPDATA%\FrontPageSportsHockeyPro\logos`. A `README.txt` there lists the ids.

## From source
```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
play.bat
.venv\Scripts\python -m pytest -q game\tests
```
- **Code and tools:** see [game/README.md](game/README.md).
- **Project plan and rules:** see [PLAN.md](PLAN.md) and [CLAUDE.md](CLAUDE.md).
- **Release build:** `.venv\Scripts\pip install -r requirements-build.txt`, then `.venv\Scripts\python tools\build_release.py`.

The research notes (`research/`, `specs/`, `tools/genesis/`) document how the reference game was measured. Reproducing them needs your own legally obtained copy of the ROM and the emulator/Ghidra toolkit, neither of which is included.
