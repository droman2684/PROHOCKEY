"""Read-only Sega Genesis / Mega Drive ROM inspector.

Usage: python tools/inspect_genesis.py [rom.bin]

Prints header fields, the 68000 vector table, checksum validation, SRAM info and
SHA-256. Never writes to the ROM. Default path is the read-only master in original/.
"""
import hashlib
import struct
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parent.parent / "original" / "NHL Hockey 94 (UE) [!].bin"

VECTOR_NAMES = {0: "InitialSSP", 1: "Reset", 2: "BusError", 3: "AddressError",
                4: "IllegalInsn", 5: "ZeroDivide", 6: "CHK", 7: "TRAPV",
                8: "Privilege", 9: "Trace", 10: "LineA", 11: "LineF",
                24: "Spurious", 26: "Level2_EXT", 28: "Level4_HBlank", 30: "Level6_VBlank"}


def text(d, a, n):
    return d[a:a + n].decode("ascii", "replace").rstrip()


def inspect(path):
    d = Path(path).read_bytes()
    out = []
    p = out.append
    p(f"file            {Path(path).name}")
    p(f"size            {len(d):,} bytes ({len(d) * 8 // (1 << 20)} Mbit)")
    p(f"sha256          {hashlib.sha256(d).hexdigest()}")
    p(f"console         {text(d, 0x100, 16)!r}")
    p(f"copyright       {text(d, 0x110, 16)!r}")
    p(f"domestic name   {text(d, 0x120, 48)!r}")
    p(f"overseas name   {text(d, 0x150, 48)!r}")
    p(f"serial          {text(d, 0x180, 14)!r}")
    hdr_ck = struct.unpack(">H", d[0x18E:0x190])[0]
    # Standard Genesis checksum: 16-bit sum of big-endian words from $200 to ROM end.
    calc = sum(struct.unpack(f">{(len(d) - 0x200) // 2}H", d[0x200:len(d) & ~1])) & 0xFFFF
    p(f"checksum        header ${hdr_ck:04X}  computed ${calc:04X}  {'OK' if hdr_ck == calc else 'MISMATCH'}")
    p(f"io support      {text(d, 0x190, 16)!r}")
    rs, re_ = struct.unpack(">II", d[0x1A0:0x1A8])
    ms, me = struct.unpack(">II", d[0x1A8:0x1B0])
    p(f"rom range       ${rs:06X}-${re_:06X}")
    p(f"ram range       ${ms:06X}-${me:06X}")
    if d[0x1B0:0x1B2] == b"RA":
        kind, ss, se = d[0x1B2], *struct.unpack(">II", d[0x1B4:0x1BC])
        p(f"sram            type ${kind:02X} {'battery' if kind & 0x40 else 'volatile'}, "
          f"{'odd bytes' if d[0x1B3] == 0x20 and ss & 1 else 'even/both'}, ${ss:06X}-${se:06X}")
    else:
        p("sram            none declared")
    p(f"region          {text(d, 0x1F0, 16)!r}")
    p("vectors:")
    for i in range(64):
        v = struct.unpack(">I", d[i * 4:i * 4 + 4])[0]
        if i in VECTOR_NAMES:
            p(f"  #{i:02d} {VECTOR_NAMES[i]:<14} ${v:06X}")
    return "\n".join(out)


if __name__ == "__main__":
    print(inspect(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
