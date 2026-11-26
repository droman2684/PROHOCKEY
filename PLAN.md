# Front Page Sports Hockey Pro: Development Plan

**Goal:** an original hockey game with a retro feel and modern presentation. The skating, puck, and hitting feel is informed by studying NHL Hockey '94 (Genesis). The game is built on our football engine and shared sprite pipeline, and grows from a playable prototype into a full game with seasons and franchise mode.

**Where we are (2026-11-26):** **Phase 0 in progress.**
- **Done:** F0.1 setup, F0.2 cartridge/layout, most of F0.3 (boot, VBlank, game clock, cadence), F0.4 (object records, rink scale), F0.5 skating v1, and the puck physics part of F0.6.
- **Open:** goalie save model, shot charge, passing target, checking, AI, rules, and the controlled-skater and score variables. These need human-play recordings (`tools/genesis/nhl94_record_human.lua`) or code traces. See `research/open-questions.md`.

**Source documents:**
- `HOCKEY_BUILD_GUIDE.md`: research phases R0–R6, build phases G0–G4, football→hockey module map, rules. **This plan schedules that guide.** Task IDs (R1.2, G0.5, …) refer to it.
- `FOOTBALL_CODEBASE_GUIDE.md`: the code donor (engine, GPU render, UI kit, AI, franchise).
- `BASEBALL_CODEBASE_GUIDE.md`: the spin-off precedent and the alternative Blender sprite pipeline.

**How to read this** (same as baseball's PLAN.md):
- **Epic:** a big area of the game.
- **Feature:** a shippable piece of an epic.
- **Story:** one user-facing slice ("as a player I can…").
- Detailed tasks are written when a feature starts. Each milestone ends with a **user sign-off** playtest.

---

## Phases and milestones

| Phase | Milestone | Playable / verifiable result |
|---|---|---|
| **0. Study** | **M0: Research foundation** | ROM mapped; skater and puck RAM records confirmed; skating, puck, and shot numbers measured; `specs/gameplay-spec.md` v1 written (guide R0–R5) |
| **1. Prototype** | **M1: Skate and shoot** **[signed off 2026-11-26]** | One skater on an original rink: momentum skating, puck carry, shoot on a goalie, score a goal |
| | **M2: 2-on-2 prototype** **[signed off 2026-11-26]** | 2 skaters + goalie per side: passing, one-timers, body checks, loose-puck battles, AI pursuit |
| | **M3: 5-on-5 prototype game** **[PROTOTYPE COMPLETE: signed off 2026-11-26]** | Full 5-on-5 with goalies, faceoffs, whistles, clock, three periods, score, placeholder art. Plays start to finish vs the CPU, headless and on screen |
| **2. Robust game** | **M4: Rules and depth** **[signed off 2026-11-26]** | Offsides, icing, penalties, power play/PK, line changes, fatigue, OT/shootout, ratings that matter, difficulty levels |
| | **M5: Art, animation, presentation** **[signed off 2026-11-26]** | Shipping-quality skaters and goalies, arena, ice, HUD, broadcast cameras, replay, original audio |
| | **M6: Complete exhibition** **[signed off 2026-11-26]** | Menus, team select, 1P vs CPU, 2P local, options, controls screen, stats/box score, stable and fast |
| **3. Seasons and franchise** | **M7: Season** **[signed off 2026-11-26]** | Schedule, standings, player/goalie stats, leaders, awards, playoffs, quick-sim |
| | **M8: Franchise** **[signed off 2026-11-26]** | Multi-season: roster management, trades, free agency, draft, development and aging, contracts/cap, history and records |
| **4. Release** | **M9: 1.0** **[implemented 2026-11-26: release built, awaiting user sign-off]** | Packaging, performance, accessibility, QA/balance, **runs with the ROM deleted** |

**Build order:** M0 research runs first, but only R0–R4 block M1. R5 and R6 can run alongside M1–M2, since each slice needs only the research for its own mechanic.

```text
R0 ─ R1 ─ R2 ─ R3 ─ R4 ──┬── M1 ── M2 ── M3 (prototype) ── M4 ── M5 ── M6 ── M7 ── M8 ── M9
                         R5 ──┘     │
                              R6 ───┘
```

---

# PHASE 0: STUDY (milestone M0)

## E0. Research and reverse engineering

Follows the `HOCKEY_BUILD_GUIDE.md` research phases. All work runs on a ROM **copy** with `GenesisAnalysis/` tools, and every finding carries a confidence label.

| Feature | Guide tasks | Deliverable | Blocks |
|---|---|---|---|
| F0.1 Project setup | R0.1–R0.6 | `original/`, hockey `CLAUDE.md`, repo skeleton, `tools/inspect_genesis.py`, ported `tools/genesis/nhl94_*`, BizHawk savestates + Lua frame dump | everything |
| F0.2 Cartridge layout | R1.1–R1.4 | `research/rom-layout.md`, Ghidra exports, boot path, VBlank/HBlank roles | F0.3 |
| F0.3 Loop, states, input | R2.1–R2.4 | `game-loop.md` state table, **logic cadence** (Q-H01), `input.md` | F0.4 |
| F0.4 Skater, puck, rink, camera records | R3.1–R3.5 | `skater-state.md`, `puck-state.md`, `memory-map.md`, rink coordinates + unit scale (Q-H06), `camera.md` | M1 |
| F0.5 Skating feel | R4.1–R4.6 | `specs/skating-spec.md` (top speed, accel ramp, glide decay, steer rate, stops, backwards, ratings effect) | M1 |
| F0.6 Puck, passing, shooting, goalie | R5.1–R5.6 | `puck-spec.md`, `shooting-spec.md`, `goalie-spec.md`, `passing.md` | M1 (shots), M2 (passing) |
| F0.7 Contact, AI, rules | R6.1–R6.7 | `checking.md`, `ai.md`, `faceoffs.md`, `penalties.md`, `lines-fatigue.md`, `rules-clock.md` | M2 (checks/AI), M4 (rules) |
| F0.8 Gameplay spec v1 | — | `specs/gameplay-spec.md`, the plain-English spec with numbers | M3 sign-off |

Stories:
- As the developer, I can reproduce every research number from a named savestate, recording, and script.
- As the developer, I can read `open-questions.md` and see which questions are open or resolved and what evidence settled them.

**M0 exit:** F0.1–F0.5 done and F0.6 at least for shooting and goalies. Q-H01, Q-H02, and Q-H06 resolved.

---

# PHASE 1: PROTOTYPE (milestones M1–M3)

The prototype uses **placeholder art**: football-kit figures recolored, or simple shapes. Feel comes first; looks come in M5.

## E1. Foundation (guide G0)

- **F1.1 Scaffold from football.** Own `.venv`, pygame-ce. Copy `engine/` (fixed step + `Interpolator`, input, controls, camera, display, gpu, recorder, audio), render infrastructure (gfx, gpu, ui_kit, theme, hud, menus, transition, fx, pause), and the test harness (`tools_sim.py`, `gpu_fake.py`, `test__env.py`). Delete football-only modules. (G0.1–G0.3, G0.7)
- **F1.2 `hockey/` sim package.** Pygame-free and deterministic (seeded RNG): `rink.py`, `skater.py`, `puck.py`, `goalie.py`, `play_state.py`, `rules.py`. (G0.5)
- **F1.3 `tuning.json`.** A "why" for every number, citing the spec doc. (G0.6)
- **F1.4 Headless `--shots` and sim runner.** Screenshots for visual review, plus a `tools/sim_game.py` that plays CPU-vs-CPU games headless.
- Stories: *I can launch the game and see an empty rink. `pytest` is green. A headless run is bit-for-bit repeatable for a given seed.*

## E2. Rink and camera

- **F2.1 Rink geometry.** 200×85 ft surface with rounded corners, goal lines, blue lines, red line, creases, faceoff dots, nets. Boards are a collision shape.
- **F2.2 Camera.** Follows the puck with lead, clamped to the rink. The orientation (vertical vs horizontal) is decision **D1**, prototyped both ways with `--shots`.
- Stories: *I always see the puck and enough space ahead of it to pass or shoot.*

## E3. Skating (M1 core)

- **F3.1 Momentum skating.** Adapt football `Player.drive` / `_drive_momentum` to skating-spec numbers: accel ramp, long glide, steering arc, hard stop (snow spray), backwards skating.
- **F3.2 Controlled-player switching.** Switch to the skater nearest the puck, with a manual-switch button.
- **F3.3 Board collisions.** Skaters slide along the boards and don't pass through them.
- Stories: *Skating feels heavy and fast. I can carve wide turns at speed and stop hard on a button.* Tests: bounds, decay matches spec, determinism.

## E4. Puck (M1 core)

- **F4.1 Puck physics.** Sliding friction, board/glass restitution, post hits, optional height (Q-H02) for saucer passes and lifted shots.
- **F4.2 Possession.** Pickup radius, stick-handle offset in front of the carrier, loose-puck pickup priority.
- Stories: *A loose puck slides and bounces believably off the boards. Carrying the puck feels attached but not glued.*

## E5. Shooting and goalies (M1 → M2)

- **F5.1 Shots.** Wrist shot (tap) and slap shot (hold-to-charge meter; reuse the football kick-meter idea), aim from stick direction.
- **F5.2 Goalie v1.** Angle/depth positioning, reaction delay, save model from goalie-spec (geometry + probability), rebounds, freezing the puck (whistle).
- **F5.3 Goal detection.** The whole puck crosses the goal line between the posts. Goal → celebration → center faceoff.
- **M1 sign-off:** *I skate in, shoot, and sometimes score on a goalie who sometimes saves.*

## E6. Passing and one-timers (M2)

- **F6.1 Passing.** Receiver chosen by facing cone (per research Q-H03), pass speed, interceptions by sticks in the lane.
- **F6.2 One-timer.** Shoot during the pass-arrival window (Q-H05).
- Stories: *I can pass tape-to-tape and blast a one-timer.*

## E7. Contact (M2)

- **F7.1 Body checks.** Activation distance, speed and weight ratings, knockdown time, puck knocked loose (adapt football `contact.py`).
- **F7.2 Stick checks.** Poke check and hook (later tied to penalties in M4).
- **F7.3 Skater-to-skater collisions.** No overlap, bump-off.
- Stories: *A big hit flattens the carrier and the puck squirts free.*

## E8. Team AI (M2 → M3)

- **F8.1 Pursuit.** Reuse football `ai/pursuit.py` for chasing the puck carrier and loose pucks.
- **F8.2 Positional play.** Offense supports the carrier (open-lane seeking, net-front presence); defense uses man/zone positioning (adapted from `ai/coverage.py`), forechecks, and backchecks.
- **F8.3 CPU decisions.** When to pass, shoot, dump in, or check.
- **F8.4 Goalie AI v2.** Tracks passes across the crease and plays the puck behind the net.
- Stories: *CPU teammates go to useful spots instead of clumping. The CPU team attacks and defends credibly.* Metric: a clumping/spacing regression test.

## E9. Game flow (M3)

- **F9.1 Faceoffs.** Setup positions, drop timing, a win from button timing plus rating.
- **F9.2 Whistles.** Goal, goalie freeze, puck out of play; restart at the correct faceoff dot.
- **F9.3 Clock and periods.** Configurable period length, 3 periods, intermission screen, final horn.
- **F9.4 Minimal HUD.** Score, clock, period, shots.
- **M3 sign-off ([PROTOTYPE COMPLETE]):** *I play a whole 5-on-5 game vs the CPU from opening faceoff to final horn, and `sim_game.py` finishes 100 headless games with no crashes or stuck states.*

---

# PHASE 2: ROBUST GAME (milestones M4–M6)

## E10. Rules depth (M4)

- **F10.1 Offsides and icing.** Each has an on/off option.
- **F10.2 Penalties.** Tripping, hooking, roughing, interference, holding: a detection model, the delayed-penalty call, penalty box, power play and penalty kill, PP goal ends a minor.
- **F10.3 Overtime.** Sudden-death OT (3-on-3 or 5-on-5 as an option) and a shootout mode.
- **F10.4 Pulling the goalie.** Manual pull and CPU logic late in games.

## E11. Lines, fatigue, ratings (M4)

- **F11.1 Lines.** 4 forward lines, 3 defense pairs, PP and PK units; auto/manual line changes on the fly and at whistles.
- **F11.2 Fatigue.** Shift energy drains speed and reaction (adapt football `fatigue.py`).
- **F11.3 Ratings.** Skater (`skating`, `accel`, `agility`, `shot_power`, `shot_accuracy`, `passing`, `puck_control`, `checking`, `defense`, `endurance`, `aggression`) and goalie (`reflexes`, `positioning`, `glove`, `blocker`, `rebound_control`) ratings, each wired to a sim effect with a test proving it matters.
- **F11.4 Difficulty.** Easy/Normal/Hard as AI and tuning profiles (football `difficulty.py` pattern).
- **M4 sign-off:** *Penalties, power plays, and line changes work. Better players feel better. Difficulty is noticeable.*

## E12. Art and animation (M5)

- **F12.0 Sprite pipeline (decision D2).** Football's Python `figure3d`/`figpack` kit vs baseball's Blender/MPFB human bake.
- **F12.1 Skater and goalie outfits.** Helmet, jersey with numbers, pants, socks, skates, stick; goalie pads, blocker, glove, mask. Recolorable for team colors.
- **F12.2 Animation sets.** Stride, glide, crossovers, hard stop, backwards, stick-handle, wrist/slap shot, pass, one-timer, check, fall and recover, fight (optional), celebrate; goalie stance, butterfly, kick, glove, blocker, poke, cover.
- **F12.3 Arena.** Ice texture with wear/scratches, markings, boards with ad panels (original), glass, nets, bench and penalty box, crowd bowl, lighting (reuse football stadium/lighting).
- **F12.4 Effects.** Snow spray on stops, puck trail on hard shots, glass shake, goal light.

## E13. Presentation and audio (M5)

- **F13.1 Broadcast HUD.** Scorebug, penalty timers, shot meter, player names, goal and penalty stings (football `broadcast`, `stings`).
- **F13.2 Replay.** Goal replays and manual replay **on the GPU path** (baseball's recorder skips GPU canvases; fix that here).
- **F13.3 Cameras.** Gameplay camera polish, faceoff zoom, goal cam.
- **F13.4 Original audio.** Skate carve, puck hits, boards, post ping, horn, crowd reaction, organ stings, arena music (football `make_sounds.py`/`make_music.py`).
- **M5 sign-off:** *It looks and sounds like a finished modern-retro hockey game, at full speed.*

## E14. Modes, menus, stats (M6)

- **F14.1 Front end.** Title, exhibition setup (teams, period length, rules toggles, difficulty), 1P vs CPU, 2P local vs or co-op, controls remapping screen, options, pause menu.
- **F14.2 Teams for exhibition.** League data per decision D3; team editor (football `team_editor`).
- **F14.3 In-game stats.** Shots, hits, faceoffs, PP, time on ice, box score, three stars, postgame screen.
- **F14.4 Stability and performance.** Long-session soak test, p99 frame time target, suspend/resume mid-game (football `suspend.py`).
- **M6 sign-off:** *A complete exhibition product: pick teams, play, see the box score, play again.*

---

# PHASE 3: SEASONS AND FRANCHISE (milestones M7–M8)

Football already has league, season, week, playoffs, stats, and `franchise/` (core, contracts, development, draft, trades, teamops, league_stats). Copy those, then **generalize them to the hockey stat set** instead of rewriting.

## E15. League and schedule (M7)

- **F15.1 League structure.** Conferences and divisions, configurable team count.
- **F15.2 Schedule.** Configurable season length (e.g. 20/41/82 games), home/away balance, deterministic generation.

## E16. Season simulation (M7)

- **F16.1 Play or sim.** Play your game in the engine; sim others with a **fast quick-sim stat model**.
- **F16.2 Calibration.** Compare quick-sim against the full CPU-vs-CPU engine with a paired probe tool (baseball's `season_balance_probe.py` approach) on goals/game, shots/game, PP%, save %, and penalties/game. Baseball's quick-sim is separate from its play engine, so this check is required.

## E17. Standings, stats, awards (M7)

- **F17.1 Standings.** Points (W/L/OTL), tiebreakers, playoff line.
- **F17.2 Player stats.** G, A, PTS, +/-, PIM, SOG, S%, TOI, PPG/SHG, GWG; goalies W/L/OTL, GAA, SV%, SO.
- **F17.3 Leaders, player profiles, game logs, awards.** MVP, top goalie, top defenseman, top rookie, scoring title.
- **F17.4 Playoffs.** Configurable bracket, best-of-N series, higher-seed home ice, champion saved.
- **M7 sign-off:** *I can run a full season (played and simmed), follow standings and leaders, and win a championship.*

## E18. Franchise (M8)

- **F18.1 Multi-season save.** Compressed, versioned schema with migrations; season archive; league history.
- **F18.2 Roster management.** Lines and depth chart, minors/reserve, call-ups and send-downs, injuries and injured reserve, roster limits.
- **F18.3 Transactions.** Trades with CPU-valuation logic and rejection of lopsided deals, waivers, free agency (bidding and player preference).
- **F18.4 Contracts and cap.** Salaries, term, cap (an option), extensions, RFA/UFA.
- **F18.5 Draft.** Generated prospect classes, scouting fog, draft lottery (optional), CPU draft logic.
- **F18.6 Player lifecycle.** Development curves by age and potential, aging and decline, retirement, rookie eligibility.
- **F18.7 History and records.** Champions, award winners, single-season and career records, franchise pages.
- **M8 sign-off:** *I run a team for several seasons: draft, trade, sign, develop, and see league history accumulate.*

---

# PHASE 4: RELEASE (milestone M9)

## E19. 1.0

- **F19.1 Packaging.** Installer/launcher, icon, version file, release notes (football `install_prod.py`, baseball release process).
- **F19.2 Performance.** Startup time, memory, p99 frame time on target hardware.
- **F19.3 Accessibility.** Remappable controls, colorblind-safe team indicators, text scaling, assist options (auto-switch, aim assist).
- **F19.4 QA and balance.** Full regression suite, a balance sweep across difficulties, a 1,000-game headless soak, and an exploit probe (football `exploit_probe.py` approach, e.g. unstoppable shot spots).
- **F19.5 ROM independence.** Delete the ROM and all `GenesisAnalysis` output from a test machine; the game still installs and plays. **This is the definition of success.**

---

## Open decisions (make these early)

| ID | Decision | Needed by | Options |
|---|---|---|---|
| D1 | Rink orientation and camera | M1 | **DECIDED 2026-11-26: vertical** (scrolls up/down, like the classic) |
| D2 | Sprite pipeline | M5 | **DECIDED 2026-11-26: football kit for now** (`tools/bake_hockey_figures.py` bakes the football outfit at half size); a hockey outfit or the Blender bake can replace it later |
| D3 | League identity | M6 | **Original 8-team Front Page Hockey League** (generated by `game/tools/make_league.py`); can be swapped later |
| D4 | Control scheme | M1 | **DECIDED 2026-11-26: classic 3-button** (A burst / B pass / C shoot; on defense later B switch, C check) |
| D5 | Default period length and rules | M4 | e.g. 5 min periods, offsides on, icing off by default |
| D6 | Fighting | M4 | Off / optional minigame / never |
| D7 | Skater count options | M3 | 5-on-5 only vs also 3-on-3 arcade mode |

## Definition of done (any feature)

1. The sim code is pygame-free and deterministic, with unit tests for its rules.
2. Every tuning value has a "why" in `tuning.json` that cites a spec or research doc.
3. There is a `--shots` screenshot check for anything visual.
4. `pytest` is green and the headless sim soak shows no stuck states.
5. Docs are updated: research findings with confidence labels, spec changes, this plan's status line.
6. No ROM-derived code, graphics, or audio in `game/`.
7. The user signs off at each milestone.

## Parking lot (post-1.0 ideas)

Online/network play, all-star game, international tournament mode, broadcast commentary, a custom-league editor UI, an arcade mode with big hits and power-ups, and a mod/data folder for user leagues.
