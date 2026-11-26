# Cartridge: NHL Hockey '94 (Genesis)

Reference specimen only. The master copy is `original/NHL Hockey 94 (UE) [!].bin` (read-only attribute set); all tools use `work/nhl94.bin`, a byte-identical copy.
Reproduce with `.venv/Scripts/python tools/inspect_genesis.py` (output saved in `cartridge_inspect.txt`).

## Header (CONFIRMED, read from bytes)

| Property | Value |
|---|---|
| Size | 1,048,576 bytes (8 Mbit) |
| SHA-256 | `ccc0298c118d580863c877abd470c71186ef0a1b60f1e7c6ff1e5a38f48fd053` |
| Console / copyright | `SEGA GENESIS` / `(C)T-50 1993.JUL` |
| Serial | `GM T-50656 -00` |
| Region | `UE` |
| I/O | `J` (3-button pad) |
| Header checksum | `$5512`, matches the computed sum |
| ROM / RAM range | `$000000-$0FFFFF` / `$FF0000-$FFFFFF` |
| SRAM | `RA $F8 $20`: battery-backed, odd bytes, `$200001-$203FFF` (8 KB usable) |

## Vectors (CONFIRMED)

| # | Vector | Target | Notes |
|---|---|---|---|
| 0 | Initial SSP | `$FFFFF6` | |
| 1 | Reset | `$000200` | Standard Sega boot stub with TMSS write (see game-loop.md) |
| 2-3 | Bus / address error | `$018BFC` | |
| 4 | Illegal instruction | `$018C22` | |
| 5 | Divide by zero | `$018C4C` | |
| 6-11 | CHK..LineF | `$FFFFFFFF` | Unused |
| 24/26/28 | Spurious / EXT / HBlank | `$015E6C` | A bare `RTE`: **HBlank is unused** |
| 30 | VBlank (level 6) | `$0076B2` | `move.l $FFB03A,-(sp); rts`: jumps through a **RAM vector** |

## Copy protection / integrity check (CONFIRMED by disassembly)

`$0FFAC0` (called from boot at `$000300`) adds up every longword of the ROM except the header checksum at `$18C`. It then compares the 32-bit total with `$8AB9F121`. On a mismatch it sets the VDP background color and loops forever.
**Consequence:** any byte-patched ROM hangs at boot. Do research only through RAM pokes and savestates, never ROM patches (and the rules forbid patching anyway).
