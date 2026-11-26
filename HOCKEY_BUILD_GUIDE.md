# Front Page Sports Hockey Pro — Build Guide
## Using our football and baseball codebases plus an NHL Hockey '94 study to make an original hockey game

> **Read alongside:**
> - `FOOTBALL_CODEBASE_GUIDE.md`: the football game. It is the closest sibling (team sport, AI, franchise) and the main code donor.
> - `BASEBALL_CODEBASE_GUIDE.md`: the baseball game, a second example of spinning a sport off the shared sprite kit.
>
> **Reference specimen:** `NHL Hockey 94 (UE) [!].bin` (Sega Genesis).
> We study it for *feel*: skating momentum, puck physics, checking, one-timers, goalie behavior, camera, and pacing.
> We do **not** ship it, its code, its graphics, or its audio. The new game must run with the ROM deleted.

---

# 1. Project philosophy (same rules as football)

Two layers, kept separate:

1. **Research layer** (`research/`, `tools/`, `disassembly/`). Measure and document how NHL '94 behaves, using confidence labels.
2. **Game layer** (`game/`). Original Python code, data, art, names, and audio that reproduce the *style* of play.

Rules carried over from the football `CLAUDE.md`:

- Never modify the ROM. Analyze a copy (`original/` holds the read-only master).
- Document before rewriting. Every discovery becomes a note, table, test, tool, or reproducible recording.
- Confidence labels: `CONFIRMED`, `HIGH CONFIDENCE`, `LIKELY`, `SPECULATIVE`, `UNKNOWN`. Never present speculation as fact.
- Uncertain symbols get uncertain names (`Maybe_PuckVelX`, `Unknown_FFC012`).
- No copied 68000 code, no extracted tiles or sprites, no ripped audio in the shipped game.
- **Original identity.** Use our own league, team names, logos, UI, and presentation. The goal is "an original hockey game informed by studying classic 16-bit hockey", not an NHL '94 remake.
- Simulation is deterministic (seeded RNG, fixed timestep) and has no pygame dependency, so it can be tested headless.

---

# 2. ROM facts (verified 2026-11-26 by reading the header; read-only)

| Property | Value | Confidence |
|---|---|---|
| File | `NHL Hockey 94 (UE) [!].bin`, 1,048,576 bytes (8 Mbit) | CONFIRMED |
| SHA-256 | `ccc0298c118d580863c877abd470c71186ef0a1b60f1e7c6ff1e5a38f48fd053` | CONFIRMED |
| Header | `SEGA GENESIS`, `(C)T-50 1993.JUL`, serial `GM T-50656 -00`, region `UE` | CONFIRMED |
| Checksum | `$5512`; header matches the computed sum | CONFIRMED |
| ROM end | `$0FFFFF` | CONFIRMED |
| SRAM | header `RA $F8 $20`, range `$200001–$203FFF` (odd bytes, battery) | CONFIRMED (header) |
| SSP / Reset | `$FFFFF6` / `$000200` | CONFIRMED |
| VBlank (level 6) | `$0076B2` | CONFIRMED |
| HBlank (level 4) | `$015E6C` | CONFIRMED |

Not yet known: code/data layout, compression, RAM map, frame-update cadence. Phase 1 settles these.

---

# 3. What we already have

| Asset | Where | Reuse for hockey |
|---|---|---|
| Genesis analysis toolchain | `E:\FrontPageSportsHockeyPro\GenesisAnalysis\` (Ghidra 12.2, BizHawk 2.11.1, Exodus, Gens KMod, Genesis Plus EX) | Static analysis, Lua RAM recording, debugger |
| Madden '95 research method | `E:\FrontPageSportsFootballPro\research\madden95\findings.md` | Template for the hockey findings doc. It already shows how to find a 68000 player record, 16.16 positions, time-scaled steps, and decay constants. |
| Genesis scripts | `E:\FrontPageSportsFootballPro\tools\genesis\` (`MD95Setup.java`, `MD95Export.java`, `md95_record_play.lua`, `md95_record_tackle.lua`, `md95_player_fields.py`, `md95_player_motion.py`, `md95_tick_cadence.py`, `md95_step_vs_frames.py`, `md95_tackle.py`, `md95_linear_disasm.py`, `montage.py`) | Copy and rename to `nhl94_*`. Most are generic: headless Ghidra import/export, per-frame RAM dumps, field-change scans, cadence analysis. |
| Football game engine | `E:\FrontPageSportsFootballPro\game\src\` | Main loop, fixed step, input/controls, camera, GPU renderer, HUD/menus/UI kit, AI pursuit/coverage, franchise/season/stats, recorder, audio |
| Shared 3D sprite kit | football `render/figure3d.py`, `render/figpack.py`, `tools/export_sprite_kit.py`, `sprite_kit/` | Skaters and goalies become a new outfit plus joint-angle poses, not new art pipelines |
| Spin-off process | baseball and boxing projects | Standalone folder, own `.venv`, `CLAUDE.md`, `README.md`, `PLAN.md`, headless `--shots` screenshots, tests |

**Donor choice:** use football as the code donor. Hockey is a 2D-plane team sport with continuous play, AI positioning, pursuit, passing, and franchise mode, which makes it far closer to football than to baseball.

---

# 3a. Analyzing the NHL Hockey '94 ROM with `GenesisAnalysis`

All ROM analysis uses the toolkit in **`E:\FrontPageSportsHockeyPro\GenesisAnalysis\`**. It is already downloaded and extracted. This is the same toolchain used for the Madden '95 study, so its methods and scripts carry over.

| Tool | Path (under `GenesisAnalysis\`) | Use it for |
|---|---|---|
| **Ghidra 12.2** | `ghidra_12.2_PUBLIC\` (`ghidraRun.bat` GUI, `support\analyzeHeadless.bat` headless) | Static 68000 disassembly and decompiling: functions, RAM cross-references, jump tables, symbol renaming. Run headless with `MD95Setup.java` / `MD95Export.java` adapted to NHL '94 (`$000200` reset, `$0076B2` VBlank). The Madden study needed a **portable JDK 25** because only JDK 17/21 were installed; check the Java version first. |
| **BizHawk 2.11.1** | `BizHawk-2.11.1\EmuHawk.exe` (Genesis Plus GX core) | Main dynamic tool: **Lua scripting** for per-frame RAM dumps (port `md95_record_play.lua` / `md95_record_tackle.lua`), savestates, frame advance, input movies, RAM watch/poke/freeze, hex editor |
| **Exodus 2.1** | `Exodus_2.1.7z (1)\Exodus_2.1\Exodus.exe` | Cycle-accurate debugger: 68000 breakpoints and watchpoints, VDP register/VRAM/CRAM/sprite-table viewers, Z80 view. Answers "which instruction wrote `$FFxxxx`?" |
| **Gens KMod 0.7.3** | `gensKMod_073\gens.exe` (help in `kmod.chm`) | Quick 68000 tracing, RAM/VRAM/sprite viewers, trace logs to file; a fast second opinion |
| **Genesis Plus EX 3.2.0** | `Genesis-Plus-EX-v3.2.0-x64\Genesis Plus EX\Genesis Plus EX.exe` | Accurate reference playback for checking feel and timing against the other emulators; screenshots/recordings |
| VC++ runtime | `vc_redist.x64 (1).exe` | Install it if an emulator fails to start |

**Workflow:**

1. **Static first (Ghidra).** Import a *copy* of the ROM as 68000 big-endian with the vector table at `$0`. Export `functions.tsv`, `ram_xrefs.tsv`, and `decompiled.c` to `disassembly/generated/`.
2. **Dynamic second (BizHawk Lua).** From savestates (faceoff, rush, shot, check, goal), dump `$FF0000–$FFFFFF` every frame to `research/recordings/*.bin`, then analyze with the ported Python tools (`nhl94_player_fields.py`, `nhl94_tick_cadence.py`, ...).
3. **Pinpoint with a debugger (Exodus or Gens KMod).** Put a write-watchpoint on a candidate RAM field to find the routine that updates it, then rename that routine in Ghidra.
4. **Confirm by poking or freezing** the value in BizHawk and watching the on-screen effect before marking anything `CONFIRMED`.
5. **Cross-check feel** in Genesis Plus EX.
6. **Keep everything reproducible.** Every finding cites its recording file, savestate, and script, as `research/madden95/findings.md` does.

Rules: tools only ever open a **copy** of the ROM. Emulator save, savestate, and screenshot output stays in `research/`; nothing from these tools goes into `game/`.

---

# 4. Target repository layout

```text
E:\FrontPageSportsHockeyPro\
├── CLAUDE.md                     # hockey version of the football guide (rules + phases)
├── README.md
├── PLAN.md                       # milestones, epics, stories
├── HOCKEY_BUILD_GUIDE.md         # this file
├── FOOTBALL_CODEBASE_GUIDE.md
├── BASEBALL_CODEBASE_GUIDE.md
├── original/  NHL Hockey 94 (UE) [!].bin   (read-only master)
├── GenesisAnalysis/              # emulators + Ghidra (already present)
├── research/
│   ├── cartridge.md  rom-layout.md  game-loop.md  memory-map.md  input.md
│   ├── skater-state.md  puck-state.md  skating.md  puck-physics.md
│   ├── passing.md  shooting.md  goalie.md  checking.md  collision.md
│   ├── faceoffs.md  penalties.md  lines-fatigue.md  ai.md  camera.md
│   ├── rules-clock.md  ratings.md  presentation.md
│   └── open-questions.md
├── disassembly/ generated/ annotated/ symbols/
├── tools/
│   ├── genesis/                  # nhl94_* copies of the md95 tools
│   └── (data generators, balance, probes)
├── specs/
│   ├── gameplay-spec.md  skating-spec.md  puck-spec.md  shooting-spec.md
│   ├── goalie-spec.md  checking-spec.md  ai-spec.md  camera-spec.md
└── game/
    ├── src/ engine/ hockey/ ai/ render/ franchise/
    ├── data/ assets/ tests/ saves/
    └── .venv/
```

---

# 5. Phases and tasks

Each task lists its **deliverable** and its **done-when**. Work in order within a phase. Research phases R1–R6 and build phases G0–G2 can overlap once R2 is done.

## Phase R0 — Project setup

| ID | Task | Deliverable | Done when |
|---|---|---|---|
| R0.1 | Move the ROM to `original/`, make it read-only, and keep a working copy for tools | `original/`, SHA-256 recorded | Hash matches §2 |
| R0.2 | Write the hockey `CLAUDE.md` by adapting the football one: same rules and labels, hockey phases (this guide), hockey symbol names (`PuckX`, `SkaterVelX`, `GoalieState`) | `CLAUDE.md` | Reviewed by the user |
| R0.3 | Create the repository skeleton from §4 | folders + stub docs | Tree exists |
| R0.4 | Copy football `tools/genesis/*` to `tools/genesis/nhl94_*` and parameterize ROM path, RAM base, and record size | scripts | `nhl94_setup` imports the ROM into a headless Ghidra project |
| R0.5 | Write `tools/inspect_genesis.py` (read-only): header, vectors, checksum, SRAM, hash | tool + `research/cartridge.md` | Output reproduces §2 |
| R0.6 | Using `GenesisAnalysis\BizHawk-2.11.1`, set up BizHawk with the Genesis Plus GX core, add a Lua frame-dump script (port `md95_record_play.lua`), and save savestates at faceoff, mid-rush, a shot, and a check | `research/emulator-harness.md`, savestates under `research/states/` | A 600-frame dump of `$FF0000–$FFFFFF` is reproducible |

## Phase R1 — Cartridge and code layout (Milestone A)

| ID | Task | Deliverable |
|---|---|---|
| R1.1 | Entropy and opcode-density scan of the ROM (reuse the Madden scan): code regions, compressed data, raw tiles, padding | `research/rom-layout.md` with a region table |
| R1.2 | Headless Ghidra import (`GenesisAnalysis\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat`) (68000, vectors at `$0`), follow jump tables from Reset and VBlank, export `functions.tsv`, `ram_xrefs.tsv`, `decompiled.c` | `disassembly/generated/` |
| R1.3 | Trace the boot path from `$000200`: VDP init, Z80/sound init, RAM clear, TMSS | `research/game-loop.md` (boot section) |
| R1.4 | Find out what the VBlank handler at `$0076B2` does: frame counter only (as in Madden) or logic too? Same question for HBlank `$015E6C` (likely raster effects or scoreboard split; verify) | game-loop notes with labels |

## Phase R2 — Main loop, states, and input (Milestone B)

| ID | Task | Deliverable |
|---|---|---|
| R2.1 | Find the top-level state variable: title, menus, team select, faceoff setup, live play, whistle, goal celebration, intermission, penalty box sequence, game over | `game-loop.md` state table + pseudocode |
| R2.2 | Measure **logic cadence**: does the sim update every frame or every 2–3 frames like Madden? Port `md95_tick_cadence.py` | cadence table (`CONFIRMED` with recording ref) |
| R2.3 | Controller routine: 3-button and 6-button pad, held/new-press bytes, P1/P2 | `research/input.md` |
| R2.4 | Map buttons to actions on offense (pass, shoot, wind-up, one-timer, speed burst) and defense (check, hook/poke, switch player) | input table |

## Phase R3 — Skater and puck records (Milestone C)

| ID | Task | Deliverable |
|---|---|---|
| R3.1 | Find the skater record array: base, stride, slot count (expect 12 on ice: 2×5 skaters + 2 goalies; verify), position format (16.16?), velocity, facing, animation, controlled flag | `research/skater-state.md`, `memory-map.md` |
| R3.2 | Find the puck record: X/Y, possibly Z for height and saucer passes, velocity, owner/possession, state (loose, carried, passed, shot, frozen, out of play) | `research/puck-state.md` |
| R3.3 | Camera/scroll variables. Verify whether the rink scrolls vertically and how the camera leads the puck | `research/camera.md` |
| R3.4 | Rink coordinate system: rink extents in ROM units, goal-line, blue-line, and crease coordinates, board shape (corner radius) | coordinate table, used later by `hockey/rink.py` |
| R3.5 | Poke and freeze test: change values in BizHawk and confirm each field's meaning | evidence column filled in |

## Phase R4 — Skating feel (the most important measurement)

Port `md95_player_motion.py` and `md95_step_vs_frames.py`. Record in ROM units, then convert to feet with the R3.4 rink scale.

| ID | Measure | Output |
|---|---|---|
| R4.1 | Top speed (normal and with puck), acceleration curve from standstill | `specs/skating-spec.md` |
| R4.2 | **Glide/friction**: velocity decay with no input. Hockey glides far longer than football's `glide 0.88`/frame, and CPU skaters must glide too (football CPU movers stop dead) | decay constant per frame |
| R4.3 | Turning: steer rate, turning radius vs speed, hard-stop/reverse behavior | steer table |
| R4.4 | Speed burst / sprint (if present), backwards skating for defense | values |
| R4.5 | Rating influence: does speed vary by player? Find rating bytes (Madden kept packed nibbles) | `research/ratings.md` |
| R4.6 | Facings and animation cadence (8 or 16 directions; stride cycle length) | animation notes |

## Phase R5 — Puck, passing, shooting, goalie

| ID | Task | Output |
|---|---|---|
| R5.1 | Puck friction on ice, board rebound (restitution, angle), glass/out-of-play, netting | `research/puck-physics.md` → `specs/puck-spec.md` |
| R5.2 | Passing: how the target teammate is picked (facing cone? nearest in direction?), pass speed, interception radius | `research/passing.md` |
| R5.3 | Shooting: wrist shot vs slap shot (hold-to-charge?), shot speed, aim from stick direction, **one-timer** window (frames) | `research/shooting.md` |
| R5.4 | Puck pickup/possession radius, stick-handling offset in front of the skater | possession rules |
| R5.5 | Goalie: positioning (angle to puck, depth in crease), reaction delay, save probability factors (shot speed, angle, distance, rating), rebounds, freezing the puck | `research/goalie.md` → `specs/goalie-spec.md` |
| R5.6 | Goal detection: crossing the goal line between the posts, posts/crossbar hits | rules note |

## Phase R6 — Contact, AI, rules

| ID | Task | Output |
|---|---|---|
| R6.1 | Body checks: activation distance, speed and weight factors, knockdown duration, puck jarred loose (port `md95_tackle.py`) | `research/checking.md` |
| R6.2 | Skater-to-skater and skater-to-board collision geometry | `research/collision.md` |
| R6.3 | AI behaviors, one at a time: forecheck, backcheck, puck-carrier support, defensive positioning (man vs zone), CPU shooting decision, goalie pull. Ask "what makes CPU winger #2 switch from support to chase?", not "how does the AI work" | `research/ai.md` |
| R6.4 | Faceoffs: drop timing, win condition (button timing vs rating) | `research/faceoffs.md` |
| R6.5 | Penalties (tripping, hooking, etc.), power play/penalty kill, offsides, icing (may be toggleable) | `research/penalties.md`, `rules-clock.md` |
| R6.6 | Lines, fatigue, line changes | `research/lines-fatigue.md` |
| R6.7 | Period length options, clock stoppages, overtime | rules-clock notes |

**Research exit criterion:** `specs/gameplay-spec.md` describes rink, skaters, puck, passing, shooting, goalie, checking, AI, rules, and flow in plain English, with numbers. That is enough to build without the ROM.

---

## Phase G0 — Scaffold the game from the football codebase

Follow the spin-off process used for baseball and boxing: copy, then prune.

| ID | Task | Notes |
|---|---|---|
| G0.1 | Create `game/` with its own `.venv`, pygame-ce, requirements | same Python version as football |
| G0.2 | Copy **engine** from football unchanged: `engine/` (input, controls, camera, display, gpu, interp, recorder, audio, soundpack) | Keep the fixed-step plus render interpolation (football learned from Madden that catch-up without interpolation looks jerky) |
| G0.3 | Copy **render infrastructure**: `gfx`, `gpu` path, `ui_kit`, `theme`, `menus`, `hud`, `transition`, `fx`, `quality`, `figure3d`, `figpack`, `lighting`, `logos`, `pause`, `controls_screen` | Delete football-only screens (play call, receiver box, kick HUD, fieldmarks, turf) |
| G0.4 | Copy **franchise/season shells**: `league`, `season`, `week`, `playoffs`, `stats`, `franchise/*`, `teams`, `rosters`, `ratings` | Generalize them later; leave alone for now |
| G0.5 | Create the new `hockey/` package (replaces `football/`): `rink.py`, `skater.py`, `puck.py`, `goalie.py`, `play_state.py`, `rules.py`, `faceoff.py`, `penalty.py`, `lines.py`, `shot.py`, `pass_.py`, `check.py` | Sim modules import no pygame |
| G0.6 | Write `game/data/tuning.json` with a "why" next to every number, citing the research doc | e.g. `"glide_decay": 0.985, "why": "skating.md R4.2"` |
| G0.7 | Port the test harness (`tests/tools_sim.py`, `gpu_fake.py`, `test__env.py`) and get `pytest` green on the empty skeleton | CI-like `pytest -q` |
| G0.8 | Add a headless `--shots` mode for screenshots, as in football and baseball | visual check loop |

## Phase G1 — Vertical slices (mirror football's slice plan)

| Slice | Goal | Key tests |
|---|---|---|
| 1 | Rink plus one skater; skating with momentum and glide feels good | stays inside the boards; decay matches spec; deterministic |
| 2 | Puck: carry, drop, loose-puck friction, board bounces | puck never escapes the rink; speed decays; restitution within spec |
| 3 | Shooting at an empty net, then a goalie with basic positioning | goal only when it fully crosses the line between the posts |
| 4 | Passing to one teammate; one-timer window | pass picks the correct target in a facing cone |
| 5 | Two-on-two: AI pursuit (reuse football `ai/pursuit.py`), body checks, loose-puck battles | check knocks down; puck can come loose |
| 6 | Full 5-on-5 plus goalies; positional AI (forecheck/backcheck/support) | no clumping regression metric |
| 7 | Faceoffs, whistles, offsides, icing, clock, periods, score | rule unit tests |
| 8 | Penalties, power play, line changes, fatigue | man-advantage counts |
| 9 | Complete game: menus → team select → 3 periods → OT → postgame | `test_full_game` sim runs headless to completion |

## Phase G2 — Art and presentation

| ID | Task |
|---|---|
| G2.0 | **Decide the sprite pipeline (user call).** Option A is football's Python `figure3d` / `figpack` kit (RC #55 format: 240 px, 32 facings). Option B is baseball's Blender/MPFB human bake (`tools/bake_human_sprites.py`, Format 2 `v5_human`), which is what baseball actually ships. See `BASEBALL_CODEBASE_GUIDE.md`. |
| G2.1 | New sprite-kit outfit: skater (helmet, jersey, pants, skates, stick) and goalie (pads, blocker, glove, mask) on the shared `figure3d` skeleton |
| G2.2 | Hockey poses as joint angles: stride, glide, crossover, stop, stick-handle, wrist shot, slap shot wind-up/release, pass, check, fall, celebrate, goalie butterfly/kick/glove |
| G2.3 | Rink renderer: ice texture, lines, circles, creases, boards, glass, nets, arena bowl (reuse football stadium/lighting) |
| G2.4 | Camera: follow the puck with lead, clamp to the rink, decide vertical vs horizontal orientation (a user decision; test both with `--shots`) |
| G2.5 | HUD, scoreboard, penalty clock, goal sting, replay (football `recorder` + broadcast). Make replay work on the GPU path: baseball's `ReplayRecorder.capture` skips GPU canvases, so its replay only works with the software renderer. |
| G2.6 | Original audio: skate scrape, puck hit, boards, horn, crowd, organ stings (football `make_sounds.py` / `make_music.py` approach) |

## Phase G3 — Teams, season, franchise (only after the on-ice game is good)

| ID | Task |
|---|---|
| G3.1 | Original league data: teams, colors, logos, rosters with hockey ratings (`skating`, `accel`, `agility`, `shot_power`, `shot_accuracy`, `passing`, `puck_control`, `checking`, `defense`, `endurance`, `aggression`; goalie `reflexes`, `positioning`, `glove`, `blocker`, `rebound_control`) |
| G3.2 | Generalize football franchise code (schedule, standings, stats, playoffs, draft, trades, contracts) to the hockey stat set (G, A, PTS, +/-, PIM, SOG, SV%, GAA) |
| G3.3 | Season sim: a fast headless game sim for CPU-vs-CPU results; balance tool like football `tools/balance.py` targeting realistic scoring (goals/game, shots/game, PP%) |
| G3.4 | Saves, suspend/resume (football `suspend.py`) |

## Phase G4 — Release

Installer/packaging (football `install_prod.py`, baseball `release_*` process), a version file, release notes, and a final check with the ROM removed (§40 of the football CLAUDE.md).

---

# 6. Football → hockey module map

| Football module | Hockey counterpart | Action |
|---|---|---|
| `football/field.py` | `hockey/rink.py` | Rewrite: rounded-corner boards, zones, creases |
| `football/player.py` | `hockey/skater.py` | Adapt `Player.drive` / `_drive_momentum` (RC #49 momentum model): much lower friction, glide for CPU skaters too, backwards skating, hard stops |
| `football/ball.py` | `hockey/puck.py` | Rewrite: 2D sliding plus optional height, board bounces |
| `football/catch.py`, `pass_drill.py` | `hockey/pass_.py` | Adapt target-selection ideas |
| `football/contact.py`, tackling | `hockey/check.py` | Adapt: knockdown instead of play-ending tackle |
| `football/play.py`, `series.py` | `hockey/play_state.py` | Rewrite: continuous play with whistles, no downs |
| `football/kick.py` meters | `hockey/shot.py` | Reuse the charge-meter idea for slap shots |
| `football/fatigue.py` | `hockey/lines.py` | Adapt: shift fatigue plus line changes |
| `football/difficulty.py`, `coach.py`, `weather.py` | `difficulty.py`, coach AI | Keep difficulty; drop weather (indoor) |
| `ai/pursuit.py` | `ai/pursuit.py` | Reuse nearly as-is |
| `ai/coverage.py` | `ai/positioning.py` | Adapt: zone/man defensive positioning |
| `ai/blocking.py` | (none) | Drop; screens/net-front presence are new |
| (new) | `ai/goalie.py`, `ai/forecheck.py`, `ai/support.py` | New |
| `render/play_call.py`, `receiver_box.py`, `kick_hud.py`, `fieldmarks.py`, `turf.py` | `render/rink.py`, `render/shot_meter.py` | Drop / replace |
| `engine/*`, `render/ui_kit`, `menus`, `hud`, `theme`, `gpu`, `figure3d`, `figpack` | same | Copy |
| `franchise/*`, `season`, `league`, `stats`, `playoffs` | same | Copy, then generalize stats |

(Check exact module names and responsibilities against `FOOTBALL_CODEBASE_GUIDE.md`.)

---

# 7. Milestones

| Milestone | Complete when |
|---|---|
| **A: Cartridge understood** | §2 reproduced by a tool; ROM layout mapped; Ghidra project exports functions/xrefs |
| **B: Loop understood** | State variable, logic cadence, and input routine documented |
| **C: Skating understood** | Skater record, rink coordinates, and skating numbers measured (R3–R4) |
| **D: Puck and shot understood** | Puck physics, passing, shooting, and goalie documented (R5) |
| **E: Core mechanics understood** | Checking, AI, rules, faceoffs, penalties, lines (R6); `gameplay-spec.md` complete |
| **F: Original prototype** | Slices 1–9: a full game plays headless and on screen without the ROM |
| **G: Presentation** | Original skater/goalie art, rink, HUD, audio |
| **H: Franchise** | Season, stats, playoffs, and franchise working with original league data |
| **Done** | Delete the ROM from the machine and the game still works |

---

# 8. Recommended first prompts for Claude Code (in order)

1. *"Read HOCKEY_BUILD_GUIDE.md, FOOTBALL_CODEBASE_GUIDE.md and BASEBALL_CODEBASE_GUIDE.md. Do Phase R0: move the ROM to original/, create the repo skeleton, write the hockey CLAUDE.md adapted from the football one, and build tools/inspect_genesis.py. Don't write game code yet."*
2. *"Copy the football Genesis tools to tools/genesis/nhl94_*, run the entropy scan and a headless Ghidra import, and write research/rom-layout.md (R1.1–R1.2)."*
3. *"Trace Reset ($000200) and VBlank ($0076B2); document boot and frame timing in research/game-loop.md (R1.3–R1.4, R2.2)."*
4. *"Using BizHawk Lua recordings from a faceoff savestate, find the skater record array and the puck record (R3.1–R3.2). Confirm each field by poking values."*
5. *"Measure skating: top speed, acceleration, glide decay, turning (R4). Write specs/skating-spec.md."*
6. *"Do Phase G0 (scaffold from football), then Slice 1: one skater on an original rink with the measured skating model and tests."*

---

# 9. Open questions to log right away (`research/open-questions.md`)

- **Q-H01:** Does logic run every frame or at a reduced/variable rate like Madden '95? (R2.2)
- **Q-H02:** Is the puck tracked in 3D (height) or 2D with a visual-only lift? (R3.2)
- **Q-H03:** How is the pass receiver chosen? (R5.2)
- **Q-H04:** What decides a goalie save: deterministic geometry, probability, or both? (R5.5)
- **Q-H05:** What exactly is the one-timer timing window? (R5.3)
- **Q-H06:** What scale converts ROM units to feet? (R3.4)
- **Q-H07:** Rink orientation for our game: vertical scrolling (classic 16-bit) or horizontal broadcast view? This is the user's call, made in G2.4.

All start `Status: OPEN`, `Confidence: UNKNOWN`.
