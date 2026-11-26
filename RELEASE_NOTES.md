# Front Page Sports Hockey Pro 1.2.0

## New in 1.2
- **NHL league:** all 32 teams with their cities, names, abbreviations and colours. Players are generated and fictional.
  - Pick the league in exhibition setup or when starting a season or franchise.
  - Our Front Page Hockey League stays the default.
  - NHL seasons default to 16 playoff teams, and the bracket fits 16.
- **Team logos:** every team has a crest in its colours on the setup screens, scorebug, playoff bracket and center ice.
  - To use your own logo images, put `<team id>.png` (e.g. `tor.png`) in `%LOCALAPPDATA%\FrontPageSportsHockeyPro\logos` and restart the game. A `README.txt` there lists the ids.
  - The game ships no NHL or team logos.

## New in 1.1
- **Real hockey players:**
  - **Skaters:** helmets with visors, striped jerseys (yoke, arm and hem stripes in the team trim), breezers, striped socks, skates and gloves.
  - **Goalies:** tall leg pads, a blocker, a catching glove and a caged mask.
- **The stick is part of the player** and follows every move: carrying the puck, the slap-shot wind-up, impact and follow-through, wrist shots, passes, checks and celebrations.
- **New animation:**
  - A real skating stride that pushes out to the side and back, a glide when coasting, and skating backwards.
  - Goalie saves that match the shot: butterfly, glove, blocker and sprawl.
- Saves, options and franchises from 1.0 carry over unchanged.


An original hockey game: a vertical-scrolling rink, classic 3-button controls, and an original 8-team league. Its skating and puck feel come from measurements of a classic 16-bit hockey game. No code, art, audio, names or menus from it are used, and the game runs without it.

## Install
- **Setup:** `FPSHockeyPro-Setup-1.2.0.exe` installs to `%LOCALAPPDATA%\Programs\FPSHockeyPro` with desktop and Start-menu shortcuts.
- **Portable:** unzip `FPSHockeyPro-Portable-1.2.0.zip` anywhere and run `FPSHockeyPro.exe`. No Python needed.
- **Uninstall:** run `uninstall.ps1` from the installer folder, or delete the folder and shortcuts.
- **Saves** (options, controls, season, franchise) live in `%LOCALAPPDATA%\FrontPageSportsHockeyPro\saves`. Reinstalling or uninstalling never touches them.

## What's in 1.0
- **Exhibition:**
  - 1P vs CPU (home or away), 2P versus on one keyboard or two pads, CPU vs CPU.
  - Period lengths 2/5/10/20 minutes (the game clock runs 2.5× real time).
  - Easy/Normal/Hard, with toggles for offsides, icing, penalties, overtime (OT + shootout / sudden death / ties) and line changes.
- **On the ice:**
  - Momentum skating, a 3D puck with real gravity, wrist and slap shots, one-timers, passing.
  - Body and poke checks, penalties and power plays, lines and fatigue.
  - Faceoffs won on timing, angle-cutting goalies.
- **Presentation:**
  - 3D-rendered hockey players in team colours (helmets and visors, striped jerseys, breezers, skates, sticks; goalies with pads, blocker and catcher), an arena with crowd and boards.
  - Snow spray, goal light, broadcast scorebug, goal and penalty banners.
  - Automatic and on-demand instant replay, original synthesized sound.
- **Season:** schedule (14-84 games), standings, leaders, awards, playoffs (4 or 8 teams, best of 1-7). Play your games or sim them; the sim is calibrated against the real game.
- **Franchise:** everything in Season, plus:
  - Lines and injuries.
  - Trades, free agents, call-ups and releases, contracts and a salary cap.
  - A 3-round draft with scouting.
  - Player development, aging and retirement.
  - History and records, year after year.
- **Options:**
  - Fullscreen (F11), volume, game speed (100/85/70%).
  - Auto-switch on defense, aim assist, colour-blind-safe team shape markers, large HUD text.
  - Keyboard remapping and reset.

## Controls
| | Offense | Defense |
|---|---|---|
| A (J/Z, pad X) | speed burst | poke check |
| B (K/X, pad A) | pass | switch skater |
| C (L/C, pad B) | tap = wrist shot, hold = slap shot, during a pass = one-timer | body check |
| Esc / Start | pause: resume, replay, controls, quit | |

2 players on one keyboard: P1 WASD + J/K/L, P2 arrows + , . /

## Quality checks for this release
- 143 automated tests.
- A 1,000-game soak with random teams, rules and formats, checked every tick for the puck and players staying in the rink, empty lineups and stat consistency.
- Performance: startup under 1 s; frame time p50 2.5 ms, p99 5.3 ms, max 8.4 ms against the 16.7 ms budget of 60 fps; about 157 MB of memory.
- Balance: about 5-6 goals and 46-52 shots a game, about 3 penalties, about 7 offsides.
  - Easy/Normal/Hard move the goal differential about +0.75 / 0 / -0.65 at equal skill, before the CPU's sharper play on Hard.
- Exploit probe: no spot or shot type scores more than about 35% against a set goalie. A telegraphed full slap shot from the slot used to score 55-60%, and now the goalie squares up to it.
- ROM independence: the built game runs from a folder outside the project, and the bundle contains no ROM, savestate or research files.

## Known limits
- **Franchise contracts:** free agents sign at their asking price (no negotiation), and CPU teams don't trade with each other.
- **Playoff overtime** is one sudden-death period, then a shootout.
- **Remapping** covers the keyboard. Controllers use the standard layout.
