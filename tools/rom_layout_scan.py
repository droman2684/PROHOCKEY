"""Read-only ROM layout scan: entropy and 68000-opcode density per 4 KB block.

Usage: python tools/rom_layout_scan.py [rom.bin] [block_kb]

Heuristic only (LIKELY at best): code blocks show many common 68K opcode words
(RTS $4E75, JSR/BSR, MOVE.x families); compressed data has entropy ~7.5+ bits/byte;
raw 4bpp tiles sit lower (~3-5) with few opcode hits; padding is a single byte value.
"""
import math
import struct
import sys
from collections import Counter
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "work" / "nhl94.bin"

# Very common 68000 instruction words / prefixes in compiled-or-hand-written game code.
OPCODE_WORDS = {0x4E75, 0x4E73, 0x4E71, 0x4EB9, 0x4EBA, 0x4EF9, 0x48E7, 0x4CDF, 0x4A40, 0x4A41,
                0x4A79, 0x4A39, 0x4242, 0x4240, 0x4241, 0x7000, 0x7200, 0x51C8, 0x51C9, 0x51CF}


def entropy(b):
    c = Counter(b)
    n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def classify(ent, ops, uniq):
    if uniq <= 2:
        return "padding"
    if ops >= 12:
        return "code"
    if ent >= 7.3:
        return "compressed?"
    if ops >= 5:
        return "code/data"
    return "data/tiles"


def scan(path, block_kb=4):
    d = Path(path).read_bytes()
    bs = block_kb * 1024
    rows = []
    for a in range(0, len(d), bs):
        b = d[a:a + bs]
        words = struct.unpack(f">{len(b) // 2}H", b[: len(b) & ~1])
        ops = sum(1 for w in words if w in OPCODE_WORDS or (w & 0xFF00) == 0x6100)  # + BSR.s
        ent = entropy(b)
        rows.append((a, ent, ops, len(set(b)), classify(ent, ops, len(set(b)))))
    return rows


def merge(rows):
    out = []
    for a, ent, ops, u, k in rows:
        if out and out[-1][2] == k:
            out[-1][1] = a
            out[-1][3].append(ent)
        else:
            out.append([a, a, k, [ent]])
    return out


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    bk = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    rows = scan(path, bk)
    print("start    end      class        mean_entropy")
    for s, e, k, ents in merge(rows):
        print(f"${s:06X}  ${e + bk * 1024 - 1:06X}  {k:<12} {sum(ents) / len(ents):.2f}")
