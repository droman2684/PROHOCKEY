# Boot, frame timing and main loop

## Boot path (CONFIRMED by disassembly)

1. `$000200` Reset: the standard Sega stub. It checks for a cold boot through `$A10008`/`$A1000C`, writes `'SEGA'` to `$A14000` (TMSS) if the hardware version needs it, loads VDP registers from the table at `$00028E`, clears VRAM/CRAM/VSRAM, sets SR=`$2700`, then jumps to `$0002FA`.
2. `$0002FA`: reads the VDP status, calls the **ROM integrity check** `$0FFAC0` (see cartridge.md), then branches to `$0076B8`.
3. `$0076B8` main init: SR=`$2700`, SP=`$FFFFFE`, clears RAM `$FFB000-$FFDEF3`. It reads the VDP PAL bit into `$FFD06E` (bit 0 of `$FFDEF2` = PAL), then calls the init routines `$1ACC2`, `$1A264`, `$1A50A`, `$169D0`, `$F6D5E`, `$17A18`, `$1A050`, `$FE660`, `$FED70`, `$17C72`, `$112BC` and jumps to `$172F0`.
4. `$172F0`: clears `$FFB000-$FFD03D` again, runs `$F739E` and `$FBB88` (front end), and continues at `$7742` (game setup).

The front end (menus) is **out of scope**, by the user's direction. We only drive through it with Start presses to reach gameplay.

## VBlank and the frame counter (CONFIRMED)

- The VBlank vector at `$0076B2` does `move.l $FFB03A,-(sp); rts`, so the **real VBlank handler is whatever address sits in `$FFB03A`**. The game swaps handlers by mode. Writers found:

  | Handler | Installed by | Role (evidence) | Confidence |
  |---|---|---|---|
  | `$15E4C` | `$17A18`, `$FED70`, `$10F96` | Minimal: optional `$10FB6` (VDP/DMA upload), `addq.w #1,$FFB03E`, `$1A50A` | HIGH (menus/default) |
  | `$15D9A` | `$16B8E`, `$16C78` | **In-game**: the same frame upload and counter, plus the game clock and penalty clock (below) | HIGH |
  | `$17692`, `$1A148`, `$17C42`, `$FF348` | various | Other modes (intermission, presentation?) | UNKNOWN |

- `$FFB03E` (word) is the **VBlank frame counter**. The main loop waits on it: `move.w $B03E,d0 / cmp.w $B03E,d0 / beq` (e.g. at `$1727E`). So logic is paced by VBlank, and all game logic runs in the main loop, not in the interrupt. Madden '95 has the same design.

## Game clock (CONFIRMED by code + on-screen check)

In the in-game VBlank handler `$15D9A`:

```text
if clock running (flag tests on $C2EC, $C2FA, $C2EA) and PeriodClock ($FFC468) != 0:
    ClockFrac ($FFC46A) -= $0AAA        # 16-bit fraction
    on borrow:  PeriodClock -= 1;  set $BF78 bit 3 (redraw clock)
                if PeriodClock == 60: sound/announce event ($11132, arg 2)
```

`65536 / $0AAA = 24.0`, so **one clock second passes every 24 frames: the game clock runs 2.5x real time** (NTSC).
On-screen check from recording r1: 10:00 at frame 270 and 9:40 at about frame 780 (19-20 clock seconds in about 480 frames, about 24-25 frames each).

- `PeriodClock` `$FFC468` is in seconds. Its start value comes from the table at `$785E`, indexed by `$FFD050` (period-length option): **300 / 600 / 1200 s (5 / 10 / 20 min)**. Overtime (`$C466 >= 3` with `$D048 == 0`) forces 600 (CONFIRMED code at `$7814`).
- The penalty clock `$FFD454` (with fraction `$D456`) ticks at the same `$0AAA` rate when `$C2FA` bit 1 is set (LIKELY: penalty-box timer).
- `$FFC466` holds the period number (0-based; 3+ means OT) (LIKELY).

## Logic cadence (CONFIRMED from recording r2)

The update rate is **variable**. Logic runs every frame when the load is light (r2 frames 1100-1160: 60/60), and drops to 4 of every 5 frames when busy (r2 frames 340-372, right after the faceoff with all skaters converging). After a skipped frame the next step is about **double length** (dX 43656 then 85952), so the sim is **time-scaled** like Madden '95 and keeps real speed through slowdowns.
For our engine: a fixed 60 Hz step with no drops is fine. Keep our existing render interpolation.

## Pseudocode (observed behavior, not the original's structure)

```text
boot -> integrity check -> init -> front end (menus; out of scope)
game setup ($7742): reset objects, set period clock from option table, faceoff
loop:
    wait for VBlank counter ($FFB03E) to change
    read pads, update skaters/puck/AI (time-scaled by frames elapsed)
    VBlank handler ($FFB03A -> $15D9A): DMA sprites/scroll, tick game and penalty clocks
```
