# RAM map (68000 work RAM `$FF0000-$FFFFFF`)

Addresses are written short (`$B04A` = `$FFB04A`). Evidence names a recording (`research/recordings/rN`) or a code address.
Reproduce field checks with `tools/genesis/nhl94_ram.py`.

## Object records: `$B04A + n*$80` (HIGH CONFIDENCE)

Code walks them with `movea.w #$B04A,a0` / `adda.w #$80,a0` (49 + 19 references to `$B04A`; 50+ `adda.w #$80` sites).

| Slot n | Address | Object | Evidence | Confidence |
|---|---|---|---|---|
| 0-4 | `$B04A-$B24A` | Team A skaters (P1's team in our recordings) | P1 stick moves slot 4 (r2); `$BF80` hi byte `$02/$06` only with lo 0-5 | HIGH |
| 5 | `$B2CA` | Team A goalie | Y stays near -250 (own net at -268), tiny X motion | HIGH |
| 6-10 | `$B34A-$B54A` | Team B skaters | `$BF80` hi `$04/$05` with lo 6-11 | HIGH |
| 11 | `$B5CA` | Team B goalie | Y stays near +250 | HIGH |
| 12 / 13 | `$B64A` / `$B6CA` | Nets (top / bottom) | fixed at (0, +268) / (0, -268) the whole time | HIGH |
| 14 | `$B74A` | **Puck** | has a Z (height); 4-5 direct code references to `$B74A` | HIGH |
| 15 | `$B7CA` | Puck shadow / marker | follows puck X/Y, Z always 0 | LIKELY |

A record parked off-ice shows X = -200.0 (seen before the faceoff setup).

### Record fields (offsets from the record base)

| Offset | Size | Name | Evidence | Confidence |
|---|---|---|---|---|
| `+00` | long 16.16 | `PosX` | smooth sub-pixel motion; rink X within ±128.7 | HIGH |
| `+14` | long 16.16 | `PosY` | nets at ±268; +Y = up-screen (Up stick → +VelY) | HIGH |
| `+18` | long 16.16 | `PosZ` (height) | puck only; rises and falls with near-constant gravity | HIGH |
| `+1C` / `+20` | long | copies of X / Y (previous position or render position) | change counts identical to `+00` / `+14` | LIKELY |
| `+28` | word | `VelX` | dX per frame ≈ VelX / 3930 (r2 slot 3, r3 puck) | HIGH |
| `+2A` | word | `VelY` | same | HIGH |
| `+2C` | word | `VelZ` (puck) | decreases about 99 per frame in flight | HIGH |
| `+40`..`+48` | words | animation/facing candidates (values like `$0B02`, `$0A01`; nibble patterns) | change with motion | SPECULATIVE |
| `+4E`..`+5E` (slot 3, r2) | words | constants `1048 1611 0A09 110E 1328 0C18 1601 0216`: packed per-player **ratings?** | never change in a play; differ per slot | SPECULATIVE |

## Game state and clocks (CONFIRMED / HIGH from code `$15D9A`, `$7814`)

| Address | Name | Meaning | Confidence |
|---|---|---|---|
| `$B03A` | `VBlankHandlerPtr` | long; VBlank jumps through it | CONFIRMED |
| `$B03E` | `FrameCounter` | +1 per VBlank; the main loop waits on it | CONFIRMED |
| `$C466` | `Maybe_Period` | 0-based period; ≥3 = OT | LIKELY |
| `$C468` | `PeriodClock` | seconds left; set from table `$785E` | CONFIRMED |
| `$C46A` | `PeriodClockFrac` | `-$0AAA` per VBlank → 24 frames per clock second | CONFIRMED |
| `$D050` | `PeriodLengthOption` | index into {300, 600, 1200} s | CONFIRMED |
| `$D454` / `$D456` | `Maybe_PenaltyClock` / fraction | ticks like the game clock when `$C2FA` bit 1 | LIKELY |
| `$D048` | `Unknown_D048` | mode flag (affects OT length, startup); maybe "exhibition vs season" | SPECULATIVE |
| `$D06E`, `$DEF2` bit0 | `IsPAL` | from VDP status at boot | CONFIRMED |
| `$BF78` | `Unknown_RedrawFlags` | bit 3 set when the clock ticks; bits 0/2 gate the VBlank DMA | LIKELY |
| `$C2EA` `$C2EC` `$C2EE` `$C2F8` `$C2FA` `$C2FC` | game-flow flag words; the most-referenced RAM in the code (66, 62, 40, 37... refs) | clock-run conditions read them | LIKELY (exact bits UNKNOWN) |

## Puck possession (LIKELY)

| Address | Meaning | Evidence |
|---|---|---|
| `$BF7A` | slot of the **last skater to touch** the puck; stays set after a release | matches the nearest carrier 85% of carried frames (r5) |
| `$BF7C` / `$BF7E` | puck X / Y (integer) at the moment of the last touch | snapshot changes only when `$BF7A` changes |
| `$BF80` | hi byte = possession state/team flags (`$06`/`$02` team A, `$04`/`$05` team B, `$00` loose), lo byte = slot | value distribution in r5/r6 |

## Other regions

| Range | Contents | Confidence |
|---|---|---|
| `$0000-$55AD` | ring buffer of 98-byte (`$62`) frames: **instant-replay recorder** (per-object compact positions) | LIKELY |
| `$B8xx-$B9xx` | per-frame changing tables (sprite list / draw order?) | SPECULATIVE |
| `$DEDE` / `$DEE2` | object pointers (seen = slot 0 / slot 7) | SPECULATIVE |
| `$FFB000-$FFDEF3` | cleared at main init (`$76B8`) | CONFIRMED |

## Still to find (see open-questions.md)

The controlled-skater index per player, the score, shots on goal, the penalty list, the line/fatigue table, and the rating byte meanings.
