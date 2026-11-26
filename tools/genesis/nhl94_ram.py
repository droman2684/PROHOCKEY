"""NHL '94 RAM-recording helpers + the Phase 0 measurements (read-only research code).

Recordings are raw per-frame RAM dumps written by the tools/genesis/*.lua scripts:
  ram.bin        full $FF0000-$FFFFFF (64 KB/frame)      -> recordings r1-r3
  ram_b000.bin   $FFB000-$FFDFFF only (12 KB/frame)      -> r4-r6, human_*

Usage:
  python tools/genesis/nhl94_ram.py skating   research/recordings/r2/ram.bin
  python tools/genesis/nhl94_ram.py puck      research/recordings/r3/ram.bin
  python tools/genesis/nhl94_ram.py extents   research/recordings/r2/ram.bin
  python tools/genesis/nhl94_ram.py owner     research/recordings/r5/ram_b000.bin
"""
import sys
from pathlib import Path

import numpy as np

OBJ_BASE = 0xB04A      # first object record (CONFIRMED: code uses movea.w #$B04A + adda.w #$80)
OBJ_STRIDE = 0x80
SLOT_PUCK, SLOT_SHADOW, SLOT_NET_TOP, SLOT_NET_BOTTOM = 14, 15, 12, 13
VEL_PER_PX = 3930.0    # velocity word units per (position unit / frame), measured
UNITS_PER_FT = 3.02    # rink width 257 units / 85 ft, cross-checked by goal lines +/-268


class Rec:
    def __init__(self, path):
        path = Path(path)
        size = 0x10000 if path.name == "ram.bin" else 0x3000
        self.base = 0 if size == 0x10000 else 0xB000
        self.d = np.fromfile(path, dtype=np.uint8).reshape(-1, size).astype(np.int64)

    def _a(self, addr):
        return addr - self.base

    def word(self, addr):
        a = self._a(addr)
        v = (self.d[:, a] << 8) | self.d[:, a + 1]
        return np.where(v >= 32768, v - 65536, v)

    def long(self, addr):
        a = self._a(addr)
        v = (self.d[:, a] << 24) | (self.d[:, a + 1] << 16) | (self.d[:, a + 2] << 8) | self.d[:, a + 3]
        return np.where(v >= 2**31, v - 2**32, v)

    # object fields (offsets relative to the record base)
    def x(self, n): return self.long(OBJ_BASE + n * OBJ_STRIDE + 0x00) / 65536
    def y(self, n): return self.long(OBJ_BASE + n * OBJ_STRIDE + 0x14) / 65536
    def z(self, n): return self.long(OBJ_BASE + n * OBJ_STRIDE + 0x18) / 65536
    def vx(self, n): return self.word(OBJ_BASE + n * OBJ_STRIDE + 0x28)
    def vy(self, n): return self.word(OBJ_BASE + n * OBJ_STRIDE + 0x2A)
    def vz(self, n): return self.word(OBJ_BASE + n * OBJ_STRIDE + 0x2C)


def skating(rec):
    """Controlled skater (slot 4) in r2: Up from rest (1130-1220), Down to brake (1220-1250), release."""
    v = np.hypot(rec.vx(4), rec.vy(4))
    acc = [int(v[f]) for f in range(1130, 1221, 6)]
    print("accel |v| every 6 frames from rest:", acc)
    print("top speed ~%d  = %.2f units/frame = %.1f ft/s" % (v[1208:1215].max(), v[1208:1215].max() / VEL_PER_PX,
          v[1208:1215].max() / VEL_PER_PX / UNITS_PER_FT * 60))
    print("brake (stick reversed) every 6 frames:", [int(v[f]) for f in range(1220, 1251, 6)])
    g = v[1250:1262]
    print("glide after release, per-frame factor: %.4f" % (g[-1] / g[0]) ** (1 / (len(g) - 1)))
    mv = (np.diff(rec.x(4)) != 0) | (np.diff(rec.y(4)) != 0)
    print("update cadence 1100-1160:", "".join("#" if m else "." for m in mv[1100:1160]))


def puck(rec):
    """r3 puck flights: gravity and ice friction."""
    vz = rec.vz(SLOT_PUCK)
    seg = vz[1625:1662]
    print("airborne vz from frame 1625, every 4 frames:", seg[::4].tolist(), " -> gravity ~%.0f/frame" % ((seg[0] - seg[-1]) / 36))
    sp = np.hypot(rec.vx(SLOT_PUCK), rec.vy(SLOT_PUCK))
    for a, b in [(790, 812), (406, 418)]:
        print("sliding |v| %d..%d: %d -> %d  (%.1f units/frame)" % (a, b, sp[a], sp[b], (sp[a] - sp[b]) / (b - a)))


def extents(rec):
    xs = np.concatenate([rec.x(n)[350:] for n in range(12)])
    ys = np.concatenate([rec.y(n)[350:] for n in range(12)])
    m = xs > -199  # -200 marks a parked/off-ice record
    print("skater X %.1f..%.1f  Y %.1f..%.1f" % (xs[m].min(), xs[m].max(), ys[m].min(), ys[m].max()))
    print("nets: slot12 Y=%.0f slot13 Y=%.0f" % (rec.y(12)[0], rec.y(13)[0]))


def owner(rec):
    v = rec.word(0xBF80) & 0xFFFF
    import collections
    c = collections.Counter(v.tolist())
    print("$FFBF80 (hi=state/team flags, lo=slot):", sorted(((k >> 8, k & 0xFF, n) for k, n in c.items())))


if __name__ == "__main__":
    cmd, path = sys.argv[1], sys.argv[2]
    {"skating": skating, "puck": puck, "extents": extents, "owner": owner}[cmd](Rec(path))
