# Front Page Sports Hockey Pro: Claude Code project guide

An original hockey game. Its feel (skating momentum, puck physics, checking, pace) is informed by studying the NHL Hockey '94 Genesis ROM. The ROM is a **reference specimen**, never part of the game.

Read first: `PLAN.md` (milestones), `HOCKEY_BUILD_GUIDE.md` (phases R0-R6 / G0-G4), `FOOTBALL_CODEBASE_GUIDE.md` (the code donor), `BASEBALL_CODEBASE_GUIDE.md`.

## Rules (carried over from the football project)
1. Never modify the ROM. `original/` is read-only; tools use `work/nhl94.bin`. The ROM also self-checks (`$0FFAC0`) and hangs if patched.
2. Document before building. Every finding goes into `research/` or `specs/` with a confidence label: CONFIRMED / HIGH CONFIDENCE / LIKELY / SPECULATIVE / UNKNOWN.
3. Separate evidence, inference and hypothesis. Uncertain symbols get uncertain names (`Maybe_`, `Unknown_`).
4. Reproducibility: each number names its recording (`research/recordings/rN`), script (`tools/genesis/`) and analysis command (`tools/genesis/nhl94_ram.py`).
5. No ROM code, graphics, audio, names or **menus** in the game. NHL '94's front end is out of scope for research too (user direction, 2026-11-26); drive through it only to reach gameplay.
6. Original identity: our own league, teams, UI, presentation. Exception (user, 2026-11-26): an optional **NHL league** of the 32 real teams (cities, names, abbreviations, colours) with generated, fictional players (`data/league_nhl.json`). We ship **no NHL or team logos**: teams show our own crests unless the user drops their own images in the logos folder (`render/logos.py`). Our 8-team league stays the default.
7. Simulation code is pygame-free and deterministic (seeded RNG, fixed 60 Hz step); render interpolation as in football.
8. The game must run with the ROM deleted.

## Layout
```
original/      read-only ROM master          work/          working copy for tools
GenesisAnalysis/  emulators, Ghidra, JDK 25   research/      findings + recordings/
disassembly/   generated/ (Ghidra exports, linear.asm), ghidra_project/
tools/         inspect_genesis.py, rom_layout_scan.py, genesis/ (Lua recorders, Ghidra scripts, nhl94_ram.py)
specs/         gameplay, skating, puck specs        game/  (Phase 1, from the football engine)
```

## Key facts so far
- Objects: `$FFB04A + n*$80`. Slots 0-5 team A (5 = goalie), 6-11 team B (11 = goalie), 12/13 nets, 14 puck, 15 shadow. X/Y/Z 16.16 at `+00/+14/+18`; velocity words at `+28/+2A/+2C`.
- Scale ≈3.02 units/ft. Top skate speed ≈41.5 ft/s; glide ×0.985/frame; puck gravity ≈30 ft/s².
- Game clock = 2.5× real time; period options 5/10/20 min.

## Game (v1.0.0 - Phase 4 release)
`game/README.md` has the run commands, controls and code map. The sim is `game/src/hockey/game.py` (+ `ai/`). Run tests with `.venv/Scripts/python -m pytest -q game/tests`; balance with `game/tools/sim_games.py`; QA with `game/tools/soak.py`, `qa_probes.py`, `perf_probe.py`. Build the release with `.venv/Scripts/python tools/build_release.py` (PyInstaller -> `release/`). Runtime paths go through `game/src/paths.py` (saves in %LOCALAPPDATA% when frozen).

## Environment
`.venv/Scripts/python` (numpy, capstone, pygame-ce). Ghidra needs `JAVA_HOME=GenesisAnalysis/jdk-25`. See `research/emulator-harness.md`.
