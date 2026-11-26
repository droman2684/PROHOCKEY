# Emulator and analysis harness

Everything runs on `work/nhl94.bin` (a copy). The master in `original/` is read-only.

## Environment

| Item | Location |
|---|---|
| Python venv (numpy, capstone, pygame-ce) | `.venv/` → `.venv/Scripts/python` |
| BizHawk 2.11.1 | `GenesisAnalysis/BizHawk-2.11.1/EmuHawk.exe` (Genesis Plus GX core) |
| Ghidra 12.2 + **JDK 25** | `GenesisAnalysis/ghidra_12.2_PUBLIC/`, `GenesisAnalysis/jdk-25/` (Ghidra 12.2 needs Java 25; the system has 17/21) |
| Exodus, Gens KMod, Genesis Plus EX | `GenesisAnalysis/` (debugger / tracing / reference playback; not used yet) |

## Static analysis

```powershell
$env:JAVA_HOME = "E:\FrontPageSportsHockeyPro\GenesisAnalysis\jdk-25"
& "E:\FrontPageSportsHockeyPro\GenesisAnalysis\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat" `
  E:\FrontPageSportsHockeyPro\disassembly\ghidra_project nhl94 -import E:\FrontPageSportsHockeyPro\work\nhl94.bin -overwrite `
  -loader BinaryLoader -processor 68000:BE:32:default -scriptPath E:\FrontPageSportsHockeyPro\tools\genesis `
  -preScript NHL94Setup.java -postScript NHL94Export.java E:\FrontPageSportsHockeyPro\disassembly\generated
```
Outputs: `disassembly/generated/functions.tsv` (589 functions), `ram_xrefs.tsv`, `decompiled.c`. `linear.asm` comes from capstone. Quick look at any address: `python tools/genesis/disasm_at.py work/nhl94.bin <hexaddr> [n]`.

## Dynamic recordings (BizHawk Lua)

Run: `EmuHawk.exe --lua="E:/FrontPageSportsHockeyPro/tools/genesis/<script>.lua" "E:/FrontPageSportsHockeyPro/work/nhl94.bin"` from the BizHawk folder.

| Recording | Script | What it holds |
|---|---|---|
| nav | `nhl94_nav_probe.lua` | Start presses through the menus (only to reach play); screenshots |
| r1 | `nhl94_record_skate.lua` | Boot → `faceoff.State`; 900 frames of full RAM; the puck drops ~frame 300 |
| r2 | `nhl94_record_r2.lua` | From faceoff: stick holds/releases → skating numbers; saves `live_after_drop.State` |
| r3 | `nhl94_record_r3.lua` | Stick cycle + A/B/C schedule → puck releases, flights, bounces |
| r4 | `nhl94_record_r4.lua` | P1 idle 7,200 frames ($B000-$DFFF only) → CPU play, few shots |
| r5/r6 | `nhl94_bot_r5.lua`, `nhl94_bot_r6.lua` | closed-loop shooting bot (18,000 frames each); weak possession, few clean shots |
| human_* | **`nhl94_record_human.lua`** | **you play**; RAM + pad every frame. Needed for shots, goalie, checks, passing, turning |

Menus are **not** studied (user direction, 2026-11-26). Scripts press Start only to get to gameplay.

Analysis: `python tools/genesis/nhl94_ram.py {skating|puck|extents|owner} <recording>`.
Screenshot sheets: `python E:/FrontPageSportsFootballPro/tools/genesis/montage.py "<glob>" out.png <cols>`.

## Gotchas

- Bit-patching the ROM is pointless: the integrity check at `$0FFAC0` hangs on any change. Use RAM pokes and savestates.
- The ROM file name contains `[!]`, which breaks `cmd` quoting. Always use `work/nhl94.bin`.
- The bot can't see the "controlled skater" variable yet (Q-H11), so its control is approximate.
