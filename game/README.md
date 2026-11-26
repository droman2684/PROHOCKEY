# Front Page Sports Hockey Pro: game

**v1.2.0: the NHL league and team logos**, on top of v1.1.0 (hockey player art), the Phase 4 release (M9, v1.0.0) and Phases 1-3. See `../RELEASE_NOTES.md`.

**Release build:** `.venv\Scripts\python tools\build_release.py` gives `release/FPSHockeyPro-Setup-1.2.0.exe`, `release/FPSHockeyPro-Portable-1.2.0.zip` and `release/portable/FPSHockeyPro/FPSHockeyPro.exe` (smoke-tested headless during the build).

**QA tools:** `tools/soak.py --games 1000`, `tools/qa_probes.py exploit|difficulty`, `tools/perf_probe.py`. Vertical scrolling rink, classic 3-button controls, our own 8-team league, figures from the shared 3D sprite kit's hockey outfit (drawn to the reference sheets in `../art/reference/gemini_templates`).

## Run
```
play.bat                                  title -> main menu -> exhibition setup -> game -> box score
play.bat --quick                          straight into a game with your saved options
play.bat --quick --mode 2v2               2-on-2
play.bat --cpu                            watch CPU vs CPU
play.bat --mode drill                     the M1 skate-and-shoot drill
.venv\Scripts\python game\src\main.py --shots game\shots_m6       screenshots of menus, game, postgame
.venv\Scripts\python game\src\main.py --smoke 16000               the whole app headless (soak)
.venv\Scripts\python game\tools\sim_games.py 20                   CPU-vs-CPU balance probe
.venv\Scripts\python game\tools\season_probe.py 16                quick-sim vs engine calibration
.venv\Scripts\python -m pytest -q game\tests                      143 tests
```

## Leagues and logos
- **League** (exhibition setup and new season/franchise): our **Front Page Hockey League** (8 original teams, the default) or the **NHL** (all 32 teams, 2025-26: real cities, names, abbreviations and colours; generated, fictional players). Both come from `tools/make_league.py` (`data/league.json`, `data/league_nhl.json`). NHL seasons default to 16 playoff teams; the bracket fits 16.
- **Logos:** the game ships no team logos. Each team shows our own crest (a shield in its colours with its abbreviation) on the setup screens, scorebug, playoff bracket and center ice. To use your own, put `<team id>.png` (e.g. `tor.png`, `hbr.png`) in the logos folder: `game/logos` in development, `%LOCALAPPDATA%\FrontPageSportsHockeyPro\logos` in the installed game. A `README.txt` there lists every team id. Restart the game after adding logos. (`src/render/logos.py`)

## Exhibition setup (saved to `saves/options.json`)
League, home and away team, players (1P home / 1P away / **2P versus** / CPU vs CPU), period length (5/10/20/2 min of game clock), difficulty (easy/normal/hard), offsides, icing, penalties, overtime (OT + shootout / sudden-death OT / ties stand), line changes, instant replays, sound.

## Controls (classic 3-button)
| | Offense | Defense / loose puck |
|---|---|---|
| **A** | speed burst | poke check (can draw tripping/hooking) |
| **B** | pass toward the stick; control follows | switch to the skater nearest the puck |
| **C** | tap wrist / hold slap; **C while a pass comes = one-timer** | body check (hits away from the puck or from behind can draw penalties) |
| Faceoff | B or C right after the drop: the quicker swipe wins | |
| ESC / START | pause: resume, instant replay, controls, quit | |

1 player: arrows/WASD + J/K/L (or Z/X/C). 2 players: P1 WASD + J/K/L, P2 arrows + , . /. Pads: Genesis A-B-C = X / A / B, and P2 uses pad 2.

## What's in the game
- **M4 rules and depth:**
  - Rosters (4 forward lines, 3 defense pairs, 2 goalies) from `data/league.json`.
  - Fatigue (energy drains with skating, ×endurance; tired skaters slow down) and line changes at stoppages and on the fly (gassed skaters head to the bench).
  - Offsides (only when the attacking team brings the puck in), no-touch icing (not on a shorthanded team).
  - Minor penalties with delayed calls, the penalty box, power plays and penalty kills, and power-play goals ending the minor.
  - Sudden-death OT capped at the period length, then a 3-round shootout (sudden death after that).
  - Ratings: speed, shot power and accuracy, passing, poke and puck protection, checking, endurance, goalie.
  - Difficulty levels, and stats (G, A, +/-, SOG, hits, PIM, TOI; goalie SA/GA).
- **M5 art and presentation:**
  - Hockey figures from the shared sprite kit (32 facings): helmet and visor, striped jersey, breezers, socks, skates, gloves and the stick in his hands. Poses: a 16-frame skating stride (pushing out and back), glide, skating backwards, slap wind-up / impact / follow-through, wrist shot, pass, check, fall, down, get up, celebrate. Goalies have leg pads, blocker, catcher and a caged mask, with stance, butterfly, glove, blocker and sprawl saves (picked by where the puck met him) and cover. Coloured per team (jersey, trim stripes, breezers), with shadows and ice reflections.
  - A pre-rendered arena: textured ice with skate scratches, full markings, a center logo, boards with our own sponsor panels, glass, crowd.
  - Effects: snow spray, slap-shot ice chips, post sparks, hit shake, goal light.
  - A broadcast scorebug with the PP clock, banners for goals, penalties and stoppages, name tags, and charge meters.
  - Automatic goal replays and on-demand replay from the pause menu.
  - Original synthesized audio (stick, slap, boards, post, check, whistle, horn, crowd, organ).
- **M6 complete exhibition:**
  - Our own title, main menu, exhibition setup, controls screen, pause menu.
  - Postgame: final score, three stars, team stats (shots, hits, PIM, PP, faceoffs), scoring summary, per-team box scores with goalie lines.
  - 2-player versus, options persistence, a whole-app soak test.

## Season and franchise (M7/M8): main menu -> SEASON or FRANCHISE
- **New league:** pick your team, games per team (14/28/56/84), playoff teams (4/8), series length (1/3/5/7), and salary cap on/off. Period length, difficulty and rules come from your exhibition options.
- **Hub:**
  - Play your next game in the real engine (it's recorded and the rest of the day is simulated), or sim a day, 7 days, to the playoffs, or through the playoffs.
  - Standings (W-L-OTL, points, GF/GA, diff, streak), leaders (points, goals, assists, PIM, save %, wins), your roster with season stats and contracts, the playoff bracket, awards.
- **Season mode** ends after the playoffs with awards: MVP, scoring title, goals leader, top goalie, top defenseman, top rookie.
- **Franchise mode** adds:
  - Lines (swap two players of a position) and injuries.
  - Transactions: trades (the CPU accepts when it gains value, under the cap, keeping two goalies), free agents at their asking price, call-ups and send-downs (24 active, 12 reserve), releases.
  - The offseason: development, aging and retirement → re-sign your expiring players → a 3-round draft with scouting fog (reverse standings, champion last) → free agency → the next season.
  - History: champions and MVPs, single-season records, career points.
- Saves auto-save to `game/saves/season.json.gz` / `franchise.json.gz`. The logic is pygame-free in `src/hockey/franchise.py`, and the screens are in `src/render/league_ui.py`.
- **Quick-sim** is calibrated against the engine (`tools/season_probe.py`): about 2.9 goals and 24 shots per team per 5-minute-period game in both. A 10-year franchise soak keeps league strength steady (65-67 overall), rosters within limits, payrolls under the cap, and champions varied.

## Balance (sim_games.py, 10 full games, 2026-11-26)
6.0 goals/game, 46 shots, 12.9% shooting, 3.3 penalties, ~7 offsides, ~16 knockdowns, ~7 on-the-fly line changes a game.

## Code map
| Path | What |
|---|---|
| `src/hockey/game.py` | The game: rosters/lines/fatigue, faceoffs, clock, offsides, icing, penalties/PP, OT/shootout, human (P1/P2) and CPU control, stats |
| `src/hockey/league.py`, `data/league.json`, `tools/make_league.py` | Original league + rating→sim multipliers |
| `src/hockey/boxscore.py` | Team lines, skater/goalie rows, three stars |
| `src/hockey/skater.py`, `puck.py`, `goalie.py`, `rink.py` | Physics (NHL '94-measured skating and puck) |
| `src/ai/skater_ai.py`, `ai/pursuit.py` | CPU states (carry/support/pursue/mark/chase/position), onside support, bench trips |
| `src/render/arena.py`, `figures.py`, `figpack.py` | Hi-res arena + kit figures (`assets/figures`, baked by `tools/bake_hockey_figures.py` from the kit's hockey outfit: football repo `render/poses_hockey.py`, exported with `tools/export_sprite_kit.py hockey`) |
| `src/render/broadcast.py`, `fx.py`, `replay.py`, `screens.py` | HUD, effects, replay, menus/postgame |
| `src/engine/` | Fixed step + interpolation (from football), per-player input, controls, options, camera, synthesized audio |
| `src/render/rink_view.py`, `hockey/drill.py` | The M1 drill (legacy low-res view) |
