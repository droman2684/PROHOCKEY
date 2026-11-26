# Front Page Sports Baseball Pro — Codebase Guide

A self-contained briefing for a Claude session that has no access to the repo. Everything here was
verified by reading the source on 2026-11-26 (working tree on branch `clean-graphics-upgrade`,
last commit `eb34c58`, 2026-11-16, plus a large set of uncommitted changes; see §1.4). Line numbers
are approximate anchors (`L123`) and drift as files change. "UNCERTAIN" marks things not fully traced.

---

## 0. TL;DR

- **What it is:** an original baseball game in **Python 3.12 + pygame-ce 2.5.8**, with an optional SDL2 hardware
  renderer (`pygame._sdl2.video`). Players are **pre-rendered 3D sprites** (16 facings) recoloured per team
  at runtime. The parks are painted, perspective-projected 3D polygons and ray-cast ground textures.
- **League:** the real 30 MLB clubs, their 26-man rosters (`data/teams.json`) and 30 real parks plus 3 fictional ones (`sim.PARKS`).
  Every asset is original or open-licensed (synthesized sounds, SIL OFL fonts).
- **Sibling project:** spun off from Front Page Sports Football Pro (`E:\FrontPageSportsFootballPro`), and shares
  the 3D-player/sprite-kit lineage (`render/figure3d.py` started as the football model). **It is standalone and imports nothing from football.**
- **Core split:**
  - `src/sim.py` is the rules and physics. It has no pygame, runs fixed-step at 60 Hz and is deterministic by seed.
  - `src/main.py` holds `Game`, which does presentation: camera, poses, HUD, sound, draw order.
  - `src/states.py` is the state machine for menus, the game, inning breaks, final, season and franchise.
- **Two simulators:** games the user plays run through `sim.py`. Quick-sim (CPU games, sim-to-date, playoffs) uses a
  separate plate-appearance stat model in `season.py`, calibrated against `sim.py` by `tools/season_balance_probe.py`.
- **Version** is `__version__ = "1.1.0"` in `main.py` L56. README reports "1.1.0 RC1 Stable and clean". `release/` holds
  dated sub-builds tagged up to 1.1.8 (2026-11-25).

---

## 1. Running, testing, releasing

### 1.1 Setup and run (Windows)
```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt        # pygame-ce==2.5.8
.venv\Scripts\python src\main.py                                # or double-click play.bat
```
- `play.bat` runs `cd /d "%~dp0"` and then `.venv\Scripts\python src\main.py %*`.
- `requirements-tools.txt` (`numpy>=2.0`, `pygame-ce>=2.5`) is only needed for baking and tools. Note that the
  runtime also uses numpy in places: field_texture, park_projector, baseball_sprite, figures, and the PyInstaller spec's hidden imports.
- `requirements-build.txt` pins `pygame-ce==2.5.8` and `PyInstaller==6.22.3`.
- `.venv` is Python 3.12.10 with pygame-ce 2.5.8 (SDL 2.32.10). pytest is not installed.
- `.m3qa/` is a second throwaway venv (pip + pygame-ce only). `tools/season_balance_probe.py`'s docstring names it. It is gitignored.

### 1.2 Command-line flags (`main.py`, parsed by hand from `sys.argv`; there is no argparse)
| Flag | Effect |
|---|---|
| `--shots N,N,...` | **Headless mode.** Set at import time. Forces `SDL_VIDEODRIVER/AUDIODRIVER=dummy`, runs N frames calling `game.step()` directly, and saves PNGs on the listed frames. |
| `--out PREFIX` | Screenshot prefix (default `shot`). |
| `--auto` | Perfect swings at strikes, CPU-called pitches, assisted fielding through the real controls. |
| `--autofield` | No fielding input; the auto-start fielder (F4 behaviour) plays the ball. |
| `--jitter N`, `--aim ax,az` | Offsets perfect-swing timing; holds a fixed swing zone. |
| `--debug` | F3 overlay on. |
| `--title` / `--pause` | Also saves `_title.png`, `_retired.png` and `_pause.png`. |
| `--bat-view NAME`, `--quality LEVEL`, `--size WxH` | Headless camera, quality and size. |
| `--seed N` (default 1), `--outs N`, `--bases 1,2,3`, `--bottom` | Start situation. These work in any mode. |

Example: `.venv\Scripts\python src\main.py --seed 6 --shots 40,200,560 --out shot --auto`

**Environment variables:**
- Renderer: `FPSBB_NO_GPU=1` (software renderer), `FPSBB_NO_VSYNC`.
- Data and assets: `FPSBB_TUNING=path` (alternative tuning.json), `FPSBB_SPRITES=path` (alternative sprite root, e.g. `assets/sprites_v1`).
- Park: `FPSBB_FIELD=flat` (flat polygon ground instead of the painted texture), `FPSBB_PARK_*` and `FPSBB_LAMP_GLOW_QUANTUM`.
- Muting: the 2026-11-23 plan says every launch, probe and test runs muted with `SDL_AUDIODRIVER=dummy`.

### 1.3 Tests
- Framework: **stdlib `unittest`**. There is no pytest, no conftest and no config file.
- Command: `.venv\Scripts\python -m unittest discover -s tests`
- Each test file inserts `src/` into `sys.path` itself. 36 files call `os.environ.setdefault("SDL_VIDEODRIVER","dummy")`,
  and some also set `SDL_AUDIODRIVER`.
  - Some tests import helpers from other tests: `from test_bases import at_bat, play` and `from test_sim import MIDDLE, OUTSIDE, perfect`.
  - One test adds `tools/` to the path and calls `tools/bake_sprites.py` functions.
- **Last run (2026-11-26, this working tree): 626 tests in about 102 s, 1 failure, 0 errors.** The failure is
  `test_zone_swing.ZoneSwing.test_next_zone_still_makes_weaker_contact` (`1176.67 not less than 1157.08`), a tuning or contact
  drift. README's "100% green" is therefore stale. There is also a DeprecationWarning from `tools/bake_sprites.py:264` (`convert_alpha` depth arg).
- The run does not dirty git. Tests use `tempfile` where they write.

### 1.4 Repository state caveats (as of 2026-11-26)
- On `clean-graphics-upgrade`, with many uncommitted changes:
  - `src/` modified: sim, main, states, park, figures_bb, render/figures, model4, poses, replay and others.
  - Data files modified.
  - **The sprite format migrated from Format 1 atlases to Format 2 per-pose strips.** In git, `assets/sprites/*/layers/figures_{mat,shade,spec,decal}.png` show as deleted and `layers/poses/` folders are untracked.
- Other branches: `main`, `rc1-clean-matchup`. There are two locked Claude agent worktrees under `.claude/worktrees/agent-*`. They are full repo copies, so ignore them.
- `CLAUDE_CODE_HANDOFF.md` (2026-10-29) is partly stale. It describes Format 1 atlases (`figures_mat.png`, `figures.cells`) for the
  close-up bank, but the live close-up bank is now Format 2 (`v5_human`, 420 px, cell 589×589, foot (294,544)). See §7.

### 1.5 Release build
`powershell -ExecutionPolicy Bypass -File tools\build_release.ps1 [-Python p] [-Version 1.1.0] [-OutputDirectory release] [-SkipSetupExe]`
1. Picks a Python: PATH, then `%LOCALAPPDATA%\Programs\Python\Python312`, then `.venv`. It asserts version ≥ 3.12 and that pygame and PyInstaller import.
2. Runs `tools/build_icon.py` on `assets/branding/FPS Baseball Pro 2K26 Emblem.png`, producing `fpsbb.ico`.
3. Instantiates `figures_bb.Figures()` to refresh the sprite caches.
4. Runs `python -m PyInstaller tools\fpsbb_release.spec --noconfirm --clean --distpath release\portable --workpath release\build`. The spec gives:
   - a one-folder, windowed, UPX build named `FPSBaseballPro`, with entry `src/main.py` and `pathex=src`;
   - bundled data: the `data/*.json` files (teams, uniforms, tuning, controls, settings, rookie_eligibility) and all of `assets/`;
   - hidden imports: numpy, `pygame._sdl2(.video)`, `engine.gpu`, `render.*`;
   - excludes: tkinter and unittest.
5. Zips the result to `release\FPSBaseballPro-Portable-<ver>.zip` and stages `install.cmd`, `install.ps1`, `uninstall.ps1` and the zip in `release\installer_stage\`.
6. If the zip is under 2 GB (the CAB limit) and `-SkipSetupExe` is not set, writes an IExpress `.sed` and runs
   `iexpress.exe /N /Q`, producing `release\FPSBaseballPro-Setup-<ver>.exe`.
- `install.ps1`:
  - requires 64-bit Windows;
  - unpacks to `%LOCALAPPDATA%\Programs\FPSBaseballPro`;
  - creates Start Menu, Desktop and Uninstall shortcuts. `-Quiet` is set via `FPSBB_INSTALL_QUIET=1`.
- `uninstall.ps1` keeps user data. `tools/m8_release_smoke.ps1` runs an isolated-profile install, launch and uninstall smoke test (against `release\rc1_gate_test`).
- **Installed user data** goes to `%LOCALAPPDATA%\FrontPageSportsBaseballPro\`: settings, controls, saves, exports and the field cache. A source checkout uses `<repo>/data/` (`paths.py`).

---

## 2. Architecture

### 2.1 Layers
```
controls.py (input → Frame) ──► states.Machine (top state only gets update) ──► main.Game.step()  (one 1/60 s sim tick)
                                                                                 └─► sim.AtBat.update(...)  pure rules/physics
states.Machine.draw ──► main.Game.draw()  (camera → park → figures → fx → HUD)  ──► Surface (software) or engine.gpu.Canvas (GPU)
```
- **The sim never imports pygame.** It talks to presentation through:
  - `AtBat.events`, a list of string cues (`release, swing, crack, foul, throw, tag, out_call, dive, error, robbery, done, ...`) that the renderer clears;
  - presentation-only fields: `feedback_text`, `call`, `landing`, `Fielder.action/action_t/glove_at`, `Runner.stride/facing`, `Pitch.seam_phase`, `Ball.wall_event`.
- `main.py` sets two sim knobs: `ab.hit_mode` and `ab.pitch_speed_scale`. The latter slows pitch flight for readability and scales the timing windows to match.

### 2.2 Fixed timestep (`src/fixedstep.py`, 10 lines)
```python
MAX_FRAME = 0.25
def consume(accumulator, elapsed, step):
    total = min(MAX_FRAME, max(0.0, accumulator) + min(MAX_FRAME, max(0.0, elapsed)))
    count = int((total + step * 1e-9) / step)
    return total - count * step, count
```
- Main loop (`main.py` ~L3427–3476):
  - `clock.tick(0 if vsync else 120)`, then `controls.poll()`.
  - `fixedstep.consume(acc, elapsed, S.DT)` with `S.DT = 1/60`.
  - `machine.update(frame)` runs once per step. Pressed-edge events go to the **first** step only.
  - It draws only if `updates > 0`. There is no render interpolation; otherwise it waits 1 ms.
- A stall longer than 0.25 s is dropped, not caught up. That is at most 15 steps per frame.
- F11 or Alt+Enter toggles fullscreen.

### 2.3 Render path selection
- `main()` L3321 works as follows:
  1. DPI awareness, then `pygame.init()`.
  2. Exits if `figures_bb.available()` is false ("run tools/bake_sprites.py").
  3. Loads preferences.
  4. If not headless and `engine.gpu.available()` is true, builds `GpuDisplay`. Logical size is **1920×1080** and `window = display.canvas`, an `engine.gpu.Canvas`.
- **GPU draw:**
  - `display.begin()`, then either `machine.draw(canvas)` for the live `AtBat` state, or `machine.draw(ui_surface)` for menus.
  - `ui_surface` is a 1080p SRCALPHA Surface uploaded as a streaming texture.
  - Then `display.present()`.
- **Software fallback** (on `pygame.error`/`RuntimeError`, in headless mode, or with `FPSBB_NO_GPU`): `pygame.display.set_mode(vsync=1)`, then `machine.draw(window)`, then `flip()`.
- All drawing goes through `render/gfx.py`, which dispatches to Canvas methods or `pygame.draw`, so the draw code is shared.

### 2.4 Game flow / state machine (`src/states.py`)
- `Machine` (L23) is a stack with `push/pop/replace`.
  - `update` gives input to the **top state only**.
  - `draw` draws the top state only. Overlay states draw `self.below` themselves and then shade.
- Transitions:
```
Title ─► PLAY BALL ───────────────────────────────────────────► AtBat
      ─► EXHIBITION SETUP ─► (LineupEditor ─► LineupPlayerPicker) ─► AtBat
      ─► SEASON MODE / FRANCHISE MODE ─► CareerSavePicker ─► SeasonHub | FranchiseHub ─► (_play) ─► AtBat
      ─► SETTINGS ─► KeyBindings
      ─► QUIT
AtBat ─► Pause (Esc/P/focus lost) ─► LineupCard | CameraOptions ─► BatCameraEditor | Settings | Manager | RESTART INNING | QUIT
      ─► Manager ─► ManagerChoices    (F6, between batters, when legal)
      ─► InstantReplay                (when ReplayRecorder has a clip; software path only, see §4.10)
      ─► SideRetired (3 outs) ─► pop back to AtBat (new_half)  or  ─► Final
Final ─► box score; writes season/franchise result + save ─► SeasonHub | FranchiseHub | Title
FranchiseHub(SeasonHub) ─► FranchiseManager ─► PlayerCard / FranchisePlayerPicker
                        ─► FranchiseHistory, OffseasonManager, league JSON export/import
```
- Live-game phases inside `sim.AtBat`: **SET → WINDUP → PITCH → CALL → SET …** or **→ IN_PLAY → DONE**. Dispatch is `getattr(self, "_"+phase.lower())`.
- `HalfInning` chains at-bats (3 outs, or a walk-off). `Match` chains halves (innings, extras, mercy, the extra-inning runner).
- Dead code: `states.FranchiseSetup` and `states.BatterKineticState` are never created. `Game._compute_locked_envelope` and `_needs_camera_relock` are never called.

### 2.5 `main.Game` (L281): one live game
- **It owns:**
  - setup (teams, innings, difficulty, park, DH, …) and `S.Match`;
  - `Camera`, `Park`, `Effects`, `BigGameFx`, `BroadcastHud`, `Figures`;
  - `Sound` (L166: synthesized wavs plus a runtime-generated square-wave menu theme);
  - `ReplayRecorder` and `anim.Animator`.
- **Methods:**
  - game lifecycle: `next_batter` L574, `new_half` L584, `new_game` L596;
  - manager moves L629–720;
  - settings and video: `apply_preferences` L1174, `apply_video` L1200;
  - `draw_park_only` L1446 (title backdrop).
- **`step()` (L722):**
  1. Routes input to batting, pitching or fielding (`throw_chord`, `analog_move`).
  2. Calls `ab.update(...)`.
  3. Consumes `ab.events`: sound, particles, camera shake when exit velocity ≥ 95 mph, fireworks, crowd energy, replay triggers.
  4. Runs `_camera()` last. `hit_stop_t` freezes the sim briefly while camera effects keep running.
- **`draw()` (L1466) order:**
  1. `park.draw` (sky, ground, stands, crowd, boards; cached)
  2. `big_fx.draw_background`
  3. `effects.draw_trail`
  4. Shadows for everything
  5. Ball/landing marks
  6. Figures, ball, mitt and particles, depth-sorted far to near
  7. `big_fx.draw_foreground`
  8. `_zone_overlay` (SET to CALL)
  9. `_prewarm_field_view` (pre-colours field-camera sprites during the pitch)
  10. `_hud()` (scorebug, matchup panel, banners, field map, job panel, pitch menu and meter)
  11. Art label (F2)
  12. `_debug_overlay` (F3)
  13. `replay_recorder.capture`
- **Pose selection:** `_pitcher_pose`, `_fielder_pose`, `_batter_pose_r` and `_runner_pose` (~L1914–2300) call `anim.*` with `ab.phase`, `phase_t`, `pitch_t` and the swing-frame deltas.

---

## 3. Module reference

### 3.1 `src/` (top level)
| File | Lines | Responsibility / key names |
|---|---|---|
| `sim.py` | 4668 | All rules and physics. Classes `Pitch` L297, `Ball` L340, `Fielder` L499, `Runner` L646, `AtBat` L804 (about 3300 lines, the bulk of the file), `HalfInning` L4100, `Match` L4238. Park table `PARKS`, plus `fence_dist`, `wall_height`, `set_park_profile`, `fair`, `in_park`, `predict`, `batted_ball` and `assist_input` L4648 (the auto-fielding / headless driver). Details in §4. |
| `main.py` | 3483 | `Game` (presentation and orchestration), `Sound`, `main()`, the headless shot driver, camera logic `_camera()` L1054 and `_high_view()` L1351, pose pickers, the HUD composition, and `CATCHER_GHOST` plus the `FIELD_EASE_*` camera constants. |
| `states.py` | 3075 | The state machine and every screen class (§2.4). Also `Menu` L51, `text`, `shade`, `bat_views`. `ExhibitionSetup` L251 (19 rows), `Settings` L448, `KeyBindings` L613, `LineupEditor` L667, `InstantReplay` L767, `AtBat` L803 (`AUTO_NEXT=100`), `Manager` L911, `SideRetired` L970, `Final` L1190, `CareerSavePicker` L1432, `SeasonHub` L1496 (`SIM_SAVE_EVERY=300`), `FranchiseHub` L2180, `FranchiseManager` L2361, `OffseasonManager` L2561, `Pause` L2734, `CameraOptions` L2790, `BatCameraEditor` L2863, `LineupCard` L2961. |
| `camera.py` | 213 | Perspective camera without pygame. `Camera(w,h,fov)` with `pos/look/set_fov/update`, `project`, `polygon` (near-plane clip, `NEAR=2.0` ft), `screen_on_y`, `scale_at`, `horizon_y`, `heading`, `yaw_index` (16 facings), `rack_focus`, `dof_blur_factor` and `trigger_impact_shake`. Also `fit(...)` (frames a set of points) and `spring(x,v,target,omega,dt)` (exact critically damped spring). |
| `controls.py` | 192 | Input layer. `Controls.poll()` returns `Frame(pressed, held, quit, focus_lost, key_pressed, pointer, pointer_moved, stick, toggle_fullscreen)`. Also `Frame.aim`, `set_key`, the `ACTIONS` tuple, radial stick deadzone, pad hot-plug and migration of old binding files. |
| `anim.py` | 802 | Animation timing read off the sim's clocks, with no pygame. Constants `PITCH_FRAMES=13` (release 8), `SWING_FRAMES=13` (contact 6, follow 10), `THROW_FRAMES=9` (release 4), `RUN_FRAMES=12`, `RUN_CYCLE_FT=11.2`, `JOG_CYCLE_FT=6.6`. `step(points,t)` tables, pose functions, `TRANSITIONS`/`BRIDGE` (baked bridge clips) and `Animator` L542. |
| `bat_path.py` | 130 | Bat capsule geometry. `BARREL_HALF_LENGTH=0.62`, `SWING_VARIANTS` (9 lanes), `SWING_ZONE_LANES`, 60-fps timing (`SWING_FRAMES_60=48`, `SWING_CONTACT_60=22`, `SWING_FOLLOW_60=36`), `barrel_segment`, `contact_geometry` (used by sim), plus `swing_plane_parameters` and `hip_shoulder_separation` (used when baking). |
| `park.py` | 1795 | `Park` L123, render only. Builds the ground, stands, towers, details and crowd from `sim` fence data plus `render.stadium_specs`. Caches the static layer per camera. Also `ground_elevation/ground_normal` (mound radius 9 ft, peak 10 in), `next_time`, `set_quality`, batter-box wear, `draw_player_shadows`, `trigger_hr_celebration`, `begin_motion`. |
| `figures_bb.py` | 706 | `Figures` L105: runtime player drawing. Loads banks, colours per team through `render.figures.FigureBank`, keeps an LRU of up to `CACHE=3000`, and limits new colouring to `MISS_BUDGET_MS=4.5` per frame. Uses an async decode thread, `_draw_gpu`, `precolor`, `shadow` and `lettering_color`. `CLOSEUP_MIN_PX=170`. |
| `season.py` | 1420 | Season schedule, saves, workload, the quick-sim stat model, standings, leaders, awards and playoffs (§6). |
| `franchise.py` | 2151 | Multi-year franchise layer over a season dict (§6). |
| `boxscore.py` | 231 | Builds the scorebook from `match.log`: `build`, `compact_events`, `decisions`, `player_of_game`, `key_plays`. |
| `rosters.py` | 254 | Loads `data/teams.json` at import (`PACK`, `LEAGUE`, `TEAM_IDS`, `DEFAULT_MATCHUP`). Accessors `players/player/lineup/batting_ratings/fielding/pitcher/pitcher_for/identity`. Franchise overrides via `set_player_overrides/set_identity_overrides`. Also `player_archetype`, `player_equipment`, `uniform_palette`. |
| `replay.py` | 72 | `ReplayRecorder`: downscaled screen captures (§4.10). |
| `tuning.py` | 39 | `section(name)` returns `{key: value}` from `data/tuning.json`, or `$FPSBB_TUNING`. Read-only and bundled. A missing key raises `KeyError` naming the file and section. |
| `preferences.py` | 71 | `PATH=user_file("settings.json")`, `DEFAULTS`, `load()` (validates and clamps), `save()`. |
| `paths.py` | 25 | `RESOURCE_ROOT` (`sys._MEIPASS` or the repo root), `user_data_root()` (`%LOCALAPPDATA%\FrontPageSportsBaseballPro` when frozen, otherwise `<repo>/data`), `user_file(*parts)` (creates parent folders). |
| `fixedstep.py` | 10 | Accumulator (§2.2). |
| `effects.py` | 4 | Re-export of `render.effects.Effects`. |

### 3.2 `src/engine/`
| File | Responsibility |
|---|---|
| `gpu.py` (473) | Hardware renderer on `pygame._sdl2.video` (`Window`, `Renderer`, `Texture`; D3D11/OpenGL/Metal; no shaders). `available()` L26 is False for the dummy driver or `FPSBB_NO_GPU`. `Canvas` L89 (`is_gpu_canvas=True`) is Surface-like: texture cache for `gfx.STATIC` surfaces, streaming textures, blend modes, ear-clipping `_triangulate`, `round_rect`, `multiply_tint`, `add_disc/add_quad`, `draw_textured_quad`. `GpuDisplay` L369: logical size `(1920,1080)`, presets 720p–1440p, `apply_mode`, `map_pointer`, `begin/present`. `_set_app_id` handles DPI and the AppUserModelID. |
| `__init__.py` | Placeholder (one line). |

### 3.3 `src/render/`
**Players and sprites**

| File | Runtime? | Responsibility |
|---|---|---|
| `figures.py` (1468) | yes | `FigureBank` L199: loads `figures.json` (Format 2 via `_init_format2` L238 plus a background decode in `WARM_POSES` order; legacy Format 1 via `_load_cells` L354, cached in `figures.cells`). Lighting LUT `_light_table` L955 (`KEY_TINT`, `FILL_TINT`, `EXPOSURE`, `SHOULDER`, `SKIN_SSS`, `SPEC_BY_MATERIAL`). `_base` L1196 does LUT, pinstripes, headgear, gloss and soft edge. `_colored` L1295 stamps uniform decals via `_stamp_uniform_decals` L829. **Latent bug:** `get()` L1386 calls an undefined `size_step()`. figures_bb never calls `get()`. |
| `figpack.py` (230) | yes | Format 2 packed strips (`FORMAT=2`, `STRIP_W=2048`). Planes `mat, shade, spec, du, dv, alpha` plus optional `pat`. `du` also encodes the decal panel kind (helmet/back/chest). Also `pack_pose`, `write`, `mirror_planes`, `Pose.plane_arrays`, `load_strip_array`. |
| `baseball_sprite.py` (273) | yes | The ball: numpy-shaded sphere, analytic figure-8 seam (108 stitches), spin, motion blur, time-of-day tint, LRU. `draw_baseball` L231. |
| `poses_baseball.py` (1130) | bake | Pose and clip library on figure3d joints. Helpers `turn/twist/spread/step/reach` (2-bone IK), `inbetween/clip/_slerp`, `add_props`, `mirror`. Clip sets `batting()` (`SWING_CONTACT=6`), `pitching()` (`PITCH_RELEASE=8`), `fielding()`, `run_frame`, `umpires()`. `baseball_library()` L690 adds the `anim.TRANSITIONS` bridges. `high_cadence_library()` L1096 holds 48–60-frame pitches, 9-zone swings, check swing and flinch, plus `_L` mirrors. |
| `figure3d.py` (1040) | bake (constants used everywhere) | v1 sphere-chain figure and shared skeleton. `MATERIALS` (13), `MAT_STEP=20`, `pose()`, `body/dressed_body`, `OUTFITS`, orthographic `render_layers` L695, `YAWS=16`, sport-neutral `library()` (inherited from football). |
| `model2.py` (944) | bake | v2 shaped player: analytic primitives (`Cone`, `Trunk`, `Ell`, `BattingHelmet`) with ray `hit` and `sdf`, exact ray renderer with soft shadows, AO and rim, `render_gbuffer_layers`, `PBR_PROPERTIES`. Needs numpy. |
| `model3.py` (732) | bake | v3: cloth folds, C-flap helmet, fingers, `build_pitch_grip`/`PITCH_GRIPS`, `BODY_ARCHETYPES`, `compute_bat_flex`. |
| `model4.py` (866) | bake | v4 anatomical athlete: `SmoothGroup` (smooth-min SDF), `FittedBattingHelmet`, `build_fielder_glove`, `build` L294. Rendering delegates to M3. Default model for `bake_sprites.py`. |
| `figures_streamer.py` (178) | **no** | `GBufferStreamer` (7-channel G-buffer, VRAM LRU). Used only by tools and tests, and its default asset folder doesn't exist. |
| `sprite_lighting.py` (290) + `shaders/sprite_lighting.frag` | **no** | `LightRig.day/dusk/night`, `SpriteLightingCompositor.compose_software` (numpy Blinn-Phong, AO, rim, team recolour). The GLSL file is reference only and never compiled. Backlog item: "wire specular/normal sprite lighting". |

**Parks and environment**

| File | Responsibility |
|---|---|
| `field_texture.py` (345) | Painted ray-cast ground. `paint()` L93 uses world-hashed numpy value noise: mow pattern, clay, mound, track. `LEVELS` (plate 20 px/ft, infield 6, park 1.5, world 0.4) are cached to `user_data/cache/field_<level>_<hash>.png` (`VERSION=4`). `ParkGround.draw(surf,cam,scale)` L267 casts one ray per pixel to z=0, picks a mip level, and renders at reduced scale while the camera moves. |
| `park_projector.py` (123) | `StaticParkProjection`: dedups and batch-projects park vertices in numpy, culls off-screen and sub-pixel faces (stand LOD while moving), and falls back to `cam.polygon` for faces crossing the near plane. It doesn't apply shake offset (UNCERTAIN whether that matters). |
| `stadium_specs.py` (1024) | `DEFAULT_SPEC` L14 and `STADIUM_SPECS` L42 (30 MLB parks). `get_spec` L998, `wall_section_at`, `angle_is_open`. Keys listed in §5.4. |
| `stadium_landmarks.py` (840) | NL East landmark drawers, plus the dispatchers `draw_wall_details` L684, `draw_static_landmarks` L755 (roof-first ordering) and `draw_dynamic_landmarks` L824 (HR celebrations). |
| `landmarks_nl.py` (874) / `landmarks_al.py` (831) | NL Central/West (10 parks) and all 15 AL parks. Shared 3D helpers (`_fence_pt`, `_poly`, `_wall_quad`, `_deck_roof`, trees, fountains, `_soft_glow`). Registries `STATIC_HANDLERS` and `DYNAMIC_HANDLERS`. |
| `backdrop.py` (324) | `Backdrop`: sky gradients (`SKY_STOPS` for day, dusk, night, rain and snow), clouds, stars. `_skyline()` draws NL East skylines inline and otherwise calls `skylines.draw_division_skyline`. |
| `skylines.py` (370) | `draw_division_skyline`: about 25 `skyline_id` branches with day/dusk/night palettes. |
| `crowd_tex.py` (403) | `build_stand_panorama` (2048×512 grandstand texture) and `crowd_tier_tile` (tileable crowd strips drawn as GPU textured quads). Seeded and cached. |
| `lighting.py` (125) | Time-of-day grade (`TINT` dusk (255,206,166), night (124,140,184)), `grade_color`, `apply_grade`, `draw_tower_glows` (additive halos and cones). |

**Uniforms and branding**

| File | Responsibility |
|---|---|
| `uniforms.py` (324) | `UniformSpec` L32, `get_uniform(team, side, style)` L126, `uniform_kit()` L298 (the runtime kit dict), `available_styles`. `STYLE_CHOICES` = classic/alternate/throwback; "color" means alternate. Reads `data/uniforms.json`. |
| `jersey_art.py` (559) | Cached RGBA decal sheets in garment UV space [−1,1]²: `front_sheet` (wordmark/crest/number/placket), `back_sheet` (number plus arched surname), `headgear_sheet`, `sample_sheet_bilinear`. Tackle-twill outline and bevel. |
| `logo_prep.py` (247) | Removes the exterior white matte from logo GIFs, crops, adds a keyline. `load_clean_logo`. |
| `team_marks.py` (41) | `draw(screen, team_id, center, size)`: boxed club logo. |

**HUD, UI and infrastructure**

| File | Responsibility |
|---|---|
| `hud.py` (762) | `BroadcastHud` L53: `score_bug` L244 (with mini diamond), `situation_badge`, strike-zone styles `draw_wsb98_strike_zone` L368 / `draw_mvp_strike_zone`, `batter_hot_cold_grid`, `draw_mvp_pitch_meter` L489, `batter_intro_lower_third`, `result_card`, `control_bar` (pad glyphs), `draw_landing_spotlight`. |
| `ui_kit.py` (402) | 1080p "studio" menu kit: `hud()` singleton, `backdrop`, `studio_veil`, `header`, `hint_bar`, `card`, `cursor`, and `load_hero_render` (team-coloured hero `.npz` renders). |
| `menu_theme.py` (62) | Thin wrapper (`scene`, `panel`, `row`, `DEFAULT_HINTS`): live park under a veil. |
| `franchise_ui.py` (1334) | Pure draw functions for the season and franchise screens (§6.4). |
| `fonts.py` (68) | `pixel_font` (Press Start 2P, LED boards), `broadcast_font` (Barlow Condensed with a SysFont fallback), `jersey_font(style)` (Pacifico, KaushanScript, Graduate, Arvo, UnifrakturMaguntia, AlfaSlabOne, Barlow). |
| `quality.py` (70) | `LEVELS` high/medium/low, `PRESETS` (table in §7.6), `normalize`, `cycle`, `settings`, `label`. |
| `effects.py` (556) | `Effects`: seeded presentation particles. `cue(event, ab, tick)` maps sim cues to shockwaves, plate rings and broken-bat bursts. Also cleat dust, mitt pop, breath, rosin, dive skid, pitch trail, track dust; `particle_items` are depth-sorted. |
| `fx.py` (319) | `BigGameFx`: dirt/turf/chalk spray, flashbulbs, HR fireworks and confetti, camera-shake offsets. `draw_background`/`draw_foreground`. |
| `gfx.py` (164) | GPU/software drawing bridge (`rect`, `polygon`, `aaline`, `textured_quad`, `blit_scaled`, `blit_dynamic`, …). `STATIC` WeakSet and `static(surf)` mark surfaces to keep as VRAM textures. |

---

## 4. Gameplay mechanics (as implemented in `sim.py` unless noted)

### 4.1 Coordinates and the field
- Units are **feet and seconds**. **Home plate is the origin.** +x points toward 1B (screen-right from behind home), +y toward CF, +z up.
- Physics constants: `G=32.2`, `MPH=1.46667`, `DT=1/60`.
- Bases: `FIRST=(63.64,63.64)`, `SECOND=(0,127.28)`, `THIRD=(-63.64,63.64)`. `BASES=[HOME,FIRST,SECOND,THIRD,HOME]`, so index 4 is home again.
- Pitching and batting reference points:
  - `MOUND=(0,60.5)`; release point `RELEASE=(-1.7,54,5.8)` for a right-hander (`RELEASE_L` mirrored).
  - `PLATE_Y=0.7` (pitch judged here), `CONTACT_Y=1.6` (bat meets ball).
  - Strike zone: `ZONE_X=0.83` half-width, `ZONE_Z=(1.6,3.5)` scaled by batter height (`×clamp(h/76,0.85,1.15)`). `BATTER_BOX=(-2.9,0.4)` for a right-hander.
- Fair and foul: `fair()` is `y>=0 and |spray|<=45°`. Spray angle runs from 0 at CF to + toward 1B/RF.
- Foul stands sit `FOUL_WALL=42` ft off each line, and the backstop at `BACKSTOP_Y=-12`. `in_park` keeps fielders `WALL_ROOM=2` ft inside.
- **Parks are data in `sim.PARKS`: 33 profiles.**
  - 3 fictional: `harbor` (the default), `green_monster`, `big_sky`.
  - 30 MLB: `citi_field` … `t_mobile_park`.
  - Each profile is `{name, fence:[(spray_deg, dist_ft) from −45..+45], wall: height_ft, wall_profile?: [(deg, h)]}`.
  - `set_park_profile(name)` sets the globals `PARK_PROFILE`, `FENCE` and `WALL_H`. `fence_dist(a)` and `wall_height(a)` interpolate.
  - The sim does not use `park.Park`.
  - Season games pick the park from `season.HOME_PARKS` (team → profile) via `season_data.home_park`. Exhibition uses `setup["park"]`.

### 4.2 Pitching
- **Pitch types** come from `tuning pitching.types`, a dict of kind → (mph, spread, (ax, az) extra acceleration). They are FASTBALL, SINKER, CUTTER, SLIDER, CURVE, CHANGEUP, SPLITTER, with KNUCKLEBALL in the spin table. Each pitcher throws four, from his `pitches` mix.
- **`Pitch`** is a closed-form constant-acceleration flight, not integrated:
  - acceleration = (ax·m, 0, az·m − G), with m = clamp(0.70 + movement·0.006, 0.65, 1.35); ax is mirrored for lefties;
  - T = 53.3 / (mph·MPH·0.94);
  - v0 is solved so the ball hits the target (x, z) at `PLATE_Y`.
- **User pitching:**
  1. Hold a direction for one of 9 spots, then press pitch1–4 (keys J/K/L/I or 1–4; pad A/B/X/Y).
  2. A **two-press meter** follows. Stage "effort" sets `pitch_effort` from 0 to 1, which scales mph and movement by 0.65–1.0. Stage "control" is a sweep from −1 to 1.
  3. The perfect band = (`meter_band_base` + control·`meter_band_control`) × fatigue × difficulty. Results are PERFECT, EARLY or LATE.
  4. The miss offsets the target by error·`meter_miss_x` / |error|·`meter_miss_z`.
  - Code: `pitch_meter_profile` L1038, `_meter_error` L1049, `_make_pitch` L1101.
- **Speed:** mph = base + pitcher `velo` + U(±spread) − tired·0.105 + (mastery−50)·0.05.
- **CPU pitching (`cpu_call` L1146):**
  - The pitch kind is weighted by the repertoire mix and mastery (`pitch_ratings`).
  - Location weights corners, edges and the middle of a 3×3 grid by count, batter power and batter contact.
  - It nibbles off the edge (`nibble_*`) while avoiding the batter-side body zone.
  - Gaussian scatter sd = (`scatter_base` + (100−control)/100·`scatter_control`) × difficulty × fatigue × mastery.
- **Calls:** `_called_strike` L1086 calls a pitch inside the zone a strike. A pitch within 0.12 ft outside can be framed with chance clamp((framing−50)·0.007, 0, 0.35); framing falls back to the catcher's `hands`.
- **Hit by pitch** requires the pitch to cross the `hbp_body_*` volume.
- **Wild pitches and passed balls:** `_loose_pitch` L2012 handles dirt balls with runners on, using catcher `blocking`.
- **Fatigue:**
  - `effective_stamina` L989; `fatigue_state` L1004 returns FRESH, TIRING, TIRED or GASSED;
  - `tired` L1016 is 0 until 45% of stamina is used, ramps to 26 at 100%, then keeps rising up to `fatigue_cap`;
  - with runners on, the delivery is a stretch scaled by `STRETCH_SCALE`.
- **Pickoffs and balks:**
  - CPU pickoffs `_cpu_pickoff_check` L1454; `_pickoff` L1661 uses the `pickoff` rating, which defaults to control.
  - Step off `_step_off` L1698 (Q). The third disengagement is `_balk` L1715, which advances every runner one base.
- **Intentional walks** are CPU decisions in `HalfInning._new_at_bat` (`ibb_*` keys) and aim at `ibb_outside_x`/`ibb_height`.

### 4.3 Batting (the "zone swing")
- **The zone grid:** the strike zone is a 3×3 grid. Hold a direction for the zone you expect; no direction means the middle. The held zone is highlighted yellow.
- **Hit modes** (`hit_mode` setting):
  - "cursor": the aim is a 3×3 cell or a float cursor, and `aim_spot` maps it to (x, z);
  - "directional": the direction sets the hit direction only.
- **Swing timing:** a swing records `swing_frame`. Contact is resolved exactly `SWING_CONTACT` frames later in `_resolve_swing` L1857.
  - dt = pitch_t − t_contact. Negative is early, which pulls the ball.
- **Geometry:** `bat_path.contact_geometry(ball_x, ball_z, aim_x, aim_z, miss_x, miss_z, bats)` finds the nearest point on the barrel capsule and returns `(miss, dx, dz)`, normalised by the assist window.
- **Outcome order:**
  1. miss > `TIP_MISS` or |dt| > tip window → clean whiff.
  2. miss > 1 or |dt| > time window → foul tip. With fewer than 2 strikes, the catcher catches it 4–14% of the time (from `blocking`).
  3. Otherwise the ball is put in play.
- README rules of thumb: the right zone squares it up, the adjacent zone makes weaker contact, and two zones off whiffs.
  - Pitch below your guess means you're over it (grounder). Above means you're under it (fly).
  - Farther from you than your guess goes off the end of the bat, to the opposite field.
  - Early pulls the ball, late goes the other way.
- **Contact quality:** q = clamp(1 − `timing_weight`·(|dt|/win)^1.3 − `zone_weight`·sweet^1.3 + (contact−50)·0.0035 + 0.07·fatigue_k).
- **Exit velocity** = `ev_base` + `ev_range`·q + (power−50)·0.25 + pitch-speed bonus (±3) + power-swing bonus (+7.5) + bonus vs a tired pitcher + N(0,3).
- **Launch angle** = clamp(`launch_base` + dz·`launch_per_ft` (+az·14 directional, +4.5 power) + N(0,6), −25, 72).
- **Spray** = pull·dt/win·`spray_per_window` + dx·`spray_per_ft` (+ax·22 directional) + N(0,5).
- **Mishit fouls:** chance `foul_base` + `foul_mishit`·(1−q) re-sprays the ball foul.
- **Spin:** backspin comes from launch angle and sidespin from spray. Low-spin liners get deterministic knuckle flutter.
- **Power swing** (Y/U, pad Y) multiplies the window by 0.84 and the miss by 1.18.
- **Time window:** `TIME_WINDOW` × difficulty (user only) × platoon (`same_hand_time_multiplier` / `opposite_hand_time_multiplier`). Contact and power splits use the pitcher's throwing hand.
- **Check swing (C):** the umpire appeals based on `eye`.
- **Bunts:**
  - Bunt (B) and drag bunt (V) override EV, launch and spray with the `_CPU["bunt_*"]` keys.
  - A two-strike foul bunt is a strikeout.
  - The infield charges.
- **CPU batter (`_cpu_batter` L1192):**
  - Reads location with gaussian error (`eye_sd` × difficulty × eye).
  - Swing chance is set by count (take 3-0, protect with 2 strikes, chase), power aggression and the hit-and-run/bunt variants, capped at 0.97.
  - Timing error is `time_sd`. Aim = `zone_of(read)`.
  - `_choose_cpu_runner_play` L1243 picks a bunt, hit-and-run or steal once per PA.
- **Quick counts** (setting) start the PA at a weighted 1-1, 2-1, 1-0, 0-1 or 2-0.

### 4.4 Ball physics (`Ball.step` L366)
- **Flight:** explicit Euler at 1/60 with quadratic drag `v -= DRAG·|v|·v·dt` plus gravity. Sidespin curves the ball, backspin adds lift (`spin_curve`, `spin_lift`), and knuckle wobble applies. README: 100 mph at 28° carries about 390 ft.
- **Ground** (z ≤ 0.12): bounce v_z·`BOUNCE`, horizontal ×`BOUNCE_KEEP`.
  - On dirt (within 105 ft of home) both are scaled by `dirt_bounce*`, plus a rare seeded bad hop.
  - Below 4 ft/s it stops bouncing and rolls with `ROLL_FRICTION`.
- **Fence** (|angle| ≤ 45 and d ≥ fence_dist):
  - Above the wall height (+ `wall_top_tolerance`) in the air → `out_of_park` (HR).
  - Above it after landing → ground-rule double.
  - Otherwise it rebounds with `WALL_REBOUND`, setting `wall_event` "top" or "carom".
- **Foul side:** past the pole or side wall it is foul, or a GRD if it was fair past the bag. Below the backstop it caroms.
- **Fair/foul at contact** (`_put_in_play` L2170): it predicts the path. Passing within 0.8 ft of 1B or 3B locks the ball fair; otherwise the landing or exit point decides.
- **Catchable foul flies** (launch ≥ 20°) stay live (`_foul_fly_chase` L2398).
- **HR robbery:** an outfielder near the wall gets one jump (catch height up to 11.5 ft).
- **Helpers:** `predict()` L486 returns the per-frame path list `(t,x,y,z,landed,out)` used by AI, camera and HUD landing markers. `batted_ball()` L478.
- Dead read: `Ball.bounced_wall` is read but never set (sim L2729, main L1341). `Ball.copy()` doesn't copy `foul`.

### 4.5 Fielding
- **Ratings:**
  - speed ×(0.88+range·0.0024), reach ×(0.90+hands·0.002), arm from `arm_strength`;
  - CPU-only difficulty multipliers `{level}_field_speed/reach/reaction`;
  - reaction delays `react_outfield/react_infield/pitcher_follow`.
- **Movement:** `Fielder.run_to` accelerates over `ACCEL`, eases off near the target, and turns with a speed-dependent rate (`TURN_RATE_SLOW/FAST`). `steer` handles user analog input.
- **Assignment** (`_assign_fielders` L2444, `_set_field_assignments` L2500):
  - The primary is whoever reaches a predicted path point (z ≤ 7.5) first; the catcher counts only on bunts.
  - Fly call-off priority is CF > LF/RF > SS/2B > 3B/1B > P > C, logged in `call_offs`.
  - Covers: 1B → P or 1B, 2B → 2B or SS, 3B → SS or 3B, home → C. One spare backs up.
  - Relay: `_line_up_relay` L2552 puts SS behind LF/CF and 2B behind RF, at `RELAY_FRACTION`.
  - Ground balls: `ground_intercept` L3298 picks the earliest reachable point on a 3 s roll with hysteresis. One yield is allowed (`YIELD_MARGIN`); bobbles are recovered.
  - Situational alignments: infield-in, DP depth, pull shift, late no-doubles.
- **Catching (`_field_ball` L3354):**
  - Reach = `f.reach` (×1.75 diving) + air pad (1.35, or 1.95 for the user). Catch height 7.5 ft, or 11.5 jumping. Only the primary may glove it.
  - Fly catch chance = clamp(`catch_base` + (hands−50)·`catch_hands` − edge·`catch_edge` − height·`catch_high`, 0.55, 0.998). An easy drop is an error.
  - Grounder error roll (`if_*`, `of_*`, `bad_hop`, hands) is capped at 0.30 and scaled by `error_frequency` (low 0.5, normal 1.0, high 1.5).
  - CPU dives and jumps: `_cpu_reactive_dive_or_jump` L2784.
- **Throws:**
  - `_decide_throw` L3638 calls `best_play` L3616: the lead runner if the margin is ≥ 0.2 s and fewer than 2 outs, otherwise the sure out.
  - `_throw_to` L3683: throws of 175 ft or more may route via the cutoff (`_cutoff_target` L3236). A fielder near enough carries the ball or takes the bag himself (`_can_take_unassisted`).
  - Flight time `_flight_time` L3250 = THROW_DELAY + d/arm + `LONG_THROW` beyond 150 ft. Hard throws (Shift / RB) are faster with more error.
  - Throw error chance is capped at 0.30. `_throw_error` L3764: out of play awards two bases; otherwise the ball rolls on.
  - The visual arc rise is gT²/8, capped at `THROW_ARC_MAX=30`.
- **Outs at bags** (`_ball_at_base` L3816):
  - A force, or a runner inside the tag window, is out.
  - Slide reach (feet 2.5, head 3.0, hook 4.0 ft) can make an unforced runner safe at 2B, 3B or home.
  - A runner beaten badly → rundown (`_start_rundown` L3955 / `_rundown_step` / `_finish_rundown`).
  - The holder steps on a bag within 2 ft or tags within 2.5 ft (`_holder_outs` L3125).
- **Double plays** are emergent: two outs on one play are classified DP, and the pivot takes `PIVOT` + rand·`PIVOT_SPREAD`. Strings like "6-4-3" come from the fielding chain.
- **Infield fly** applies with fewer than 2 outs, runners on 1B and 2B, an infielder catching, landing within 150 ft and launch ≥ 25°.
- **User fielding:**
  - Input dict `field={move, throw, hard, switch, dive, jump}`.
  - Movement is screen-relative; `_steer_control` gives a landing-spot assist inside 9.5 ft.
  - Throw by direction: right 1B, up 2B, left 3B, down home. Pad B/Y/X/A.
  - Switch (Tab/C) picks by ETA (`_switch_fielder` L3074). Throws can be queued. Control jumps to whoever gets the ball.
  - An idle pad hands control to the CPU after `IDLE_TAKEOVER` (`_idle_takeover` L3900).
  - F4 auto-start: your fielder runs at the ball until you take over.
- **CPU and assisted fielding** share the same logic. `assist_input` L4648 drives `--auto` and the auto-field assist.

### 4.6 Baserunning
- **`Runner` movement:**
  - accelerates at `RUN_ACCEL` to speed·`RUN_TOP_K`; touching a bag multiplies by `ROUND_K`;
  - rounding bows the path outward;
  - `hold_at` stops him halfway; reversing more than 120° resets speed.
- **At contact** (`_send` L2302):
  - 2 outs → everyone runs.
  - Forced on a non-fly → runs.
  - Liner under 18° → freezes.
  - Catchable fly → halfway (`HALFWAY_MAX`) unless a tag-up beats the throw (`TAG_MARGIN`).
  - Otherwise `_should_advance` L3342 decides: runner time + margin < ball-ready time + throw time. Margin = `MARGIN`/`MARGIN_TWO_OUTS` × (1.3 − 0.006·baserunning).
- **During the play:**
  - Runners re-think every 6 frames (`_runners_think` L3199).
  - Passing is an out, and two runners can't share a bag (`_move_people` L2966, `_runner_at_base` L3152).
  - A runner struck by a batted ball is out (interference).
  - After a catch runners must retouch, and a run scored early is revoked (`_caught` L3475).
- **Leads:** `LEAD` is the primary lead; secondary leads and the shuffle are in `_lead_shuffle` L1630.
- **Steals:**
  - User: K, or G for delayed. Lead runner; runners on 1B and 2B together make a double steal. `_command_steal` L2927.
  - Model: `_steal_times` L1373 (lead, jump, sprint vs time to plate, catcher pop time from `catcher_arm`) and `_steal_safe_chance` L1396 (normal CDF).
  - The catcher throw is timed and animated (`_resolve_cpu_steal` L1470, `_complete_steal` L1518). A user catcher gets a 36-frame reaction window.
  - No steals of home. Hit-and-run: `_cpu_runner_pitch` L1302.
- **User control:**
  - K/L (pad X/B) send all runners on or back.
  - Holding a direction picks one runner: down = batter, right = 1st, up = 2nd, left = 3rd.
  - F/H (hold) choose a head-first or hook slide.
  - `_command_runners` L2899 sets `manual=True`. `auto_baserun=False` holds unforced runners.

### 4.7 Game rules and flow
- **Count and outs:** `_strike` L1999, `_ball` L2034 (a walk forces runners), `_hit_by_pitch` L2055, `_foul` L2069 (no strike three on a foul), and dropped third strikes (with the 1B-occupied/2-out exceptions).
- **`AtBat._end` L2117 builds `result`:**
  - fields: `{text, detail, kind, out, bases, runs, outs, after, rbi, count_pa, errors}`;
  - `kind` ∈ K, BB, HBP, HR, 1B, 2B, 3B, OUT, FC, DP, TP, SF, SH, E, CS.
- **Scoring (`_finish_play` L3982):**
  - No runs count if the third out is a force (or the batter before reaching 1B).
  - Otherwise only runs that crossed before the third out count.
  - Hit credit is limited to the base reached at the first throw or error.
- **`HalfInning.next()` L4182** appends a play dict to `log`: inning, pa, teams, batter/pitcher numbers, kind/text/detail, outs, runs, rbi, bases before/after, pitch_count, `pitches`, steals, slides, rundowns, call_offs, errors, contact (ev/la/spray), scorers, ….
- **`Match` (L4238):**
  - Setup: `innings` 3/5/7/9 (default 9); difficulty ROOKIE/PRO/ALL-STAR/LEGEND; `error_frequency`; `fatigue`; `quick_counts`; DH on/off.
  - `end_half` L4589:
    - skips the bottom of the last inning if home leads;
    - a tie goes to extras;
    - walk-off runs are capped (`walkoff_runs`);
    - optional mercy rule: 15 runs before the 7th, 10 runs from the 7th, starting from the bottom of the 5th;
    - optional extra-inning runner on 2B (default off).
  - `Match.events` is a flat list of pitch, play, steal, slide, rundown, call_off, step_off and pickoff dicts.
  - `box_score()` L4642 calls `boxscore.build(self)`.
- **Substitutions:**
  - user moves: `change_pitcher` L4355 (3-batter minimum), `substitute_hitter`, `substitute_runner`, `double_switch` (DH off only), `substitute_fielder`;
  - `bullpen` roles are LONG/MIDDLE/SETUP/CLOSER;
  - CPU manager: `_auto_manage` L4527 and `auto_manage_mid_inning` L4485;
  - substituted players can't re-enter;
  - F6 opens the user manager menu between batters.

### 4.8 Determinism
- Each `AtBat` owns `self.rng = random.Random(seed)`, seeded `half_seed·1009 + pa`, where half_seed = `match.seed·131 + inning·2 + (not top)`.
- The IBB roll uses a separate RNG (`+1709`). The sim never uses the global `random`.
- `plan=[(kind,(x,z),mph)]` scripts pitches for tests.
- Presentation particles are seeded too (`Effects`). The replay recorder never touches sim state.

### 4.9 Camera behaviour (`main.Game._camera()` L1054, using `camera.py`)
- **Mode:** "field" during IN_PLAY/DONE with a live ball or a catcher steal throw; otherwise "bat". Switching modes resets spring velocity and clears the sprite cache.
- **Batting views** (`_bat_camera_pose`, `bat_view` setting):
  - `umpire` (the default per README), `raised` and `tv` come from tuning `camera.bat_view_*`;
  - `catcher`, `center` (pos (0,112,18), look (0,4,3.2)), `high`, and `custom` (`prefs.bat_cam`, edited in Pause → CAMERA OPTIONS → EDIT BATTING CAMERA with WASD/R/F/arrows/Q/E);
  - FOV is scaled by width/1280;
  - rack focus is 1.6 ft during PITCH/CALL, otherwise 60.5;
  - the catcher is hidden in the catcher and umpire views and ghosted (`CATCHER_GHOST`) in raised and custom-behind-plate views.
- **Steal throw-down cam:** lerps to (bx·0.12, −62, 42) looking at the target base, FOV 34.
- **Field view** (`field_view` = high/mid/medium/low/overhead), via `_high_view` L1351:
  - fixed base position per view; `camera.fit()` frames the ball, shadow, landing spot, chasing fielder, holder, runner targets or throw lane;
  - lock labels `LOCK_BALL_TRACK/HOLDER/THROW_LANE/BASE_CONTEST` are for the HUD and telemetry only;
  - instant cut at contact (`_field_camera_cut` calls `park.begin_motion()`);
  - after the cut, critically damped springs: omega 40 for position/look and 26 for FOV, softened to 12/9 while the ball is comfortably inside the frame (`_field_spring_omegas`, RC22.4 "broadcast ease");
  - `_field_camera_hold` holds on a base after a throw is gloved.
  - `field_view="pan"` is the older lerp follow (`PAN_FOLLOW`, `PAN_MOVE`).
- Shake: exit velocity ≥ 95 mph triggers a 7-frame impact shake (`Camera.trigger_impact_shake`), plus the `BigGameFx` offset.

### 4.10 Instant replay (`src/replay.py`)
- `ReplayRecorder`: `SIZE=(320,180)`, `SAMPLE_TICKS=2` (30 fps), `POST_FRAMES=72`.
- `trigger(reason)` takes CONTACT, DIVING PLAY, THROW or SLIDE / TAG. `capture(screen, tick)` is called at the end of `Game.draw`.
- `finish(result)` keeps a clip only for qualifying reason/result pairs (e.g. CONTACT → 2B/3B/HR) with at least 8 frames.
- `take()` hands the clip over, and `states.AtBat` pushes `InstantReplay`, which shows each frame for 2 ticks.
- Gated by the `instant_replay` preference (default False).
- **`capture` returns early for GPU canvases, so replay produces no clips on the GPU path.** It works only in software mode.

### 4.11 Animation (`src/anim.py` + baked clips)
- Clips are baked. `anim` only picks `(pose, frame)` from sim clocks:
  - windup tables come from `S.KICK_FRAMES`/`S.STRIDE_FRAMES`;
  - `PITCH_FLIGHT` is seconds since release;
  - the swing is driven by the delta from `swing_frame`;
  - throw timing comes from `S.THROW_DELAY`;
  - run cycles advance by **distance**, not time.
- **Pose functions:**
  - pitching: `pitcher`, `pitcher_60fps`;
  - batting: `batter_swing(_60fps)`, `batter_load`, `batter_check_swing`, `batter_flinch`, `batter_swing_variant(aim, bats)` (9-lane 60 fps swings);
  - fielding: `fielding`, `breakdown`, `throw`, `catch`, `basket_catch`, `dive`, `jump_catch`, `tag_frame`, `first_base_stretch`, `catcher_throw` (`CATCHER_RELEASE=0.62`), `split_step`;
  - runners and umpires: `slide`, `ump_call`.
- **Transitions:**
  - `TRANSITIONS` maps (from pose/frame) → (to pose/frame) to a baked bridge pose and drawing count. `TR_HOLD=2` ticks per drawing.
  - `Animator.show(who, pose, frame, now, stride)` plays bridges when a clip changes; `GAP=10` undrawn frames resets the player.
  - `Animator.turn` eases through the 16 facings one step every 2 ticks (every tick when pivoting).

---

## 5. Data files and schemas

### 5.1 `data/teams.json` (about 2.2 MB, read by `rosters.py`)
- Top level: `{schema: 2, source: "FPSBaseball league_rosters.csv (ACTIVE_26)", default_matchup: {away: "NYY", home: "BOS"}, teams: {ABBR: team}}`.
- **30 teams**: AL/NL × East/Central/West, 5 each. 780 players in total.
- **Team:**
  - identity: `abbrev, name, city, league, division, logo ("assets/logos/NYY.gif"), colors [[r,g,b],[r,g,b]]`;
  - lineup: `fielding {P,C,1B,...: number}`, `lineup [9 numbers]`;
  - `pitcher {number, velo, control, movement, stamina, pitches}` (the starter);
  - `players [26]`.
- **Player:** `number, name, surname, position, bats, throws (L/R), skin (0–3), hair [3], height (66–82 in), speed (ft/s float, ~23.5–26.5), ratings {...}, rookie_eligible (bool)`.
  - Pitchers add `role` (SP/RP/CL) and `pitcher {velo (mph offset), control, movement, stamina, pitches: {KIND: share}}`.
- **Ratings** run 20–80:
  - hitters (`HITTER_RATINGS`): contact_l, contact_r, power_l, power_r, eye, speed, baserunning, bunting, range, hands, arm_strength, arm_accuracy, blocking, catcher_arm;
  - pitchers (`PITCHER_RATINGS`): velocity, control, movement, stamina, range, hands, arm_strength, arm_accuracy.
  - `pitcher_for` derives `pickoff` (defaults to control) and `pitch_ratings` (mastery from usage shares) when they are absent.
- **Validation** (`rosters._validate`) requires 26 unique numbers, a 9-position fielding map, a 9-man lineup, a starter matching fielding P, and ratings in range.
- **Produced by** `tools/import_fps_rosters.py` from an external roster set. That set lives outside this repo and isn't needed at runtime. The current importer also writes `pickoff` and a pitcher `batting` block, which the committed pack lacks (UNCERTAIN: probably an older importer run).

### 5.2 `data/uniforms.json`
- Top level: `{schema: 1, description, clubs: {ABBR (30): {headgear, home, away, alternate, throwback?}}}`.
- `headgear`: `crown, bill, helmet, mark_mode, mark_text, mark_font, mark_color, mark_outline`.
- **Kit:**
  - colours: `label, jersey, pants, sock, belt, undershirt, placket_piping, cuff_color, pant_piping_color`;
  - `pinstripes {color, spacing, width}`;
  - front: `chest {mode, text, font, arch, fill, outline}`, `front_number {enabled, color, outline}`;
  - back: `back {surname, number_color, number_outline}`;
  - an optional headgear override.

### 5.3 `data/tuning.json` (bundled, read-only; `tuning.section(name)`)
- `_about`, plus sections whose entries are all `{"value": ..., "why": "..."}`. `tests/test_tuning.py` enforces that every entry has a value and a reason.
- Section sizes: physics 17, batting 22, pitching 27, cpu_batting 62, difficulty 32, fielding 40, errors 9, stealing 17, running 17, flow 6, camera 33, franchise 3.
- `difficulty` keys are `{rookie|pro|all_star|legend}_{hitting_window, field_speed, field_reach, field_reaction, pitch, pitch_mix_skill, eye, timing}`.
- `camera` covers home pos/look, fov, `bat_view_umpire|raised|tv` ({pos, look, fov}), `field_*_pos/_fov` per view, field margins, ease and lock ticks.
- `franchise`: `injury_rate 0.0078`, `il_min_days 10`, `pitcher_injury_per_pitch 0.012`.
- Key-by-key sim usage is in §4. CLAUDE.md asks that feel numbers be named constants or tuning entries, each with a reason.

### 5.4 Stadium visual spec (`render/stadium_specs.py`, code not JSON)
- Per park, 23 keys:
  - wall: `display_name, wall_color, wall_cap, wall_sections [((a0,a1), {color, style, cap})]`;
  - batter's eye: `eye_angles, eye_height, eye_color, eye_style`;
  - stands and board: `stand_open_angles, board (x0,x1,y,z0,z1 ft), board_style, board_title, board_accent`;
  - surroundings: `skyline, roof_style, light_pole_color`;
  - field colours: `mow_pattern (checker|diagonal|vertical|turf_stripes|braves_checker), turf_rgb, turf_foul_rgb, clay_rgb, track_rgb`;
  - extras: `landmarks [handler names], hr_celebration`.
- Gameplay geometry (fence and wall) stays in `sim.PARKS`. Visuals derive the wall contour from it.

### 5.5 User files (via `paths.user_file`: `<repo>/data/` from source, `%LOCALAPPDATA%\FrontPageSportsBaseballPro\` when frozen)
| File | Schema |
|---|---|
| `settings.json` | 17 flat keys: `volume` (0–100); `resolution` [w,h] ∈ 1280×720 / 1600×900 / 1920×1080 / 2560×1440; `fullscreen`; `quality` (high/medium/low); `field_view` (high/mid/medium/low/overhead/pan); `bat_view` (umpire/raised/tv/catcher/center/high/custom); `auto_field`, `auto_throw`, `auto_baserun`, `hitting_assist`, `field_assist`, `instant_replay`, `quick_counts` (bools); `bat_cam` (null or {pos[3], look[3], fov 10–100}); `hit_mode` (cursor/directional); `pitch_speed` (readable/normal/fast, giving a batting scale of 0.80/0.90/1.00); `jersey_names` (authentic/always). The `DEFAULTS` pitch_speed is "readable", but the shipped file says "normal". |
| `controls.json` | `{_about, keyboard: {action: [pygame key names]}, pad: {action: [SDL button ints]}, stick_radial_deadzone: 0.15}`. Copied from the bundled default on first run and merged with defaults on load. |
| `saves/season.json.gz` | Legacy single season slot. `saves/seasons/<uuid4hex>.json.gz` holds the multi-slot saves. |
| `saves/franchise.json.gz` | Legacy franchise slot. `saves/franchises/<uuid>.json.gz` holds the multi-slot saves. |
| `exports/league.json` | `{"format":"fpsbb-league","version":1,"year","clubs":{TEAM:{name,city,colors,players:[uid,number,name,position,bats,throws,age,height,ratings,salary,contract_years]}}}`, for franchise export/import. |
| `cache/field_{plate,infield,park,world}_<hash>.png` | Painted-ground texture cache (`field_texture`). Safe to delete. |

- Save mechanics: saves are gzip-compressed compact JSON, written atomically (`.tmp`, then the previous save rotated to `.bak`). `read_save` falls back to the `.bak` on corruption. Legacy uncompressed JSON still loads.
- `data/rookie_eligibility.json`: `{schema: 1, basis, players: {TEAM: [names]}}`, a seed pool read only by the importer.

### 5.6 Controls (defaults from `data/controls.json`)
| Context | Keyboard | Pad (Xbox layout: 0 A, 1 B, 2 X, 3 Y, 4 LB, 5 RB, 6 Back, 7 Start, 8/9 stick clicks) |
|---|---|---|
| Swing / power / bunt / drag / check | Space or J / Y or U / B / V / C | A / Y / LB / RB / B |
| Zone aim, fielder move, menus | arrows + WASD | D-pad / left stick |
| Confirm / back / pause | Enter or Space / Esc or Backspace / Esc or P | A / B / Start |
| Runners on / back; slides | K or X / L or Z; F head-first, H hook | X / B; L3 / R3 |
| Delayed steal | G | – |
| Pitch 1–4; pickoff; step off | J/K/L/I or 1–4; O + direction; Q | A/X/Y/B |
| Throw | Space + direction; Shift for a hard throw | B 1B, Y 2B, X 3B, A home; RB hard |
| Dive / jump / switch fielder | E / R / Tab or C | R3 / LB / L3 |
| Toggles | F1 zone, F2 art bank, F3 debug, F4 auto-field, F5 time of day, F6 manager, M sound, F11 fullscreen | Back = zone |

- Many bindings are shared on purpose across contexts. Rebinding happens in Settings → KeyBindings (`Controls.set_key`).
- README has a slightly different pad table (e.g. dive "right-stick click / LB"). The JSON is authoritative.

---

## 6. Season, franchise, box score

### 6.1 Box score (`src/boxscore.py`)
- `build(match)` reads `match.log`, and `match.half.log` mid-game for live HUD lines. It returns `{line, teams, batting, pitching, fielding}`.
  - Batting: PA, AB, R, H, 2B, 3B, HR, RBI, BB, HBP, K, SB, CS.
  - Pitching: outs, IP, H, R, ER, BB, HBP, K, WP, P.
  - Fielding: E, PB.
- **Earned runs** use a counterfactual out count. Runners who reached on an error stay unearned through the inning.
- Other functions:
  - `compact_events` returns `[inning, "T"/"B", batter, pitcher, kind, runs, outs, rbi]` rows, stored in season results;
  - `decisions` gives W/L/SV;
  - `player_of_game` and `key_plays` feed the recap.
- `states.Final` shows the box score and, for season or franchise games, records it with a `uid_map`.

### 6.2 Season (`src/season.py`, `SCHEMA=1`, independent of `sim.py`)
- **`new_season`** fields: `schema, name, teams, user_team, games_per_team, playoff_teams, playoff_best_of, innings (3/5/7/9), start ("2027-04-01"), seed, schedule, results, created`.
  - Optional keys: `workload`, `playoffs`, `playoff_results`, `il_stints`.
- **League size and length:** README/STATUS say a 2–30 club league and a 30-, 60- or 162-game schedule. The code accepts 1–162 games per team and an even number of clubs.
- **`make_schedule` L87:**
  - deterministic and seeded;
  - MLB-style pair weights (`SCHEDULE_WEIGHTS` division 52 / league 64 / interleague 46);
  - series of 2, 3 or 4 games (15/65/20%), built by greedy perfect matching;
  - 30% off-day chance after a series; balanced home/away.
  - `_round_robin` L37 looks unused.
- **Game records:** `{id, day, date, series_id, series_game, series_length, away, home, status, away_runs, home_runs}`.
- **Pitching staff:**
  - workload: starters need 4 days' rest; reliever limits are 30 pitches yesterday, 55 over 3 days, or back-to-back days;
  - `starter_for_game` L323 rotates five starters, with spot starts or a short-rest penalty when needed;
  - `default_bullpen_roles` assigns the roles.
- **Quick sim (`quick_sim_result` L556):**
  - seeded plate-appearance Monte Carlo from batter splits (`contact_l/r`, `power_l/r`, `eye`) vs pitcher `movement` and `control`, plus fatigue and a home bonus;
  - also models steals, errors (0.027), DP (0.25), sac flies and advancement;
  - pitch-count hooks (`STARTER_PITCH_LIMIT 92` ± 0.8 per stamina point), role-based relievers (`choose_reliever`), extras until the tie breaks, and W/L/SV/HLD/BS from `_decide`.
  - Calibrated against the play engine (`tools/season_balance_probe.py`).
- **Results:** `record_result` L416 stores `{away, home, source: quick|played, innings, innings_played, batting, pitching, player_uids, fielding?, decisions?, events?}`.
- **Stats and standings:**
  - `player_totals` L931 aggregates by uid, or (team, number), and keeps regular season and postseason separate;
  - `leaders` covers AVG, HR, RBI, K, ERA, SV, with qualification of 3.1 PA or 3 outs per team game scaled by innings/9;
  - `awards` gives MVP, Cy Young and Rookie of the Year per league;
  - `standings` L486 tracks W, L, RS, RA, streak, GB and RD; tiebreak is pct → head-to-head → RD → name.
- **Playoffs:**
  - fields of `(2,4,6,8,12)`; 12 for 24+ clubs, otherwise 4;
  - league-split seeding with division winners first, byes and reseeding;
  - the 12-team format uses series lengths 3/5/7/7; otherwise best-of-3/5/7; the final is the "WORLD SERIES";
  - playoff games are quick-simmed unless played. `HOME_PARKS` maps clubs to `sim.PARKS` keys.

### 6.3 Franchise (`src/franchise.py`, `SCHEMA=7`, migrations 1→7 in `_migrate` L191)
- **Franchise dict:** `schema, name, user_team, year, seed, games_per_team, playoff_teams, playoff_best_of, clubs, history, free_agents, transactions, retired_players, offseason, salary_cap, injury_date, injury_log, career_people, season (a full season dict)`.
  - Optional keys: `trade_offers, last_trade_window, hall_of_fame, offseason_log, replacement_count`.
- **Club:** `identity, identity_history, players {num: person}, active, minors, il, retired, injuries, lineups {"L":[9],"R":[9]}, depth_chart, rotation [≤5], bullpen_roles, budget`.
  - Each club gets 10 generated prospects. uids look like `TEAM:num` or `TEAM:PROSPECT:n`.
- **Roster rules:** 26 active and 40 total; active must keep at least 20 players, including 9 hitters and 1 pitcher.
  - Moves: `option_player`, `call_up`, `waive_player`, `claim_free_agent`, `reinstate`.
  - User edits: lineups (vs LHP and RHP), depth chart, rotation, bullpen roles.
  - `_value` is the overall rating: the mean of 12 ratings.
- **Games:** `sim_game` L481 runs `install_overrides` (points `rosters` at franchise players), then `season.quick_sim_result(game_plan)`, then `record_result`, then `after_game`.
- **Injuries (`after_game` L915):**
  - per-player risk `injury_rate`, scaled for pitchers by pitches thrown and ×0.3 for bench players;
  - 10 days or more goes to the IL, shorter is day-to-day;
  - at most one injury per side per game.
- **Trades:**
  - 1-for-1, pitcher for pitcher or hitter for hitter;
  - deadline at 62% of the schedule, and open in the offseason;
  - `trade_value` counts years of control minus half the salary, weighted by need;
  - a CPU club accepts when its gain is at least max($2M, 12%);
  - the CPU trade market runs every 14 days and can send the user up to 3 offers.
- **Economy:**
  - league minimum $0.74M, star salary $34M;
  - status PRE-ARB under 3 years, ARB 3–5 years (paid 40/60/80% of market), FA at 6+;
  - budget is payroll ×1.15, clamped to $70–260M;
  - user actions: `re_sign_player`, `release_expiring`, `tender_arbitration`.
- **Development and aging (`_develop` L1109):**
  - players up to 28 close a share of the gap to `potential`; decline starts at 32;
  - growth is scaled by usage, and ratings stay within 20–80;
  - retirement chance runs from 5% at 35 to 100% at 41+.
- **Draft:**
  - `make_draft_class` builds about 2.5× the club count, with `scout_potential` ±6 error;
  - two-round snake draft, worst record first;
  - `_cpu_pick` and `simulate_to_user_pick`.
- **Free agency:**
  - CPU bids by need (up to 3 signings per club, within budget);
  - user signings in the offseason only;
  - the pool ages, and unsigned players 35+ retire.
- **Offseason flow:**
  1. `prepare_offseason` L1536: archive the season, develop, retire, handle contracts, HOF vote, draft class.
  2. `resolve_offseason` L2095.
  3. `advance_season` L2131: year +1, new season starting `{year}-04-01`.
- **History:**
  - `archive_season` keeps a slim copy;
  - also `hall_of_fame_vote`, `record_book` and `history_records`.
- **Editors and exchange:** `edit_team` (name, city, 2 colours) and `edit_player` (name, position, ratings). JSON league export/import is matched by uid.

### 6.4 Season/franchise UI
- `states.SeasonHub` has the tabs HOME, SCHEDULE, STANDINGS, STATS and MANAGEMENT. From it you can create a season; play the next game (`_play` L1825 sets `game.season_game` and the home park); sim one game, a date or the whole season (with progress and cancel); and view leaders, logs, awards and the bracket.
- `FranchiseHub` extends it with the manager, history, offseason and import/export.
- Drawing lives in `render/franchise_ui.py`, which draws against a 1080p studio layout:
  - saves and the hub: `draw_career_save_picker`, `draw_season_hub` (plus `_draw_hub_*`: setup, simming, home dashboard, standings, schedule, leaders, player log, awards, bracket);
  - management: `draw_franchise_manager`, `draw_player_card` (20–80 bars, OVR, scouted potential, editing), `draw_player_picker`;
  - history and offseason: `draw_franchise_history` (season records, career leaders, award history, club history, record book, Hall of Fame), `draw_offseason_manager`.

---

## 7. Rendering

### 7.1 Player sprite pipeline: what actually runs
- **The shipped sprites are `"model": "v5_human"` Format 2 bakes.** They are Blender 5.2 + MPFB (CC0 MakeHuman base) + Cycles renders made by `tools/bake_human_sprites.py` and `tools/blender/*`.
  - `pose_retarget.py` maps `poses_baseball` joints onto the 53-bone MPFB rig, keeping the `SWING_CONTACT=6` and `PITCH_RELEASE=8` hooks.
  - How the bakes were promoted into `assets/sprites/` is UNCERTAIN.
- **The older Python baker** `tools/bake_sprites.py` (`--model v1|v2|v3|v4`; v4/model4 is the documented default) renders with figure3d/model2/3/4. CLAUDE.md still names it as *the* sprite source; treat it as the procedural-model path.
- **Runtime:** `figures_bb.Figures` → `render.figures.FigureBank` → `render.figpack` strips. model2/3/4 and figure3d are never used to draw at runtime.

| Bank (`assets/sprites/<name>/layers/`) | Use |
|---|---|
| `baseball` | Main field set: 150 px tall, elev 10°, cell 248×201, foot (124,185), 434 poses, 16 yaws (~277 MB). |
| `baseball_closeup` | Behind-plate close-ups (batter, catcher, pitcher, ump): **420 px**, elev 8°, cell 589×589, foot (294,544), 19 poses. Used when the sprite is ≥ `CLOSEUP_MIN_PX=170`. CLAUDE.md's "300 px" is stale. |
| `baseball_batter_stances` | 8 stance poses. |
| `baseball_swing{,_high,_low,_in,_out}_60{,_L}` | 60 fps 9-lane swing strips (one big strip each). Dropped to the main bank below 170 px. |
| `baseball_swings_in_out`, `_high_low`, `_in_out_high`, `_in_out_low` | Swing-lane clips including `tr_*` transitions. |
| `baseball_hero/*.npz` | Menu hero renders (keys `rect, mat, shade, spec, du, dv, alpha, pat`), loaded by `ui_kit.load_hero_render`. |
| `assets/sprites_v1/` | Legacy Format 1 atlases (`figures_mat/shade/spec/decal.png`, 13 materials). Selectable via `FPSBB_SPRITES`. |

- **Format 2 `figures.json`:**
  - keys: `model, materials (18 names), mat_step, shade_max, yaws=16, set, cell, foot, height, elev, format=2, planes, poses, pack`;
  - `pack[name] = {file: "poses/<name>.png", band_h, cells: [frame][yaw] = [x,y,w,h,fx,fy]}`;
  - each strip PNG is 8-bit grey, 2048 wide, with stacked plane bands (`mat, shade, spec, du, dv, alpha[, pat]`).
- **Format 1 (legacy):** atlases plus `poses: {name: [rows]}`, with material in red = id·20+10. Cut at runtime into a `figures.cells` zlib cache (gitignored). Delete that cache after re-baking Format 1 atlases.
- **Facings:** 16 yaws. `Camera.yaw_index(at, facing)`: 0 = back to the camera, counting toward the camera's left. Left-handed batters and pitchers are separate `_L` poses, not runtime flips.
- **Colouring per team (`FigureBank._colored`):**
  1. Material id → kit colour (`rosters.uniform_palette` → `uniforms.uniform_kit`).
  2. Baked shade → **RC23 "modern" lighting LUT**: linear light, warm key, cool sky fill, soft shoulder, skin warmth, per-material gloss (matte cloth, glossy helmet).
  3. Pinstripe `pat` plane.
  4. Decals sampled from `jersey_art` sheets via the baked (du, dv). Chest decals show when cos(yaw) < 0.35, back decals when > −0.35. Lettering is Barlow Condensed with coverage blending; light jerseys are lettered in the club colour.
  5. 3×3 tent-feathered silhouette and a 19%/1 px contact edge (the old 80%/2 px cartoon outline is gone).
- **Budget and drawing:**
  - LRU of 3000 coloured frames; at most 4.5 ms of new colouring per frame, after which a player keeps his last image;
  - the async decode thread pauses during PITCH and IN_PLAY;
  - on GPU, a coloured frame is uploaded once (`gfx.static`) and drawn hardware-scaled, with `TIME_TINT` for dusk and night;
  - on software, smoothscale plus optional unsharp and rim per quality.
- **Not wired in:** `figures_streamer.py`, `sprite_lighting.py` and the `.frag` shader (G-buffer normal/spec lighting experiments; tools and tests only).
- **Re-baking (from README/CLAUDE.md):**
  - `.venv\Scripts\python tools\bake_sprites.py [baseball|closeup] [--elev N] [--poses pitch,swing]`;
  - new poses go in `poses_baseball.py` as joint angles; re-bake and every facing follows.

### 7.2 Parks
- **`Park` (src/park.py) per frame:**
  1. Static layer cached by `cam.key`, or reused under `CACHE_DRIFT_PX=0.5` of drift. While the camera moves it renders at reduced scale (`park_moving_scale`, 0.5 on GPU) and repaints at full resolution when the camera settles.
  2. Crowd: GPU crowd quads and foul poles, or per-fan dots in software.
  3. Landmarks, scoreboard and video board.
  4. Dusk/night tower glows.
- **Pieces:**
  - ground: `field_texture.ParkGround` (painted, ray-cast, mip-cached PNGs) or flat polygons (`FPSBB_FIELD=flat`);
  - projection: `park_projector.StaticParkProjection` batches stands and details;
  - stands: `crowd_tex` panorama and tier tiles;
  - sky: `backdrop.Backdrop` plus `skylines`;
  - per-park look: `stadium_specs` plus the landmark modules (30 MLB parks have bespoke landmarks and HR celebrations);
  - grading: `lighting.apply_grade` on the static cache, `draw_tower_glows` live.
- **Video board:** line score with club chips, R/H/E, batter/pitcher, B/S/O lamps, pitch speed and type.
- **Time of day:** day, dusk and night (F5 cycles). The crowd is reactive (energy rises with two strikes, runners in scoring position and big plays).
- **Projection math** (`camera.py`):
  - basis: fwd = norm(look−pos), right = norm(fwd×Z), up = right×fwd, f = (w/2)/tan(fov/2);
  - screen: sx = w/2 + f·x/z, sy = h/2 − f·y/z;
  - clip at z < 2 ft. The camera never rolls, which the ground ray-cast relies on.

### 7.3 Uniforms and jerseys
- `uniforms.get_uniform(team, side, style)` resolves a `UniformSpec` from `data/uniforms.json`:
  - every material colour;
  - chest mode/text/font/arch;
  - number rules and pinstripes;
  - cap mark and logo path.
- Exhibition setup lets each club wear classic home/road or a club-colour (alternate) jersey.
- `jersey_art` builds front, back and headgear decal sheets, and `logo_prep` cleans the logo GIFs.
- Jersey fonts (`fonts.jersey_font`) map styles to OFL faces: script, block, serif, old English, slab, condensed.
- `jersey_names` setting: authentic vs always show surnames.

### 7.4 HUD and menus
- **In game:** `hud.BroadcastHud` provides the scorebug with mini diamond, the bottom-right batter/pitcher matchup panel, the strike-zone overlay (F1) with the pitch break trail and crossing marker (red = strike, blue = ball), the two-stage pitch meter, the lower-third batter intro, result cards, the control bar with pad glyphs and the fly-ball landing spotlight.
- **Composed in `main._hud()`:** a field map with your fielder in gold and a red X at the landing spot, and a job panel (from `AtBat.field_jobs()`).
- **Menus:** `ui_kit` / `menu_theme` give a 1080p studio look over the live park. Fonts are Barlow Condensed for the broadcast UI and Press Start 2P only for LED boards.

### 7.5 Effects and sound
- `render.effects.Effects`: contact shockwaves, dust, mitt pop, breath, trails. These are depth-sorted particles.
- `render.fx.BigGameFx`: sprays, flashbulbs, fireworks, confetti, shake.
- `render.baseball_sprite`: the spinning seamed ball.
- `main.Sound`: `assets/sounds/*.wav` (catch, cheer, crowd, fanfare, groan, hit, kick, ooh, swish, throw; synthesized) plus a generated square-wave menu theme. Crowd mix swells with game situation. M mutes.

### 7.6 Quality presets (`render/quality.py`)
| Key | high | medium | low |
|---|---|---|---|
| fx / breath / night_shadows | ✔/✔/✔ | ✔/–/– | –/–/– |
| rim_lighting / unsharp | ✔/✔ | ✔/– | –/– |
| field_texture | ✔ | ✔ | ✔ |
| park_moving_scale | 0.38 | 0.30 | 0.24 |
| static_cache_scale | 1.0 | 0.85 | 0.70 |
| crowd_density | 1.0 | 0.65 | 0.35 |
| sprite_max_scale | 1.0 | 1.0 | 0.75 |

Performance target (CLAUDE.md): 60 fps at 1280×720. Measured on 2026-11-23 after RC22: field-camera median 9.9 ms, p90 14.7 ms, 4% of frames over 16.7 ms.

---

## 8. Tests and tooling

### 8.1 Test areas (51 files under `tests/`)
- **Sim and rules (no pygame):**
  - `test_sim` (76: at-bat rules and ball physics), `test_bases` (23: runners, forces and tags, runs), `test_zone_swing`;
  - `test_rc_gameplay` (64), `test_rc13_cpu_swing`, `test_rc14_ground_routes`;
  - `test_tuning`, `test_fixedstep`, `test_camera`, `test_bat_camera`.
- **Defense:** `test_defense` (59), `test_fielding_logic`, `test_fielding_anim`, `test_fielding_camera_lock`, `test_fielding_overhaul`, `test_catcher_throw_steal`, `test_rc12_throw_visibility`, `test_rc15_fielding_anims`.
- **Flow and modes:**
  - `test_flow` (30: states and input), `test_full_game` (a deterministic 9-inning CPU game), `test_inning_break`, `test_boxscore`, `test_replay`;
  - `test_season_lengths`, `test_franchise` (52), `test_rosters` (17).
- **Sprites and animation:** `test_anim` (32), `test_anim_timing`, `test_sprites`, `test_sprite_sharpen`, `test_figpack_v5`, `test_helmet_silhouette`, `test_rc5_customization_and_broadcast`, `test_jerseys`, `test_modern_players`, `test_swing_completes`.
- **Render and park:** `test_field_texture`, `test_gbuffer_pipeline`, `test_gpu_phase3`, `test_park`, `test_park_phase4`, `test_shadow_projection`, `test_all_mlb_stadiums`, `test_nl_east_stadiums`.
- **UI:** `test_presentation` (25), `test_hud_fx_phase5`, `test_ui_kit_phase6`, `test_rc7_controls`, `test_rc7_presentation`, `test_playtest_feel`, `test_playtest_round2`.
- **Conventions:**
  - Rules and physics get unit tests.
  - Tests build `sim.AtBat` directly with a scripted `plan` and seeds (helpers `at_bat`, `play`, `perfect` live in test_bases/test_sim).
  - Rendering tests run on the dummy SDL driver.
  - Feel is checked by hand and with screenshots.

### 8.2 `tools/` by purpose
- **Lookdev and review captures** (headless PNGs plus manifests, usually into `docs/art/...` or `out/`):
  - `beauty_shots.py <out_dir> [--park] [--park-projector reference|numpy|numpy_lod] [--time] [--baseline dir]`: fixed matchup, dive, slide and field shots, with SHA-256 and MAE baseline checks;
  - `capture_graphics_baseline.py`, `batter_review.py`, `closeup_player_review.py`, `review_player_upgrade.py`;
  - `compare_anatomical_model.py`, `render_nextgen_preview.py`, `model_preview.py`;
  - `player_turntable.py` (16-facing uniform turntable), `compose_head_turn_preview.py`;
  - `lighting_preview.py`, `clip_reviewer.py` (interactive);
  - `fielding_clip_sheet.py`, `fielding_review.py`, `gameplay_motion_pitching_review.py`, `throw_trace.py`;
  - `nl_central_stadium_review.py`, `nl_east_stadium_review.py`, `remaining_mlb_stadium_review.py`;
  - `rc1_verification.py`: the RC1 gate (3 CPU games, frame-time budget, no fallback sprites, captures to `out/rc1/`);
  - M8 lookdev: `m8_facing_lookdev`, `m8_representation_lookdev`, `m8_gameplay_representation_lookdev`, `m8_transition_sheet`, `m8_gameplay_motion_review`, `m8_remaining_captures`, `m8_refresh_night_captures`, `m8_park_occlusion`, `m8_replay_review`, `m8_menu_review`, `m8_transaction_walkthrough`.
- **Profiling:** `m8_runtime_profile`, `m8_display_profile`, `m8_night_profile`, `m8_profile_park`, `m8_park_rebuild_profile`, `m8_lamp_pool_profile`, `m8_runtime_ab` (park projector A/B), `m8_polygon_player` (feasibility probe, not wired in).
- **Inventory and smoke:** `m8_inventory`, `m8_asset_inventory`, `m8_animation_coverage` (finds unbridged clip edges), `m8_controller_smoke`.
- **Sprite baking:**
  - `bake_sprites.py`: the procedural baker, v1–v4, numpy;
  - `bake_human_sprites.py`: Blender/MPFB/Cycles v5, with a `lookdev` mode;
  - `patch_closeup_batter.py`, `extract_hero_swing.py`, `export_batter_matchup_sheets.py`;
  - `export_art_kit.py`: art kit zip plus `docs/art_kit_brief.md`.
- **Blender pipeline (`tools/blender/`):**
  - `mh_athlete.py` (CC0 MPFB mesh and rig data, no GPL code), `garments.py` (uniform, folds, gear), `pose_retarget.py`, `render_human.py`;
  - run as `blender --background --factory-startup --python tools/blender/render_human.py -- job.json`;
  - working output goes to `build/human_v5/`.
- **Roster import:** `import_fps_rosters.py` builds `data/teams.json` plus `assets/logos/` from an external roster set.
- **Balance probes:**
  - `probe.py [games] [first_seed]`: CPU-vs-CPU AVG, OBP, SLG, K%, BB%, HR/FB, GB/FB, BABIP and R/G vs MLB targets;
  - `season_balance_probe.py`: quick-sim vs the play engine, paired by seed;
  - `season_runtime_review.py`: M5 end-to-end check.
- **Release:** `build_release.ps1`, `fpsbb_release.spec`, `build_icon.py`, `install.cmd`, `install.ps1`, `uninstall.ps1`, `m8_release_smoke.ps1` (see §1.5).

### 8.3 Top-level trackers and docs
- `backlog.html`: styled viewer of the RC backlog (embedded base64 markdown; probably `docs/BACKLOG.md`).
- `fielding_gameplay_rc_tracker.html`: Fielding Gameplay RC tracker (RC2–RC8 plus later RC entries, probe metrics).
- `fielding_overhaul_tracker.html`: Fielding mode, locked camera and defensive overhaul, RC1–RC5.
- `graphics_overhaul_tracker.html`: "64-Bit Batter & Pitcher Visual Overhaul", RC1–RC5 (silhouette, G-buffer, 60 fps motion, lighting, customization).
- `anatomical_model_comparison.html`: model v4 side-by-side comparison sheet.
- `docs/` contents:
  - plans: `BACKLOG.md` (AAA RCs plus a "modern, not retro" style directive), the `GRAPHICS_ANIMATION_OVERHAUL_PLAN` and the dated RC plans (`rules_ai_hud_rc_plan_2026-11-16.md`: RC16–RC22; `camera_players_modern_plan_2026-11-23.md`: RC22/RC23, done);
  - six divisional stadium plans and review notes;
  - `CODEX_PROMPT.md` / `GEMINI_PROMPT.md`: prompts for other agents to implement one RC;
  - `art_kit_brief.md`;
  - `docs/art/`: `STYLE_GUIDE.md`, M8 docs and many capture folders.
- `PLAN.md` holds epics E1–E25 and milestones M1–M8. `STATUS.md` was last dated 2026-10-10 (RC1 sign-off).

### 8.4 Generated or ignorable folders
| Path | What it is |
|---|---|
| `.venv/`, `.m3qa/` | Python venvs. |
| `__pycache__/` | Bytecode. |
| `build/` | `human_v5/` (Blender pipeline output) and `sprites_v4_backup/`. |
| `out/` | Tool screenshots (`rc1/`, `art_kit/`, `nextgen/`, `option_a/`, `shot_*.png`). Gitignored. |
| `release/` | PyInstaller outputs: portable/, installer_stage/, zips and Setup exes for 1.0.0, 1.0.1 and 1.1.0, plus about 22 dated sub-builds (to 1.1.8, 2026-11-25) and `rc1_gate_test/`. Gitignored. The latest portable zip is about 1.1 GB. |
| `release_*_2026-10-07/` (5 dirs) | Older release outputs (1.0.5–1.0.9), not gitignored. Two never finished their IExpress step. |
| `--out/`, `--park-projector/`, `--time/` | **Accidental:** `tools/beauty_shots.py` takes its output folder from `sys.argv[1]` with no argparse, so running `beauty_shots.py --out X` creates a folder literally named `--out`. Each holds matchup/dive/slide/field PNGs plus a `gameplay_beauty_shots` manifest. Gitignored; safe to delete. |
| `.claude/worktrees/` | Stale locked agent git worktrees (full repo copies). |
| `data/cache/` | Field texture cache. |

---

## 9. Contributor rules and gotchas
- **Priorities** (CLAUDE.md): on-field graphics and gameplay come first. Work in playable vertical slices and track by PLAN IDs (e.g. "E6 / F6.3"). The season and franchise layers already exist (M5 and M6 signed off).
- **Original assets only:** our own model and poses, synthesized sounds, OFL fonts, nothing from other games. Real MLB club, player and park names are allowed by decision; users can edit them locally.
- **`src/sim.py` stays pygame-free, fixed-step at 60 Hz and deterministic by seed.** Rules and physics get unit tests.
- **Feel numbers** are named constants or `data/tuning.json` entries with a `why`. The tuning test enforces the reason.
- **Sprites** come from the bake tools only. New poses go in `src/render/poses_baseball.py`; re-bake, and every facing follows.
  - Delete any `figures.cells` cache after re-baking Format 1 atlases.
  - Adding a clip that changes from another needs a bridge in `anim.TRANSITIONS` (`m8_animation_coverage.py` finds missing bridges).
- **Check visually:** render headless shots (`--shots ... --auto`) and look at them before calling graphics work done.
- **Performance:** 60 fps at 1280×720. The park is cached while the camera is still, off-screen polygons are culled, and new sprite colouring is rationed per frame.
- **Style directive** (BACKLOG.md, superseding "retro-3D" wording): when in doubt, choose modern broadcast-style presentation over a faithful early-90s look.
- **Don't rewrite working systems for style.** Update README, PLAN and STATUS as features land. The quality gate for each RC: tests green, headless shot sequence, frame-time probe, look at the screenshots.
- **Gotchas:**
  - `Machine.draw` draws only the top state, so overlays must draw `self.below`.
  - On the GPU path, menus draw into a 1080p `ui_surface` while the live game draws onto the Canvas. Use `render/gfx.py` helpers, not raw `pygame.draw`, so both paths work.
  - `tuning.json` is bundled and read-only; user-writable files go through `paths.user_file`.
  - The game always draws at a 1920×1080 logical size on GPU. Software uses the window size, and the FOV scales with width/1280.
  - Instant replay is software-path only.
  - `FigureBank.get()` would NameError (`size_step` is undefined).
  - `Ball.bounced_wall` is never set.
  - `sim.PARKS` (gameplay) and `stadium_specs` (visuals) must agree on the park key.
  - Quick-sim doesn't run `sim.py`, so rule changes there don't affect simulated season stats. Re-run `season_balance_probe.py` if play-engine rates move.
  - One test currently fails (`test_zone_swing ... next_zone_still_makes_weaker_contact`).
  - Deferred (BACKLOG): RC3.5 catch-tuning re-balance; specular/normal-mapped sprite lighting.
  - Parking lot: 2-player, practice/HR derby, more audio, replay highlights.
- **Open plan items:** `rules_ai_hud_rc_plan_2026-11-16.md` lists RC16–RC21 (rules, throw decisions, baserunning AI, defensive AI, modern digital HUD, animations). Their completion state wasn't verified here; check `fielding_gameplay_rc_tracker.html` and README.

---

## 10. Where to look for X
| Want to change… | Look in |
|---|---|
| Strike/ball call, count, walk, HBP | `sim.AtBat._called_strike`, `_strike`, `_ball`, `_hit_by_pitch` |
| Swing timing / contact / exit velocity | `sim.AtBat._resolve_swing` L1857, `bat_path.contact_geometry`, tuning `batting` |
| Pitch flight / break / speed | `sim.Pitch`, `sim.AtBat._make_pitch`, tuning `pitching.types` |
| Pitch meter | `sim.pitch_meter_profile`, `_meter_error`; drawing in `hud.draw_mvp_pitch_meter` |
| CPU pitch choice / CPU swing | `sim.AtBat.cpu_call` L1146 / `_cpu_batter` L1192, tuning `cpu_batting`, `difficulty` |
| Ball flight, bounces, wall, HR | `sim.Ball.step` L366, tuning `physics`, `sim.PARKS` |
| Park dimensions | `sim.PARKS` (fence/wall); visuals in `render/stadium_specs.py`; club→park in `season.HOME_PARKS` |
| Who fields the ball, covers, relays | `sim.AtBat._assign_fielders`, `_set_field_assignments`, `_line_up_relay`, `ground_intercept` |
| Catch / error odds | `sim.AtBat._field_ball` L3354, tuning `fielding.catch_*`, `errors` |
| Throw decisions / cutoff | `sim.AtBat._decide_throw`, `best_play`, `_throw_to`, `_cutoff_target` |
| Runner sends / tag-ups / steals | `sim.AtBat._send`, `_should_advance`, `_command_steal`, `_steal_times`, tuning `running`, `stealing` |
| Scoring and result text | `sim.AtBat._finish_play` L3982, `_end` L2117 |
| Inning/game end, mercy, extras | `sim.Match.end_half` L4589 |
| Substitutions / CPU manager | `sim.Match.change_pitcher` …, `_auto_manage`; UI in `states.Manager` |
| Input bindings | `data/controls.json`, `src/controls.py` |
| Menus and screen flow | `src/states.py` |
| Camera (batting views, field follow) | `main.Game._camera`, `_bat_camera_pose`, `_high_view`; `camera.fit/spring`; tuning `camera` |
| Poses and animation timing | `render/poses_baseball.py` (bake), `src/anim.py` (runtime), `main._*_pose` |
| Player colours, lighting, lettering | `render/figures.py` (`_light_table`, `_colored`), `render/uniforms.py`, `render/jersey_art.py`, `data/uniforms.json` |
| Sprite loading and banks | `src/figures_bb.py`, `render/figpack.py`, `assets/sprites/*/layers/figures.json` |
| Field / stands / skyline look | `src/park.py`, `render/field_texture.py`, `crowd_tex.py`, `backdrop.py`, `skylines.py`, `landmarks_*.py` |
| HUD / scorebug | `render/hud.py`, `main.Game._hud` |
| Particles / big moments | `render/effects.py`, `render/fx.py` |
| GPU renderer | `src/engine/gpu.py`, `render/gfx.py` |
| Box score / stats lines | `src/boxscore.py` |
| Season schedule, quick sim, playoffs | `src/season.py` |
| Franchise transactions, offseason | `src/franchise.py`; UI `render/franchise_ui.py` + `states.FranchiseHub/FranchiseManager/OffseasonManager` |
| Rosters / ratings | `data/teams.json`, `src/rosters.py`, `tools/import_fps_rosters.py` |
| Settings / save paths | `src/preferences.py`, `src/paths.py`, `data/settings.json` |
| Release build | `tools/build_release.ps1`, `tools/fpsbb_release.spec` |
| Balance | `tools/probe.py`, `tools/season_balance_probe.py` |
