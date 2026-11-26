# ROM layout

Sources:
- `tools/rom_layout_scan.py`: entropy and 68000-opcode density per 4 KB. Heuristic; full output in `rom_layout_scan.txt`.
- Headless Ghidra 12.2 import (`disassembly/generated/`): 589 functions recovered.
- Capstone linear disassembly (`disassembly/generated/linear.asm`, covering `$200-$2CFFF` and `$E0000-$FFFFF`).

| Range | Contents | Evidence | Confidence |
|---|---|---|---|
| `$000000-$0001FF` | Vectors + header | header bytes | CONFIRMED |
| `$000200-$0002F9` | Boot stub + init data table | disassembly | CONFIRMED |
| `$000300-$006FFF` | Mixed: early code plus text tables (team/player names appear around `$0011xx`) | linear disasm shows ASCII; 117 Ghidra functions in `$0000-$FFFF` | LIKELY |
| `$007000-$02CFFF` | **Main 68000 code bank** (game loop, gameplay, AI). 291 Ghidra functions in `$10000-$1FFFF` alone | opcode density, Ghidra | HIGH |
| `$02D000-$0EFFFF` | Graphics/data: entropy 3.6-6.9; tiles, maps, sprite/animation tables. Some blocks look compressed (entropy ~6.7 at `$0CF000-$0DFFFF`) | entropy scan | LIKELY |
| `$0F0000-$0FFFFF` | **Second code bank**: 181 Ghidra functions (the frame-0 integrity check at `$0FFAC0`, the VBlank handler setter at `$0FED70`, routines called by the main loop such as `$0F6D5E`, `$0F739E`) | Ghidra + call sites in main init | HIGH |

Ghidra function counts by 64 KB bank: `$00xxxx` 117, `$01xxxx` 291, `$0Fxxxx` 181.
The scan's "code" labels between `$2D000` and `$EFFFF` are mostly false positives (low-entropy tiles happen to contain opcode-like words). Treat that region as data until a call target proves otherwise.

**Not needed:** graphics decompression. We don't extract or ship any art.
