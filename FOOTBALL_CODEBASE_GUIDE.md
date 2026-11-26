# FPS Football Pro 2K26: Codebase Guide (for a fresh Claude session)

This guide describes the football game so that you can reason about the code without the repo in front of you. Everything here comes from reading the files on 2026-11-26. When something is uncertain, the guide says so. Paths are relative to the repo root (`E:\FrontPageSportsFootballPro`).

**Source of truth, in this order:** the code → `game/data/tuning.json` → `TASKS.md` (the dated changelog of each RC) → `game/README.md` → `specs/*.md`. The specs and the early README sections are **stale in places** (see §9, Gotchas).

---

## 1. What this is

| Item | Value |
|---|---|
| Name / version | `FPS Football Pro 2K26`, **v2.10** (`game/src/version.py`: `NAME`, `VERSION = "2.10"`, `APP_ID`) |
| What | An original football game with its own code, art, sounds and data. Its gameplay was informed by reverse-engineering Tecmo Bowl (NES) and, later, by studying Madden NFL 95 (Genesis) and Front Page Sports Football Pro '95. It does **not** need any ROM to run. |
| Stack | Python 3.12, **pygame-ce 2.5.8** (SDL 2.32.10). pygame-ce is the only runtime dependency. GPU rendering uses pygame-ce's own `pygame._sdl2.video` Renderer, with no extra package. |
| Size (measured) | About **47k lines** of Python outside `.venv`/`backups`: `game/src` 27.7k, `game/tests` 12.3k, `tools` 5.2k, `baseball` 1.7k. Biggest files: `football/play.py` 3040, `main.py` 1694, `football/series.py` 1639, `render/figure3d.py` 1131. |
| Status | 11-on-11 full games with exhibitions, playoffs, a season (32 teams, 17 games, NFL-style playoffs) and a franchise (cap, drafts, development, trades, history). Fatigue/subs, weather, wind, kicking meters, broadcast HUD and GPU 16:9 rendering are all built. The last logged work is **v2.10** (2026-11-25, CPU defense exploit review and graded CPU mashing). |
| Release flow | Each RC (release candidate, numbered #1…#62) is logged in `TASKS.md`. "Installed" means `tools/install_prod.py` copied the game to `%LOCALAPPDATA%\Programs\FPS Football Pro 2K26` with its own Python and a desktop shortcut. Prod saves are never overwritten after the first install. |
| Open backlog | `TASKS.md` "Immediate Backlog": RT (right trigger) drive/sprint on both sides of the ball; the rest of RC #62 (hit-stop micro-freeze, teammate mob celebrations, Hot-Hand ring). Injuries are parked. |

### Run / test (Windows, from `game/`)
```
cd game
python -m venv .venv                                  # once
.venv\Scripts\python -m pip install pygame-ce         # once
.venv\Scripts\python src\main.py                      # play (GPU window by default)
.venv\Scripts\python src\main.py --headless 600 [--mode team|pass|run]    # scripted, prints outcomes
.venv\Scripts\python src\main.py --screenshot out.png --frames 120 [--mode ...]  # software render, SDL dummy driver
.venv\Scripts\python -m unittest discover -s tests    # 858 tests, ~36 s, all OK (verified 2026-11-26)
```
- The venv is at **`game/.venv`**. Tools are run from the repo root as `game\.venv\Scripts\python tools\<tool>.py`.
- `--mode` choices are `game` (default; also `tuning.drill.mode`), `team` (one `Play` with quick-pick), `pass` (`PassDrill`) and `run` (`Drill`).
- `main()` installs the local FPS '95 playbook (`football/local_playbook.install(PLAYBOOK)`) and the local stadium art (`render/stadium_art.install()`) when they exist. Uncaught exceptions are appended to `game/saves/crash.log`.

### Default controls (`engine/controls.py DEFAULTS`)
Actions: `up down left right a b x y l start menu`.
- Keyboard: arrows/WASD; **A** = Space/J, **B** = K, **X** = L, **Y** = I, **L** = U, menu = F2.
- Pad: SDL GameController names are positional (`a` is always the bottom face button), with raw `button<N>` fallbacks. L = left shoulder, Start = pause, Back = Controls screen.
- Labels give the live meanings: A "SNAP/MASH/WR2", B "SWITCH/WR1", X "JUMP/STIFF/WR3", Y "BOOST/WR4", L "THROW AWAY".
- Reserved dev keys that can't be rebound: Esc, Enter, F1 (HUD), M (mode), R (reset), Q, T, C, 1–4. F3 mutes. F11 or Alt+Enter toggles full screen on the GPU display.

---

## 2. Architecture overview

### Layers
```
game/src/
  main.py          app shell: arg parsing, window/GPU setup, app-state machine (menus), main loop, all drawing orchestration
  football/        SIMULATION + rules. Pure logic, no pygame imports. Deterministic per seed.
  football/franchise/  franchise-mode logic (contracts, draft, development, trades, league stats)
  ai/              per-player AI controllers (pure logic): pursuit, defender, coverage, blocking
  engine/          platform: input, controls, audio, display (software), gpu (SDL2 renderer), interp (fixed step)
  render/          everything visual and screen state objects (menus, HUD, figures, field, stadium, cut scenes)
```
- **The rule:** `football/` and `ai/` never import pygame and never read render state. Render modules read the sim and never change it. Pose pickers (`main.action_for`), the sound director, the broadcast package and fx are all "watch the sim, draw/play something" components.
- Randomness comes from a seeded `random.Random` (`Play.rng`, shared by `Series.rng`). Tests rely on the same seed plus the same inputs giving the same game.

### Simulation objects (what `sim` is in `main.py`)
| Class | File | Used for |
|---|---|---|
| `Series` | `football/series.py` | A whole game (the normal mode): team select → intro → coin toss → kicks → downs → quarters → final |
| `Play` | `football/play.py` | One scrimmage down or a kick return (11 v 11). Also used alone in `--mode team`. |
| `KickPlay` | `football/kick.py` | Kickoff/punt/FG/PAT set-up and flight. Phases `SET → FLIGHT → DONE`. Returns hand off to `Play.setup_return`. |
| `PassDrill` / `Drill` | `football/pass_drill.py`, `football/drill.py` | Early vertical-slice drills (QB+WR vs DB; carrier vs one defender) |

All of them expose `step(dpad, a, b[, x, y, l_pressed])`, `phase`, `frame` and actors.

### Game flow (Series phases: `SELECT, FIELD, KICK, BANNER, TEAM_SELECT, GAME_OVER, INTRO, COIN_TOSS`)
```
TEAM_SELECT (exhibition: your team, CPU team, weather auto/clear/rain/snow; difficulty)   [skipped for season/playoff games]
 -> INTRO (pregame pages / RC #28 pregame show; B skips)
 -> COIN_TOSS (football/coin_toss.CoinToss: visitors call; winner defers/receives)
 -> KICK (KickPlay kickoff) -> FIELD (Play.setup_return: live return)
 -> BANNER (result text; cut-scene panel for big plays) -> SELECT
 SELECT (two steps: step 1 = play TYPE (offense: RUN MIDDLE/LEFT/RIGHT, SHORT/MEDIUM/LONG PASS, SPECIAL TEAMS)
         or defensive front/type; step 2 = plays in it; Y asks the coach; B = kick/clock menu
         KICK_MENU ["PUNT","FIELD GOAL","TIMEOUT","SPIKE","KNEEL","CANCEL"], defense ["TIMEOUT","CANCEL"])
 -> FIELD: Play PRE_SNAP -> LIVE <-> STRUGGLE -> DEAD (whistle timer) -> Series._resolve()
     _resolve: spot ball, downs/chains, scoring, turnovers, stats, fatigue.after_play, clock runoff, cutscene -> BANNER
 -> ... end of quarter (_end_quarter): Q1/Q3 carry the drive; halftime -> second-half kickoff; Q4 -> GAME_OVER
    (overtime: playoffs sudden death; the regular season plays one OT period, then a tie stands)
```
- Within `Play`: `PRE_SNAP, LIVE, STRUGGLE, DEAD`. The QB sub-state `qb_state` is `DROPBACK → POCKET → WINDUP → THROWN` (or `None` once he scrambles or hands off).
- Ball state is not one enum. It is held in `Play.holder` (a Player or None), `Play.flight` (`BallFlight` while a pass, pitch or kick is in the air) and `Play.loose` (`LooseBall` after a fumble or block). DEAD plus `message` gives the result.
- Clock: it runs only in `LIVE`/`STRUGGLE` (`clock -= clock_rate / fps`, 2 game seconds per real second). Between plays the in-bounds runoff is "pending" (`runoff_pending`, `_ticked`) and is charged at the next snap, a timeout or the cap.

### App-level state machine (`main.run_window`, the `state` string)
`main_menu`, `game`, `season_setup`, `season_hub`, `fr_setup`, `fr_screen`, `playoff_pick`, `bracket`, `team_editor`, `roster_editor`, `audio_menu`. The Controls overlay (`menu.open`) and the pause menu (`pause.open`) sit on top of these.

Main menu items (`render/menus.MainMenu.items`): EXHIBITION GAME, CONTINUE/NEW SEASON, CONTINUE/NEW FRANCHISE, CONTINUE/NEW PLAYOFF RUN, EDIT TEAMS, EDIT ROSTERS, SOUND & MUSIC, DISPLAY, GRAPHICS (GPU only), CONTROLS, QUIT.

Each screen object has `handle(actions, key)`, which returns an event string such as `"exhibition"` or `"playoff_new"`, and `draw(screen, ui)`.

### Fixed timestep and interpolation (RC #48, `engine/interp.py`)
- `FrameClock`: a fixed **1/60 s** step on a real-time accumulator. Each displayed frame runs 0–3 steps (`sim.max_catch_up_steps = 3`); a longer hitch slows the play down instead of skipping. `alpha` is the fraction between steps.
- Button presses are latched and delivered once, on the first step of the frame.
- `Interpolator.capture(draw_scenes(sim))` runs before the last step. `apply`/`restore` draw players, ball and camera at `lerp(prev, cur, alpha)`. A move over `sim.interp_snap_px = 48` is a teleport and is drawn at once. It also adds the scene's `draw_offsets()` (the RC #51 tackle slides).
- Scripted runs (screenshot/headless/tests) step the sim directly with `scripted_inputs`.

### Rendering paths
| Path | When | Layout |
|---|---|---|
| **GPU** (`engine/gpu.GpuDisplay` + `Canvas`) | Default for a real window (`tuning.render.backend == "gpu"` and `gpu.available()`) | 16:9 logical **1920×1080**, letterboxed to any window. The world is drawn in **384×216 world units × `world_scale` 5**. |
| **Software** (`engine/display.Display`) | `--screenshot`, `--headless`, tests, tools, or `render.backend = "software"` | The legacy **256×224** canvas ×3 = 768×672, scaled by SDL |

- On the GPU, the world (sky, turf texture, field marks, stands, players, ball, weather, fx) draws straight to the `Canvas`.
- HUD: `render/hud.Hud` draws natively at 1920×1080 (`render.hud = "broadcast"`), or the legacy HUD draws on the 256×224 layer (`"legacy"`).
- Menus: `render/ui_kit.MenuCanvas` replays screens laid out in 256×224 units crisply at 1080p (`render.menus = "modern"`).
- `render/gfx.py` is a `pygame.draw` stand-in that serves both targets, so one drawing codebase covers both paths.
- **The camera is view-only.** The simulation always plays **east/west** (x along the field). `render/view.View` rotates the picture to north/south (`view.orientation = "ns"`, the default, with `tilt` on: a perspective behind the offense) and rotates the d-pad to match (`view.dpad_to_field`), so Up is always upfield.

---

## 3. Module reference (`game/src`)

### Top level
| File | Responsibility / key names |
|---|---|
| `main.py` | `main()` (argparse `--headless/--screenshot/--frames/--mode`), `run_window()` (everything interactive: display choice, banks, app states, loop, drawing), `run_headless`, `make_sim`, `load_tuning`, `scripted_inputs`/`scripted_series` (bots for scripted runs), `action_for(view, player)` (render-only pose picker returning `(action, face, t)`), `receiver_choices`, `music_for`, `game_uniforms`/`road_whites`/`_clash` (kit choice), `draw_scenes(sim)` (the scenes the Interpolator captures). Constants: `MODES`, `SCALE = 3`, drill `JERSEYS`. |
| `version.py` | `NAME`, `VERSION`, `APP_ID` |

### `football/` (simulation, no pygame)
| File | Responsibility / key names |
|---|---|
| `field.py` | `Field`: `ppy` (12), `goal_left`/`goal_right`, `top`/`bottom`, `mid`, `hash_y(y)` (spot between the hashes), `yard_line(x)`, `bounds` |
| `player.py` | Movement model. `Player` dataclass (x, y, heading 0–255, speed_class, vx/vy, pose, z, bonuses), `Ratings` (accel_interval, start_class, max_class, strength, attrs, pos), `Stick` (a d-pad tuple carrying the analog `vec`), `heading_vector`, `heading_toward`, `stick_heading`, `speed_for_class`, `momentum_cfg`. `Player.drive(heading, tuning, bounds)` is shared by humans and AI; `_drive_momentum` is the RC #49 model. |
| `play.py` | **The play engine** (`Play`), about 200 methods. Set-up: `setup_down`, `_make`, `_build`, `_setup_defense`, `setup_return`, `lineup` hook (fatigue). Pre-snap: `_line_calls`, `hot_route`, `audible_offense/defense`, `snap_countdown`, `_snap`, `_assign_blocks`. Live: `_live`, `_offense`, `_defense`, `_qb_pass`, `_launch`, `_flight_arrives`, `_handoff`/`_give`/`_footwork`, `_pa_fake`/`_pa_mesh` (play action), `_screen_release`, `_scramble`, `_cpu_carrier`/`_cpu_move`/`_find_space`/`_read_lane`, `_escorts`, moves (`_start_juke`, boost `_start_boost`, jump `_start_jump`/`_jump_swat_check`), contact (`_carrier_contact`, `_struggle`, `_tackle`, `_big_hit`, `_fall_forward`, `_grab_tackle`, `_hole_grab`), blocking (`_engage_blocks`, `_run_block_contact`, `_run_block_rep`, `_tick_locks`, `block_power`), defense reads (`_run_read`, `_gap_map`, `_contain_aim`, `_rush_lane`, `_fit_aim`, `_biting`), turnovers (`_fumble`, `_recover`, `_start_int_return`, `_int_touchback`), `_end`, `_update_camera`, `draw_offsets`/`_tackle_slide`. Constants: `PRE_SNAP/LIVE/STRUGGLE/DEAD`, `DROPBACK/POCKET/WINDUP/THROWN`, `TARGET_ORDER`, `BUTTON_ORDER = ("b","a","x","y")`, `MAN_FALLBACK`, `PLAYBOOK` (loaded `data/playbook.json`), `BOX = 40`, `spread(dy,k)`. |
| `series.py` | **The game** (`Series`): phases (see §2), `kickoff_game`, `new_drive`, chains (`_set_chains`, `to_go`, `goal_to_go`, `down_text`), clock (`_tick`, `_charge_runoff`, `_in_bounds_runoff`, `call_timeout`, `spike`, `kneel`, `cpu_clock_mode`, two-minute warning `_warn_quarters`), play calling (`select_groups`, `group_plays`, `call_play`, `cpu_pick_play`, `cpu_defense_call`, `cpu_fourth_down`, `_ask_coach`), kicks (`start_kick`, `_kick_step`, `cpu_kickoff_type`, fakes, blocks `_after_block`), tries (`_start_try`/`_resolve_try`, `cpu_goes_for_two`), `_resolve` (end of every down), `_end_quarter`, stats recording (`_record_down/_return/_kick`), big-play cut scenes (`_big_play`, `_panel`), `saved_state`. |
| `kick.py` | `KickPlay`: long snap, holder, approach, power/aim meter for a human kicker, CPU kicks, kickoff types `deep/squib/onside`, touchbacks, block attempts, misses `WIDE LEFT/WIDE RIGHT/SHORT`, `fg_chance` |
| `ball.py` | `BallFlight` (a straight line plus a visual arc `z`; `pos_at`, `u`, `done`; `z0`/`z1` release and target heights), `predict_linear`, `predict_intercept` (aims where the receiver will be), `LooseBall` (bounce and roll physics for fumbles) |
| `catch.py` | `resolve(...)`: decides a catch by position (breakup / INT / contested catch / clean catch) |
| `contact.py` | `in_box`, `resolve_contact(c_str, d_str, dead_band)` → `tackle`/`shed`/`struggle`, `struggle_score`, `cpu_presses` (graded CPU mashing, v2.10), `resolve_struggle` |
| `route.py` | `RouteRunner`: waypoint legs in yards; settles facing the QB at the end |
| `ratings.py` | 12 attributes (SPD ACC STR AGI HND THP THA BLK TKL COV KPW KAC), `POS_AVG`, `OVR_WEIGHTS`, `overall`, `delta`, `to_sim(pos, r, tuning)` (archetype + rating deltas → `Ratings`), `edge(player, attr, per_point)` (hook helper) |
| `teams.py` | `TEAMS` from `data/teams.json` with `saves/team_edits.json` applied; `team_ratings`, `jersey`, `uniform`, `team_bars`, `short_name`, `stadium_name`, `save_edit`/`reset_team` |
| `rosters.py` | Slot names and numbers from `data/rosters.json`: `player`, `last_name`, `short_name`, `full_label` |
| `league.py` | 32 rosters with ratings and depth charts: `load`, `team`, `by_id`, `starter`, `depth`, `move_depth`, `ovr`, `team_ovr`, `validate`, `export_csv`/`import_csv`, `use`/`release` (a franchise's league takes over), `SLOT_DEPTH` (field slot → depth position/index), `NEEDED` |
| `difficulty.py` | `overrides(tuning, level, side)`, `apply`: dotted-path overrides from `tuning.difficulty.levels[level].vs_human_offense / vs_human_defense`, applied only to the CPU side |
| `fatigue.py` | `Fatigue` (on `Series.fatigue`): energy per player, `entry(team, slot)` (who lines up), `after_play`, `rest`, `resting_starters`, `state`/`load` |
| `weather.py` | `climate`, `pick` (clear/rain/snow by city climate and week; domes are clear), `apply` (multiplies tuning paths), `pick_wind`, `wind_label`, `label` |
| `coach.py` | Coach suggestions plus the CPU's situational mix: `situation`, `offense_mix`, `defense_mix`, `ranked`, `suggest`, `pick`, `offense_category`/`defense_category` |
| `play_calls.py` | RC #38 play categories: `category(play)`, `side_word`, `def_category`, `covered` |
| `coin_toss.py` | `CoinToss` (call, flip, choice; overtime toss) |
| `stats.py` | `GameStats`: team and player lines, score by quarter, time of possession, 3rd/4th-down tries, red zone, returns, FG/XP/punts; `LONG_KEYS` |
| `suspend.py` | Saving a game in progress between downs: `snapshot`, `valid`, `restore`, `summary`; `FIELDS`; stored as `game["suspended"]` in the season/franchise/playoff save |
| `season.py` | `Season`: 2 conferences × 4 divisions, `make_schedule` (NFL formula, 17 games / 18 weeks) or `real_schedule` (`data/schedule_2026.json`, the franchise's first season), standings and tiebreakers, 7-team playoffs, `sim_user_game`, `_sim` (seeded per game), `game_tuning` (minutes per quarter 1–15) |
| `arc.py` | Season arc: `clinch`, `marker` (x/y/z/e), `announce`, `recap` |
| `week.py` | TV windows (`slots`, `slot_of`: THURSDAY NIGHT, SUNDAY 1:00, SUNDAY 4:25, SUNDAY NIGHT, MONDAY NIGHT), `game_stage`, `is_championship`, `streak_text`, `forecast`, `headlines` |
| `ticker.py` | `Ticker`: other games' scores revealed in step with your game's progress |
| `playoffs.py` | 8-team playoff run (`Playoff`): seeding by `strength`, `sim_score`, `record_user_game`, save/load |
| `local_playbook.py` | Loads `saves/local_playbook/fps95.json` (the converted FPS '95 stock plays, local-only) into `PLAYBOOK`; `install` |
| `drill.py`, `pass_drill.py` | Slice 1–4 drills (`Drill`, `PassDrill`, `scripted_dpad`, `scripted_pass`; `ROUTES` from `data/routes.json`) |

### `football/franchise/`
| File | Responsibility |
|---|---|
| `core.py` | `Franchise` = a `Season` plus its own league copy, picks, FA pool, history and records → `saves/franchise.json`. `STAGES = ["report","draft","fa_draft","cutdown"]`, `begin_offseason`, `next_stage`, `start_next_season`, `auto_offseason`, `sim_to_next_season`, `on_game` (stats folding, weekly bests, CPU trades), `attach`/`attach_league` |
| `contracts.py` | Money in $K: `CAP = 200_000`, `MIN_SALARY 750`, `ROSTER_MAX 53`, `OFFSEASON_MAX 64`, `ROSTER_MIN 45`, `POS_PRICE`; `salary`, `market`, `payroll`, `space`, `fits`, `rookie_contract`, `fa_contract`, `seed_contracts`, `free_number`. There are no negotiations; salaries come from slots. |
| `draft.py` | `Draft` (7 rounds × 32; the order is the reverse of the standings; the FA draft too), `make_class` (original names from `data/names.json`; 15% more prospects than picks), `cpu_choice`, `auto_choice` |
| `development.py` | Hidden potential `pot`, aging and growth toward the prime (`PRIME_END` by position), decline, `retires` |
| `teamops.py` | `add_player`, `remove_player`, `auto_depth`, `needs`, `auto_cut`, `make_room`, `STARTERS` |
| `trades.py` | `player_value`, `pick_value`, `evaluate`, `check`, `execute`, `cpu_trade` (CPU↔CPU); `DEADLINE_WEEK = 10`, `MARGIN = 1.10` |
| `league_stats.py` | `sim_box` (invents a plausible box score for simmed games), `fold`, `leaders`, `awards`, `update_records` |

### `ai/` (pure logic)
| File | Responsibility |
|---|---|
| `pursuit.py` | `Pursuer`: full 256-step aim at the carrier, re-aimed every `reaim_frames` (6). Optional lead (`pursuit_lead`) and leverage. Chaser rule: after the LOS, +1 max class every interval up to a cap. |
| `defender.py` | `DefenderAI` states `PURSUE, DIVE, GROUND, TUMBLE, LOCKED`; emits `"contact"` and `"dive_tackle"` events for `Play` |
| `coverage.py` | `ManCoverage` (trail on the inside shoulder, lead the receiver, cut steps, recover speed bonus, jam, break on the throw, `release`) and `ZoneCoverage` (spot/hook, zone match/carry, react to throws in range, close short of the catch) |
| `blocking.py` | `Blocker` styles `drive`, `pass_pro`, `draw`, `pull` (to a hole, then lead), `escort` (after the catch, block the biggest threat). It steers only; `Play` resolves the engagement. |

### `engine/`
| File | Responsibility |
|---|---|
| `input.py` | `Input`: keyboard and pads → 8-way `dpad()`, analog `stick()`, `held_buttons()`, hot-plug `rescan`, `capture` (for rebinding) |
| `controls.py` | `Bindings` (`ACTIONS`, `DEFAULTS`, `RESERVED_KEYS`, atomic save to `saves/controls.json`) |
| `interp.py` | `FrameClock`, `Interpolator` (see §2) |
| `camera.py` | `Camera`: horizontal directional dead zone (`zone_right [24,144]`, `zone_left [112,232]`), clamp, optional `ease` |
| `gpu.py` | `available()`, `GpuDisplay` (16:9 window, presets 720p–1440p, full screen, `begin`/`present`/`flush_legacy`/`legacy_rect`), `Canvas` (a Surface-like GPU target: `blit`, `blit_scaled`, `fill`, shapes, textures cached for `gfx.static` surfaces), helpers `round_rect`, `disc`, `ring`, `triangle` |
| `display.py` | Software `Display` (preset window sizes, full screen, `saves/display.json`) |
| `audio.py` | `Audio`: SFX from `assets/sounds`, a crowd loop with swell, music by screen, `sting`, custom calls, the FPS '95 pack (`load_pack`), volumes from `saves/audio.json`. Silent no-op without a device. |
| `recorder.py` | Mic capture for your own FIRST DOWN / TOUCHDOWN calls → `saves/sounds/*.wav` |
| `soundpack.py` | The local FPS '95 sample pack in `saves/local_audio/fps95/` (`index.json`, `map.json`) |

### `render/` (pygame; reads the sim)
| File | Responsibility |
|---|---|
| `view.py` | `View`: ew/ns orientation, tilt perspective, zoom (pre-snap/run/red zone), pan, `to_screen`, `field_xy`, `scale_at`, `dpad_to_field`, `present_gpu`/`present_turf` |
| `turf.py` | Full-resolution field texture per matchup (`build_ns`, `build_ew`): mow stripes, grain, wear, end zones, chalk, numbers, hashes |
| `fieldmarks.py` | `FieldMarks`: per-frame perspective marks: LOS/line to gain, dotted route preview, painted down and distance, FG-range line, logos, end-zone names, goal posts |
| `draw.py` | Software field (`build_field_surface`), ball, markers, rings, meters, `pixel_font`, `league_logo`, `goal_post_ns` |
| `stadium.py` | `Stadium` (3D stands as crowd-texture quads), `Backdrop` (sky, skyline, light towers, jumbotron), `crowd_texture` |
| `lighting.py` | `light_for` (day/dusk/night from the TV slot), `tint`, `lamps` |
| `weather.py` | `WeatherFX`: rain and snow particles, wet/snow ground cover |
| `fx.py` | `Fx`: hit shake (`viewport_offset` is never negative: the v2.5.1 fix), turf spray, breath, crowd flashbulbs, TD fireworks |
| `quality.py` | GRAPHICS HIGH/MEDIUM/LOW → `saves/graphics.json` |
| `figure3d.py` | **Our own 3D player model**: sphere-chain bodies on a skeleton (`body`, `boxy_body`, `snes_body`, `hybrid_body`, `dressed_body`), poses (`pose`, `_run`, `twist_upper`, `_juke`, `_backpedal`, `_stiff_arm`, `library`, `extra_library`), an orthographic rasterizer (`render_layers`, `render_raw`) used by the bake tools |
| `figpack.py` | Packed bake format 2: per-pose strips with five 8-bit planes (material id, shade, spec, decal u/kind, decal v); `pack_pose`, `write`, `Pose`, `load_image` |
| `figures.py` | `FigureBank` (loads `assets/figures/poses/*.png` in a background thread; parts at 1/2, 3/4 or full size; GPU colour-mod tint per material; `at_scale`, `warm`), `FigureState`, `figure_pose`, `plant_side`, `gear_for` (visor, gloves), `draw_figure`, shadows, numbers and names on backs |
| `sprites.py` | The older v8 2D vector sprites (`SpriteBank`, `AnimTracker`, `draw_player`, `helmet`), still used by the ew view and as a fallback |
| `animation.py`, `body_styles.py` | Keyframe skeleton for the v8 sprites (`run_pose`, `pose_for`, `blend`) and their refined limb shapes |
| `helmet.py` | Team-select / big helmets (`big_helmet`, `helmet`), template tinting from `assets/helmet/`, logo decals `logo_path` |
| `logos.py` | `team_icon`, `draw_icon` (`assets/logos/<ABBR>.png`) |
| `hud.py` | `Hud` (RC #56 broadcast HUD at 1080p): `score_bug`, `hints`/`parse_hints`/`corners`, `result_card`, `prompt`, `meter`, glyphs, `is_clutch_time`. Barlow Condensed font. |
| `package.py` | `Package` (RC #29/#61 broadcast package: situational lower thirds, stat cards, quarter cards), `draw_score_bug` (legacy) |
| `broadcast.py` | `paint_down_marker`, `draw_drive_summary`, `TickerStrip`, `draw_scoreboard_shot` |
| `receiver_box.py` | `openness_label`, `draw_head_buttons` (throw-button badges over receivers), `draw_receiver_boxes` (legacy insets) |
| `kick_hud.py` | `draw_kick_hud` (power column, aim arc, FG POWER/AIM panel, wind) |
| `play_call.py` | RC #57 16:9 play-call screen: `draw_play_call` (situation strip, 4×2 cards, diagrams, detail panel, coach tag, kick menu modal) |
| `select_screen.py` | Legacy 256×224 play select, team select, scoreboard, first-down line (`draw_play_select`, `draw_team_select`, `draw_scoreboard`, `draw_first_down_line`) |
| `ui.py` | `UI`: crisp text layer recorded in 256×224 units and replayed at window resolution |
| `ui_kit.py` | RC #58 `MenuCanvas` plus kit pieces (`backdrop`, `header`, `hint_bar`, `card`, `cursor`, `flush_ui`) |
| `theme.py` | Shared menu look (`backdrop`, `header`, `hint_bar`, `panel`, `cursor`), delegating to the kit |
| `transition.py` | `Transition`: slide-and-fade between menu screens (no wipes) |
| `menus.py` | `MainMenu` (modern title with a hero figure), `PlayoffPick`, `BracketScreen`, `AudioMenu` |
| `season_screens.py` | `SeasonSetup`, `SeasonHub` (standings, schedule, scores, playoffs, stats, settings pages) |
| `franchise_screens.py` | `RosterScreen`, `DraftScreen`, `ReportScreen`, `LeagueBook`, `TradeScreen`, `stage_screen` |
| `roster_editor.py` | `RosterEditor` (ratings, depth chart, CSV import/export) |
| `team_editor.py` | `TeamEditor` (city, nickname, abbreviation, helmet letters; on-screen keyboard) |
| `controls_screen.py` | `ControlsMenu` (rebinding; arrows/Enter/Esc always work) |
| `pause.py` | `PauseMenu` (RESUME, CONTROLS, SOUND & MUSIC, QUIT, and in season/playoff games SAVE GAME / SAVE & QUIT), `draw_pause_modern`, `draw_loading` |
| `stats_screen.py` | Halftime/final stats pages (team, `situation_rows`, players) |
| `cutscene.py` | Tecmo-style big-play panels and intro pages (`draw_panel`, `draw_intro`, `draw_intro_page`, `helmet_logo`) |
| `coin_toss.py` | The coin toss screen |
| `pregame.py`, `postgame.py` | RC #28 pregame show and RC #30 postgame show (`build` data plus `draw`/`draw_page`) |
| `sound_director.py` | `SoundDirector`: diffs the sim each frame → `audio.play` (snap, throw, catch, hit, whistle, kicks, moves, banners, crowd level) |
| `stings.py` | `Stings`: music stings for menu arrival, kickoff and so on |
| `stadium_art.py` | Local-only stadium pixel art from `saves/local_art/stadiums/` (`install`, `image`, `backdrop`) |
| `poses_baseball.py` | Baseball poses and props for the sprite kit (`baseball_library`); not used by the football game |

---

## 4. Core mechanics as implemented

All tunables live in `game/data/tuning.json` (976 lines, about 40 sections). Units are **px (12 px = 1 yd)** and **frames (60/s)**.

### Coordinates and field (`tuning.field`, `football/field.py`)
- The simulation is always east/west. **x** runs along the field: 0 is the back of the left end zone, the goal lines are at **120 and 1320**, and the length is 1440 (`end_zone_yards 10`, `field_yards 100`). **y** runs across it: in bounds from `inbounds_top 20` to `inbounds_bottom 500` (**40 yd wide**, per the RC #12 comment).
- Hashes are `hash_yards 3.0` either side of `mid`. Formations are spread by `wide_spread 3.25` beyond `BOX = 40` px of the ball (`play.spread`). Zone spots scale by width ÷ `design_width_px 179`.
- Team 0 (you) attacks right (+1) and team 1 attacks left. `Play.direction` mirrors everything. `Series.dir_of(team)`.
- Heading: an 8-bit angle with **0 = left, 64 = up, 128 = right, 192 = down** (`DPAD_HEADINGS`). `heading_vector` returns screen-space (+y down).

### Players and movement (`football/player.py`, tuning `speed`, `archetypes`, `movement`, `sim`)
- Speed at class *c* = `(base_numerator 8 + c) / denominator 16` px/frame. The league cap is `speed.max_class 27`.
- The class ramps +1 every `accel_interval` frames from `start_class` to `max_class` (plus any bonuses: chaser, boost `boost_extra`, punt-coverage `start_bonus`/`accel_bonus`).
- Archetypes (`accel_interval / start / max / strength`): QB 3/0/5/48, RB 3/4/10/48, WR 3/2/8/32, DB 9/0/12/48, LB 8/0/11/80, TE 5/1/8/64, OL 6/0/6/64, DL 7/0/8/64.
- Rostered players apply ratings on top (`ratings.to_sim`):
  - SPD delta / `spd_per_class` → max_class
  - ACC → start_class and accel_interval
  - STR × `str_per_point` → strength
  - Other attributes act through `edge()` hooks: AGI on moves, HND on drops, THP on pass speed, and so on.
- **Two movement models**, selected by `movement.model`:
  - `"classes"` (the Tecmo reference): velocity snaps to heading × speed, the heading applies after `velocity_lag_frames 1`, and he stops dead (class reset).
  - **`"momentum"` (the default, RC #49):**
    - the velocity steers toward heading × speed by at most `accel_share 0.1` (human) / `ai_accel_share 0.2` / `route_accel_share 0.28` of top speed per frame (min `accel_min 0.05`), scaled by AGI (`agility_per_point 0.01`)
    - a human-steered run **glides** on release (×`glide 0.88` per frame until under `glide_stop 0.08`); CPU and scripted movers stop dead
    - an analog stick gives a true angle through `Stick.vec`
- `tests/test_movement.py` pins `"classes"` (the reference spec).
- Boundaries: `_clamp(bounds)`. Out of bounds for the carrier is decided in `Play` (`carrier_bounds`, `oob_margin`).

### Ball (`football/ball.py`, `Play`)
- `holder` / `flight` / `loose`, as above.
- Passes are aimed by `predict_intercept`: the receiver's route is simulated forward so the ball arrives where he will be.
  - `passing.ball_speed 3.85` px/f (was 2.75, the Tecmo value)
  - tap = lob (`lob_speed_mult 0.78`, higher arc), hold = bullet (`bullet_speed_mult 1.2`), read from `buttons_held`
  - windup `windup_frames 10`
  - the arc `z` is visual only, apart from the jump/swat checks that use `z`
- Fumbles: `LooseBall` bounces and rolls (`tuning.fumbles`); a grab chance comes from HND/AGI.

### Passing and catching
- **Throw buttons:** the first route runners in `TARGET_ORDER (WR1, WR2, WR3, TE, RB, FB, TE2)` get `BUTTON_ORDER b, a, x, y`. L = throw away.
- **CPU QB:** `_cpu_wants_throw` / `open_score`; it holds longer for deep routes, throws early under pressure, and leads with lobs and bullets per `passing.cpu_*`.
- **Play action:** `_pa_fake`/`_pa_mesh`. The v2.10 fix: hook LBs bite during the fake mesh, then still drop.
- **Screens:** `_screen_release`.
- **Catch resolution** (`catch.resolve`): a defender within `contest_box` who is as close as the receiver breaks it up or intercepts (`int_from_position`). Otherwise a contested catch, `contested_catch_min` → `max` by how far the defender trails. Then chaos rolls apply: drops (`chaos.drop_chance`, more when contested) and tips (`tip_chance`, `tip_int`, `tip_catch`).
- **Coverage:** `ManCoverage` (trail, `lead_frames`, `cut_steps`, `break_frames` by COV, `jam_*`) and `ZoneCoverage` (`zone_match_px`, `zone_carry_px`, `zone_under_cushion_yards`), tuned under `tuning.coverage`.
- **Receiver openness:** `receiver_box.open_yards` / `tight_yards` thresholds → OPEN / TIGHT / COVERED badges.

### Contact and tackling (`football/contact.py`, `Play._carrier_contact/_struggle/_tackle`)
- Boxes (half extents, px): contact `box [16, 9]`, body `[6, 4]` (keeps bodies apart), traffic `[11, 8]` (slows a runner in traffic ×0.95, min 0.82), near box `[32, 32]` (dive decision).
- `diff = carrier_str − tackler_str` (with TKL, momentum and the from-behind penalty):
  - ≤ −`dead_band 32` → tackle
  - ≥ +32 → shed (the tackler tumbles)
  - otherwise a **STRUGGLE** of `struggle_frames 60`, scored as strength + `mash_bonus 32` × min(1, presses / `mash_presses 6`); a tie is an RNG roll
- CPU mashing (`cpu_presses`):
  - the full bonus with `cpu_mash_chance 0.5`
  - otherwise a CPU **tackler** earns a random share ≥ `cpu_tackler_mash_floor 0.6` (per difficulty: Easy 0.3, Normal 0.6, Hard 0.8)
  - a CPU **carrier** earns all or nothing
- Dives: `dive_chance 0.45` per entry into the near box and `dive_frames 12`, resolved when the dive ends.
- Other contact rules:
  - gang tackles
  - big hits (`tackle.big_hit_*`, more fumbles)
  - wrap-ups
  - fall-forward yards (`fall_forward_yards`, by strength)
  - sacks in the pocket
  - RC #51 tackle slides are **drawn only** (`draw_offsets`); the sim spot is unchanged
- Carrier moves (`tuning.moves`): **spin**, **juke**, **stiff arm** (X), **boost** (Y; `boost_frames/classes/cooldown`), with cooldowns. The CPU uses them too. Defense: `jump` (X; swat or INT in the air) and boost (Y). Shedding a block = mash A (`defense_controls.shed_*`).
- Fumble odds (`tuning.chaos`): `fumble_base`, plus per tackler strength, plus dive, strip-sack and gang bonuses, minus by HND; `fumble_lost`.

### Blocking and line play (`ai/blocking.py`, `Play._engage_blocks/_run_block_*`, tuning `blocking`, `fits`)
- Plays name explicit block targets (`"target": "MLB"`); unnamed ones get greedy nearest-pair matching, and extras double-team.
- Pass pro: `pass_rep_frames` reps, with a rusher win chance from the strength gap.
- Run blocks: rating-driven reps (`run_rep_frames`, `run_tech_weight`, role bonuses), seals aimed at the play-side shoulder, pulls (`pull_depth_yards`), second-level climbs, escorts after the catch.
- Defensive gap fits (`playbook.fits`, e.g. `"MLB": "A+"`, plus `tuning.fits`): DL/LB fit aims, contain slots and rush lanes (`defense_reads`), `_run_read` (run key frames), `_biting` (play action).

### AI summary
| Who | Behaviour |
|---|---|
| Pursuers | `Pursuer` re-aims every 6 frames with lead (`defense.pursuit_lead`) and leverage. One designated **chaser** gains speed after the LOS (`defense.chaser`; turnovers: `all_chasers`). |
| Defenders | `DefenderAI` PURSUE → DIVE → GROUND/TUMBLE/LOCKED |
| Coverage | man/zone, as above. When the QB crosses the LOS or the ball is caught, `_release_coverage` and `_attack_carrier` send everyone after the ball. |
| CPU offense | `Series.cpu_pick_play` from the coach mixes (down/distance/field/score/clock), `cpu_fourth_down`, clock modes (hurry/milk, timeouts, spikes, kneels: `series.cpu_*`) |
| CPU defense | `cpu_defense_call` picks from weighted calls (`tuning.cpu_defense.calls`: normal/short/long/very_long/personnel). The CPU can also "read" your play (`cpu_defense.guess`/`read_rate`), which buffs its rush/coverage. |
| CPU carrier | `_cpu_carrier`: follows the path, then `_find_space`/`_read_lane`, avoiding defenders and the sideline |
| Human on defense | You pick your man before the snap (D-pad = nearest in that direction; pre-snap movement clamped onside, v2.9). B switches to the defender nearest the ball. A dives or mashes, X jumps, Y boosts. The CPU snaps after a countdown (`defense_controls.snap_frames`); X = "set", and they snap soon after. |

### Kicking (`football/kick.py`, `tuning.kick` (91 keys), `kick.meter`)
- Kickoffs from `kickoff_spot_yard`: `kickoff_yards [50, 66]`, `kickoff_hang [150, 190]` frames, deep/squib/onside (B cycles). Touchback to `touchback_yard 20`. A safety free kick goes from the 20.
- Punts: `punt_yards [35, 48]`, with a long snap to the punter `punter_depth_yards` back.
- Human kicker:
  - kickoff/punt: A starts the power meter, A again kicks; Up/Down aims (`aim_steps`); red = overswing
  - FG/PAT: POWER then AIM. The aim window shrinks with distance (`aim_spread`), crosswind shifts it, and `post_px_per_yard 12.0`.
- CPU FG chance = `clamp(fg_base 0.99 − (dist − fg_free_yards 25) × fg_per_yard 0.0095, fg_min 0.05, fg_max 0.97)`; PAT `pat_chance 0.95`. Two-point tries exist (`_start_try`, `cpu_goes_for_two`).
- Blocks: on CPU kicks you control the edge rusher (A leaps).
- Fakes: `cpu_fakes`, `_user_fake`.
- Wind: `weather.pick_wind` (mph by climate) affects kicks and draws the FG RANGE line (`FieldMarks.fg_range_line`).

### Clock, downs and rules (`Series`, `tuning.series` (48 keys))
- Quarters: `quarters 4` × `quarter_seconds 300`. A season picks 1–15 minutes per quarter (`season.MINUTES`, scaled by `game_tuning`).
- `clock_rate 2.0` game seconds per real second while live, plus a `runoff_seconds 10` charge after in-bounds downs (pending until the next snap).
- `timeouts_per_half 3`, `two_minute_seconds 120` (the warning), spike and kneel seconds, `first_down_yards 10`, `drive_start_yard 20`.
- Scoring: TD 6, then a PAT kick or a 2-point try; FG 3; safety 2.
- Turnovers on downs, INTs and fumbles change possession at the spot, with INT and fumble returns (`_start_int_return`).
- OT: playoffs are sudden death with a coin toss; a season game has one period and then a tie can stand.

### Difficulty (`football/difficulty.py`, `tuning.difficulty`)
- `default: "normal"`, levels `easy/normal/hard`. Each level has `vs_human_offense` (the CPU defense) and `vs_human_defense` (the CPU offense) dotted-path overrides; **normal's are empty** (normal = base tuning).
- `Series._use_difficulty(human_side)` gives each down a tuning copy.

### Fatigue (`football/fatigue.py DEFAULTS`, overridable by `tuning["fatigue"]`, which is currently absent)
- Snap drain by position: RB 7, DL 5.5, WR 5, TE 4.5, LB 4, CB 3.6, S 3.2, OL 1.6, QB 1, K/P 0; the carrier pays +4.
- Recovery: 7 per play on the sideline, 3 per kick, 10 at a quarter break, 35 at halftime.
- A player subs out under 64 and back in at 85. QB, K and P never sub.
- −0.18 rating points of SPD/ACC/STR/AGI/BLK/TKL/COV/HND per point of energy under 100.

### Weather (`football/weather.py`, `tuning.weather`)
- Climates `cold/wet/mild/warm`: rain odds, plus `snow_late` odds later in the season. Domes are always clear. `force` exists for testing.
- Effects are multipliers on tuning paths:
  - rain: `chaos.fumble_base ×1.6`, `drop_chance ×1.8`, `passing.acc_base ×1.6`, `kick.muff_base ×2.0`, `fumbles.grab_base ×0.8`
  - snow: similar but milder, plus kicks/punts ×0.92 and FG max ×0.9
- Wind mph by climate, plus `storm_mph` in rain or snow.
- Under `RETRO_FOOTBALL_DEFAULTS`, tests get deterministic clear weather and no wind (`series.py` lines ~130–136).

---

## 5. Data files (`game/data`) and saves (`game/saves`)

### `game/data/*.json` (the shipped defaults; generated by tools where noted)
| File | Schema |
|---|---|
| `tuning.json` | Every tunable, in sections: `art, view, audio, ratings, handoff, defense_reads, defense_controls, moves, sim, render, movement, field, camera, speed, animation, archetypes, default_archetype, defense, contact, tackle, drill, passing, coverage, fits, fumbles, anim, turnovers, blocking, play, cpu_defense, series, kick, receiver_box, difficulty, variety, chaos, weather`. Keys starting `_comment` are documentation. Code reads it via `main.load_tuning()` and passes the dict down. |
| `playbook.json` | `formations: {name: {slot: [dx_yards, dy_px]}}`. 15 formations (offense `pro_set, i_form, shotgun, twins, slot`; defense `base_4, base_9, stack_9, deep_9, base_11, stack_11, deep_11, front_34, nickel_11, dime_11`). dx is in yards from the LOS (negative = the offense's side); dy is px from the ball line. Other keys: `roles: {slot: archetype}`, `plays: {id: {name, formation, kind: run/pass, cat, assignments: {slot: {...}}}}` (32 plays), offensive assignment `type`s `block{style: drive/pass_pro/draw/pull, target}`, `route{legs:[[dx,dy]...]}`, `pass`, `carry{path}`, `handoff{to}`, `pitch`, `fake`. `defenses: {id: {name, formation, cat, assignments}}` (20 calls) with types `rush`, `man{target}`, `zone{spot}`, `lb{read_frames, hook}`, `read`. Also `defense` (the base Cover 1), `defense_light`, `select` (the old 4-play d-pad map), `formation_names`, `default_formations`, `defense_fronts: [{id, name, calls}]` (4-3, 3-4, Nickel, Dime, Goal Line), `fits: {front: {slot: gap}}`. Built and extended by `tools/make_playbooks.py` and `tools/make_defenses.py`. |
| `routes.json` | Drill routes `{go, slant, out, curl, post}` as `[[dx_yd, dy_yd], ...]` legs |
| `teams.json` | `teams: [32 × {abbr, name, city, nickname, colors:[jersey, trim], alt_colors, uniform:{helmet, stripe, pants, number, mask}, away:{jersey, pants, number}, style_id, style, mods:{role:{rating:+n}}, kick, emblem, logo (helmet letters), formations:[...]}]`. City names are real; nicknames are fictional. Ids are not NFL abbreviations everywhere (e.g. `GBL`, `KCS`, `NYN`, `NYE`, `LAS`, `LAQ`, `NEN`, `NOK`, `SFF`). The `abbr` id never changes. |
| `rosters.json` | `rosters: {ABBR: {slot: {name, number}}}`: 20 legacy slots (QB, RB, WR1, WR2, 5 OL, DE1/DT/DE2, LB1/MLB/LB2, CB1/CB2, S, K, P). Made by `tools/make_rosters.py`. |
| `league.json` | `teams: {ABBR: {players: [{id, name, number, pos, age, ratings:{12 attrs}}], depth: {QB, RB, WR, TE, OL, DL, LB, CB, S, K, P: [ids]}}}`, about 49 players per team. Made by `tools/make_league.py`. Franchise players also carry `contract` and `pot`. |
| `names.json` | `{first: [...], last: [...]}` pools for generated players |
| `schedule_2026.json` | `{year, weeks: [18 × [16 × [away, home]]]}`: the real 2026 schedule mapped to our ids (a franchise's first season) |

### `game/saves/` (per machine; tests must never touch it)
| File | What |
|---|---|
| `controls.json` | Key/pad bindings (`keyboard`, `pad`) |
| `audio.json` | `sfx_volume`, `crowd_volume`, `music_volume`, `mic` |
| `display.json` | `window_size` (software) / `gpu_window_size` (GPU) |
| `graphics.json` | Quality preset (written by `render/quality.py`; not present in this checkout) |
| `team_edits.json` | `{ABBR: {city, nickname, ...}}` team editor overrides |
| `league.json` | The whole edited league; it wins over `data/league.json`. RESET ALL deletes it. |
| `rosters.csv` | The roster editor's CSV export/import file (`Archive/` holds an older copy) |
| `season.json` | `Season`: user, difficulty, minutes, year, weeks (game dicts; may hold `"suspended"`), week, playoffs, status, season_stats, seed, flags |
| `franchise.json` | `Franchise`: user, league, season, stage, draft, picks, pool, history, records, stats, report, log, seed, transactions, trade_week, week_best |
| `playoffs.json` | 8-team run: user, difficulty, seeds, rounds, status |
| `crash.log` | Tracebacks appended by `main()` |
| `sounds/` | Your recorded first-down/touchdown calls (or your own .wav/.ogg/.mp3) |
| `local_audio/fps95/` | **Local-only** samples from your own FPS '95 install (`tools/extract_fps95_audio.py`), plus `index.json` and `map.json` |
| `local_playbook/fps95.json` | **Local-only** converted FPS '95 stock plans (`tools/fps95_playbook.py`). When present, the plays replace our book in real games (about 339 plays per `TASKS.md`). |
| `local_art/stadiums/` | **Local-only** stadium pixel art (`tools/import_stadium_art.py`) |

Writes are atomic (`.tmp` then rename) in `controls`, `league` and `team_edits`. A game in progress is saved **between downs only** (`suspend.snapshot` into the schedule game dict).

### `game/assets/`
`figures/` (`figures.json` + `poses/*.png`, the RC #55 packed bake), `figures_hero/` (title-screen hero bake), `fonts/` (Press Start 2P, Graduate, Barlow Condensed; all SIL OFL with license txts), `helmet/` (template `shell.png`, `mask.png`, `fixed.png`, `meta.json`), `icon/`, `logos/<ABBR>.png`, `music/`, `sounds/` (synthesized by tools).

---

## 6. Season and franchise

| Mode | Flow |
|---|---|
| **Exhibition** | `Series(team_select=True, intro=True)`. Team select covers you, the CPU, difficulty and weather. |
| **Playoff run** | `Playoff.new`: you plus 7 random teams, seeded by `strength`, QF 1v8, 4v5, 3v6, 2v7 → SF → final. CPU games use `sim_score`. Games are `Series(overtime=True)`. Auto-saves after each game. |
| **Season** | `SeasonSetup` (team, difficulty, minutes) → `SeasonHub` (next game, standings, schedule, scores, playoffs, stats, settings). Each week you play your game (`Series` with week/slot, weather from the city and week; pregame show `render/pregame.build`; `Ticker`) or sim it (`sim_user_game`). Other games come from `Season._sim`. The season arc (`arc.clinch/marker`) leads to 14-team playoffs (7 per conference, the 1 seed gets a bye; WILD CARD → DIVISIONAL → CONFERENCE → CHAMPIONSHIP), then the postgame show (`render/postgame.build`). Saved to `saves/season.json`. |
| **Franchise** | `Franchise.new(user, difficulty, minutes)`: its own league copy (`league.use`) with seeded contracts and potential. In season: `on_game` folds stats and CPU-CPU trades happen (`trades.cpu_trade`, deadline week 10). Offseason stages: **report** (awards, records, history, aging/development, retirements, expiring contracts → FA pool, rookie class) → **draft** (7 rounds) → **fa_draft** (cap-checked) → **cutdown** (to 53 and the position minimums) → `start_next_season` (auto depth, new schedule, new picks). AUTO buttons and `sim_to_next_season`. Hard cap $200M (`CAP = 200_000` $K). Screens are in `render/franchise_screens.py`. |

---

## 7. Rendering and presentation

### Players (the hero asset)
- **Model:** `render/figure3d.py`, our own sphere-chain bodies on a skeleton, rendered orthographically like 90s pre-rendered sprites. Linemen use a bigger build. Materials include jersey, pants, helmet, stripe, skin, visor, gloves, sleeve stripes and a belt.
- **Bake:** `tools/bake_figures.py` uses every core. Each pose is **240 px tall at 32 facings**; run/carry/stiff-arm/big-run cycles have 16 frames, the backpedal 12. Poses include a `cut` plant and a 7-frame throw (`twist_upper`). Output goes to `assets/figures/` in the `figpack` format 2. `--hero` makes the title figures, `--poses throw,catch` re-bakes a subset, and `--preview` makes a contact sheet. A full bake takes minutes; re-bake after changing a pose or the model.
- **Runtime:** `render/figures.FigureBank`.
  - Team-free lit parts per material are tinted per team on the GPU (texture colour mod), at 1/2, 3/4 or full size.
  - A soft dark silhouette edge replaces the old outline.
  - Numbers are drawn in Graduate, with the name on the back when drawn 150+ px tall; helmet logos are added.
  - Facing follows the velocity through the 32 facings. A plant/cut pose shows when the stick is ≥ `animation.cut_plant_deg` off the run.
  - `render.figure_scale 1.2` on the GPU; `art.figure_height 25`.
  - Away teams wear white when the kits clash (`main._clash`, `road_whites`).
- **Pose choice** is render-only: `main.action_for(view, player)` returns things like throw stages, catch/high-point, lock-up shove, stagger/fall, dive, tumble, kneel/rise, kick, celebrate, idle breathing.
- **Legacy:** `render/sprites.py` v8 2D sprites plus the `render/animation.py` keyframes. They are used in the ew view or when `art.ns_players != "3d"`.

### Field and stadium (GPU)
- Turf: a single full-resolution texture (`render/turf.py`).
- Per-frame perspective marks: `render/fieldmarks.py` draws the LOS (blue), the line to gain (yellow), the painted "1ST & 10", logos, end-zone names and standing goal posts.
- Stands: crowd-texture tiers (`render/stadium.Stadium`). Sky, skyline, light towers and a reactive jumbotron (`Backdrop`). Sideline chain gang, down marker and benches (v2.9).
- Lighting from the TV window (`render/lighting.py`): day / dusk (SUNDAY 4:25) / night (prime time, the Super Bowl), with lamp glows and night shadows.
- Weather overlay (`render/weather.py`), plus fx (`render/fx.py`): shake, spray, breath, flashbulbs, TD fireworks and confetti.

### HUD and broadcast ("modern look", RC #53–#59, 2026-11-22)
This replaces the earlier "look is final" retro decision. The user chose: 16:9, the GPU renderer, re-baked players, no retro option, and the score bug at the bottom.
- `render/hud.Hud`:
  - a bottom-centre score bug (team colour blocks, logos, score, timeout pips, possession, clock, down & distance; the score pulses on a change)
  - corner control hints with button glyphs (A green, B red, X blue, Y yellow)
  - lower-third result cards that slide and fade in (no wipes, a user rule)
  - top-centre prompt pills (MASH A, BIG HIT!, audibles)
  - a ground ring and a name/number tag with a stamina bar on your man
  - receiver badges showing the throw button and openness colour, with an edge arrow when off screen
  - a kick POWER column and FG panel, and a wind pill
- `render/package.Package`: the RED ZONE pill, starters and stat lower thirds, END OF Q / TWO-MINUTE cards, CLUTCH TIME, drive situational lines, playmaker stat cards (v2.8). Prime-time, playoff and championship badges.
- Play calling: `render/play_call.draw_play_call`, a 16:9 Madden-'95-style layout (step 1 type icons, step 2 play diagram cards, a detail panel, the COACH pick, a RESTING list from fatigue).
- Menus: every screen is laid out in 256×224 units and re-drawn crisp by `ui_kit.MenuCanvas` (Barlow type, studio backdrop, rounded cards, fades). The title screen shows a hero player that changes pose every 6 s.
- Cut scenes: Tecmo-style big-play panels (`render/cutscene.py`), coin toss, pregame and postgame shows.

### Sound
- `tools/make_sounds.py` and `tools/make_music.py` synthesize all SFX and chip-tune music (nothing sampled).
- `render/sound_director.py` maps sim events to sounds. The crowd is the home crowd: it cheers the home team's big plays and groans at the other side's.
- Optional local FPS '95 sample pack, and mic-recorded custom calls.

---

## 8. Testing and tooling

### Tests (`game/tests`, stdlib `unittest`, 92 files, 858 tests)
- Run from `game/`: `.venv\Scripts\python -m unittest discover -s tests`. For a subset, use a file pattern: `.venv\Scripts\python -m unittest discover -s tests -p "test_kick*.py"`. `tests/` has no `__init__.py`. Keep `-s tests` so `test__env.py` still sets the defaults flag; with `-p`, include it or set `RETRO_FOOTBALL_DEFAULTS=1` yourself.
- Each test inserts `game/src` into `sys.path` itself.
- **`test__env.py`** loads first (alphabetical order) and sets `RETRO_FOOTBALL_DEFAULTS=1`. Under it, `league.py` ignores `saves/league.json`, and `series.py` forces clear weather and no wind. Never let tests write real saves.
- Many render tests set `SDL_VIDEODRIVER=dummy`.
- Helpers:
  - `tools_sim.py`: `run_game(series, seed)` plays a whole Series headless with a scripted human and counts snaps (used by fatigue and depth tests)
  - `gpu_fake.py`: `FakeTexture`, `FakeRenderer`, `FakeCanvas`, a stand-in GPU renderer that records draw calls
- Naming: topic files (`test_movement`, `test_pursuit`, `test_tackle`, `test_pass`, `test_coverage`, `test_kick`, `test_series`, `test_game`, `test_season`, `test_franchise`, `test_playoffs`, `test_stats`, `test_weather`, `test_view`, `test_figures`, `test_controls`, `test_sound`, `test_suspend`, …) plus per-RC files (`test_rc33_quick_fixes` … `test_rc62_sideline_presnap`, `test_rc6_select`).
- Areas covered: movement/camera/field rules, pursuit, contact/struggle (incl. `TestCpuMash`), passing/coverage/catching, line play/trenches, handoffs, fumbles/turnovers, special teams/kick meters, clock/series/game flow, playbooks/coach/defense calls, difficulty, ratings/rosters/editors, season/week/real schedule/playoffs/franchise, stats/postgame/pregame/presentation/cutscenes, GPU canvas/HUD/modern screens, figures/poses/animation, sound, determinism and stability.
- Convention: a fix lands with a test that fails without it (e.g. `test_rc37_passing.PlayAction.test_hook_backers_still_drop_after_the_fake`). Tests count the total in `TASKS.md` per RC.

### Tools (`tools/`, run with `game\.venv\Scripts\python tools\X.py` from the repo root)
| Group | Tools |
|---|---|
| **Tecmo ROM research** (read-only on the ROM) | `nesrom.py` (shared loader), `inspect_rom.py` (header/sizes/vectors/hashes, `--json`), `split_prg.py`, `split_chr.py`, `dump_vectors.py`, `decode_tiles.py` (CHR → PNG sheets in `extracts/chr/`), `disasm6502.py` (bank-aware recursive-descent 6502 disassembler), `build_disasm.py` (regenerates `disassembly/generated/bank*.asm` from `disassembly/symbols/`), `find_tasks.py` (CreateTask `$C5EE` sites → entries), `peek_code.py`, `dump_tables.py` (ratings/week tables → `extracts/tables/`), `dump_playbook.py`, `run_mesen.py` (runs a headless Mesen plan), `contact_sheet.py` (tiles Mesen snapshots). The Mesen kit is `runner.lua`, `probe.lua`, `common.lua` and 60 `plans/*.lua` experiments. |
| **Genesis / Madden 95 research** (`tools/genesis/`) | Ghidra scripts `MD95Setup.java` (memory map, vectors) and `MD95Export.java` (functions, xrefs, decompiled C → `disassembly/madden95/`); BizHawk Lua recorders `md95_record_play.lua` / `md95_record_tackle.lua` (dump 68K RAM each frame; contain hard-coded scratch paths); numpy analyzers of the RAM dumps (`md95_player_fields.py`, `md95_player_motion.py`, `md95_step_vs_frames.py`, `md95_tick_cadence.py`, `md95_tackle.py`; player structs at `$B100` + 128×n); `md95_linear_disasm.py` (capstone m68k); `montage.py` |
| **FPS '95 (local-only)** | `fps95_files.py` (read-only parsers), `fps95_playbook.py` (→ `saves/local_playbook/fps95.json`), `extract_fps95_audio.py` (→ `saves/local_audio/fps95/`), `import_stadium_art.py` (→ `saves/local_art/stadiums/`) |
| **Data generation** | `make_playbooks.py` (formations, plays, team formation sets → `data/playbook.json`, `teams.json`), `make_defenses.py` (defense calls/fronts), `make_rosters.py`, `make_league.py` |
| **Asset baking** | `bake_figures.py`, `export_sprite_kit.py` (→ `sprite_kit/`, all outfits; `--sheets-only`), `make_sounds.py`, `make_music.py`, `make_helmet_template.py`, `make_icon.py` |
| **Probes / balance** | `balance.py [N] [--level=] [--smart] [--all] [--mixed] [PLAY…]`, `sim_game.py [games] [seed0] [--fps]`, `exploit_probe.py` (`--sweep=K`, `--all`, `--scramble`; flags plays averaging ≥ 12 yd and similar), `line_probe.py`, `pass_probe.py` (`--matchup`), `feel_probe.py` (start/cut/glide vs Madden numbers), `gpu_spike.py` |
| **Viewers / release** | `anim_viewer.py` (`--sheet`), `install_prod.py [--dest] [--fresh-saves]` |

### Research notes (`research/`, with confidence labels)
| File | Topic |
|---|---|
| `cartridge.md` | Tecmo ROM header, mapper (MMC1), banks, vectors |
| `bank-map.md` | PRG bank roles (banks 1–4 and 7 known; 0, 5, 6 unclear) |
| `game-loop.md` | Boot, NMI, the **task kernel** (no single state variable), task map |
| `memory-map.md` | Tecmo RAM map (task slots, camera, objects at `$0300`) |
| `input.md` | Controller read (`$0D`/`$0F`), play-select input |
| `player-state.md` | On-field object model and the rating record loader |
| `ball-state.md` | Ball/play state flags |
| `camera.md` | Directional dead-zone camera measurements |
| `passing.md` | Ball speed 2.75 px/f, arc 0.23×distance, the throw lands on the receiver |
| `tackling.md` | Strength dead band, struggle, knockdown tumble |
| `ratings.md` | Rating tables, CPU week buff, team blocks |
| `playbooks.md`, `formations.md` | Tecmo play script and formation data |
| `graphics.md` | CHR layout notes |
| `emulator-harness.md` | Mesen 2 headless harness |
| `fps95-playbook-format.md` | FPS '95 STOCK plan/play/profile file formats |
| `madden95/findings.md` | Madden '95 movement/timing (20–30 Hz logic, ramps, glide, tackle momentum ~40% kept, ×0.85/f) |
| `open-questions.md` | Q-xxx log (status, evidence, next experiment) |

`specs/gameplay-spec.md` (v0.1, tagged [T] Tecmo / [A] adapted / [N] new) and `specs/movement-spec.md` (DRAFT, measured Tecmo movement) are the original behaviour specs. `disassembly/` holds generated listings (`generated/bank0-7.asm`) and `madden95/` Ghidra exports (`decompiled.c`, `functions.tsv`, `ram_xrefs.tsv`, `linear.asm`).

### Other folders
- `baseball/`: the original one-at-bat baseball prototype (`src/main.py, sim.py, park.py, camera.py, figures_bb.py`, `play.bat`, tests). It uses the sprite kit's baseball outfits. **The real baseball game now lives at `E:\FrontPageSportsBaseballPro`** and is covered by a separate guide.
- `sprite_kit/`: the 3D football player exported as sprite sheets in several outfits (football, athlete, basketball, soccer, baseball, boxing, wrestling, zombie…), the base for the other sports games. Built by `tools/export_sprite_kit.py`. See `sprite_kit/README.md`. RC #55 notes say some outfits' sheets were not finished.
- `original/`: the reference ROM (never modified). There are also a Tecmo `.nes` and a Madden `.bin` at the repo root. `extracts/` and `backups/` hold analysis output and pre-change snapshots (ignored here).

---

## 9. Conventions, rules and gotchas

### Project rules (from `CLAUDE.md`)
- **Never modify or distribute the ROM.** The game must run without it.
- **Ship no Tecmo (or Sierra/EA) assets.** Extracted CHR, audio and plays are for analysis only. FPS '95 audio, plays and stadium art are allowed **only** as local-only files under `game/saves/local_*`, never in `game/data` or `assets`.
- Don't copy original assembly into the engine. Express the observed behaviour in our own code.
- Keep reverse-engineering code (`tools/`, `research/`, `disassembly/`) separate from game code (`game/`).
- Document before porting. Use confidence labels **CONFIRMED / HIGH CONFIDENCE / LIKELY / SPECULATIVE / UNKNOWN**, and never present a guess as fact. Separate evidence, inference and hypothesis.
- Uncertain symbols get names like `Maybe_X` / `Unknown_03F2`.
- Work in small verified slices, and update the docs (`TASKS.md`, research notes, `open-questions.md`) after meaningful findings.
- Don't rewrite working systems for style. Look at the existing files before broad changes.
- Every mechanic should be testable. Keep deterministic seeded RNG.
- Team identity: city names are real and the colours follow each city's NFL team (user request, local use). **Nicknames, emblems and logos are original**, with no league names or logos.

### Working conventions seen in the code
- Comments cite the RC number or date and the user's words ("2026-09-27, the user: …"). New tunables go in `tuning.json` with a `_comment_*` key, not in code constants.
- The sim must stay pygame-free (`football/`, `ai/`, `engine/interp.py`, `engine/camera.py`, `engine/controls.py`).
- Render-only effects must not change sim results. The RC #51 slides, for example, were verified by identical sim games before and after.
- Balance changes are measured with the probes (`balance.py`, `sim_game.py`, `exploit_probe.py`, `feel_probe.py`), and the numbers are logged in `TASKS.md`.
- The user picks RC scopes. Plans are logged as "PROPOSED" in `TASKS.md` before they are built.

### Gotchas
- **The specs and old README sections are stale.** The tuning and code are current:
  - field width is `inbounds_bottom 500` (40 yd), not the spec's 339
  - `ball_speed` is 3.85, not 2.75
  - the contact box is `[16, 9]`, not 14×8
  - windup is 10 frames, not 14
  - the FG formula changed (§4)
  - the momentum movement model is the default, not classes
  - 11 v 11, not 9 v 9 (`play.py`'s docstring still says 9-man)
  - teams pick `formations`, not a fixed 8-play `playbook`
- **The simulation is always east/west.** "Up the screen" exists only in `render/view.py`. D-pad input is rotated by `view.dpad_to_field` only when `Series` is in `FIELD`/`KICK`.
- **Two render paths:** tests, screenshots and headless runs use the **software** 256×224 path; the real window uses the **GPU**. A visual change may need both, or a `gpu_fake` test. Software screenshots don't show the modern HUD or menus.
- **SDL viewport:** never set a negative viewport x or y (SDL 2.32 with D3D draws nothing). Use `Fx.viewport_offset`.
- **Saves safety:** tests must run with `RETRO_FOOTBALL_DEFAULTS` (set by `test__env.py`). An earlier fuzz run wrote to the real saves through the menus, so redirect every save path in any new automation.
- `saves/league.json` overrides `data/league.json`, and an open franchise's league overrides both (`league.use`). `saves/local_playbook/fps95.json`, when present, **replaces the playbook in real games**, so behaviour differs between machines with and without it (`sim_game.py --fps`).
- The figure bake is heavy: minutes on every core, tens of MB of PNGs. The old atlas format needed 1.3 GB of RAM, which is why `figpack` exists. Change `figure3d.py` → re-bake → re-export the sprite kit if the other sports need it.
- `main.py run_window` is one very large function holding all app state as closures. Expect to edit it for any new screen, HUD hook or input.
- The Genesis Lua scripts contain hard-coded temporary scratch paths.

---

## 10. Where to look for X

| X | Look in |
|---|---|
| Change a speed, tackle, pass or kick number | `game/data/tuning.json` (then `tools/balance.py`, `sim_game.py`, `feel_probe.py`) |
| How a player moves / momentum / glide | `football/player.py` (`drive`, `_drive_momentum`), tuning `movement`, `speed`, `archetypes` |
| What happens at the snap / during a down | `football/play.py` (`_snap`, `_live`, `_offense`, `_defense`) |
| End-of-down rules, downs, scoring, possession | `football/series.py` `_resolve`, `_after_down_state`, `new_drive` |
| Clock, timeouts, two-minute warning, CPU clock | `football/series.py` (`_tick`, `_charge_runoff`, `call_timeout`, `cpu_clock_mode`), tuning `series` |
| Tackle / struggle outcome | `football/contact.py`, `Play._carrier_contact` / `_struggle` / `_tackle`, tuning `tackle`, `contact` |
| Pass targeting, lob vs bullet, CPU QB reads | `Play._qb_pass`, `_launch`, `open_score`, `_cpu_wants_throw`; `football/ball.py`; tuning `passing` |
| Catch / INT / breakup | `football/catch.py`, `Play._flight_arrives`, tuning `passing` / `chaos` |
| Coverage behaviour | `ai/coverage.py`, tuning `coverage` |
| Blocking, holes, pulls, double teams | `ai/blocking.py`, `Play._engage_blocks` / `_run_block_*`, tuning `blocking`, `fits`; `playbook.json` `fits` |
| Defender pursuit, dives, chaser | `ai/pursuit.py`, `ai/defender.py`, tuning `defense`, `tackle` |
| Fumbles and loose balls | `Play._fumble` / `_recover`, `ball.LooseBall`, tuning `fumbles`, `chaos` |
| Kickoffs, punts, FG, onside, blocks | `football/kick.py`, `Series._kick_step` / `start_kick`, tuning `kick`, `render/kick_hud.py` |
| Plays, formations, defensive calls | `data/playbook.json` (generate with `tools/make_playbooks.py` / `make_defenses.py`); local FPS book `football/local_playbook.py` |
| Play-call categories and the coach | `football/play_calls.py`, `football/coach.py`, `Series.select_groups` / `_ask_coach` |
| CPU play calling (offense/defense) | `Series.cpu_pick_play`, `cpu_defense_call`, `cpu_fourth_down`; tuning `cpu_defense` |
| Difficulty | `football/difficulty.py`, tuning `difficulty.levels` |
| Ratings → sim | `football/ratings.py`, tuning `ratings` |
| Teams, uniforms, edits | `data/teams.json`, `football/teams.py`, `render/team_editor.py` |
| Rosters, depth charts, CSV | `football/league.py`, `render/roster_editor.py`, `data/league.json` |
| Fatigue and subs | `football/fatigue.py` |
| Weather and wind | `football/weather.py`, `render/weather.py`, tuning `weather` |
| Season, schedule, standings, playoffs | `football/season.py`, `arc.py`, `week.py`, `render/season_screens.py` |
| Franchise (cap, draft, trades, aging) | `football/franchise/*`, `render/franchise_screens.py` |
| Save/resume mid-game | `football/suspend.py`, `main.resume_saved` / `save_game_in_progress`, `render/pause.py` |
| Stats | `football/stats.py`, `render/stats_screen.py`, `franchise/league_stats.py` |
| Main loop, fixed step, app states | `game/src/main.py` `run_window`, `engine/interp.py` |
| Input and bindings | `engine/input.py`, `engine/controls.py`, `render/controls_screen.py` |
| Camera / view orientation / zoom | `render/view.py` (draw), `engine/camera.py` (sim camera), tuning `view`, `camera` |
| GPU renderer | `engine/gpu.py`, `render/gfx.py`, `tests/gpu_fake.py` |
| Player art | `render/figure3d.py` → `tools/bake_figures.py` → `render/figpack.py` → `render/figures.py`; pose pick `main.action_for` |
| Field / stadium / lighting | `render/turf.py`, `fieldmarks.py`, `stadium.py`, `lighting.py`, `fx.py` |
| HUD, score bug, badges, result cards | `render/hud.py`, `render/package.py`, `render/receiver_box.py` |
| Play-call screen | `render/play_call.py` (GPU), `render/select_screen.py` (legacy) |
| Menus / UI kit | `render/menus.py`, `ui_kit.py`, `theme.py`, `transition.py`, `pause.py` |
| Sound and music | `engine/audio.py`, `render/sound_director.py`, `render/stings.py`, `tools/make_sounds.py`, `tools/make_music.py` |
| Tecmo research facts | `research/*.md`, `specs/*.md`, `tools/` ROM tools |
| Madden '95 findings | `research/madden95/findings.md`, `tools/genesis/`, `disassembly/madden95/` |
| Version history / what's next | `TASKS.md` (bottom: the latest RCs and the "Immediate Backlog") |
