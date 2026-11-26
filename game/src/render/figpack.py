"""(Copied unchanged from the football engine.) RC #55: the packed figure bake (format 2), written by tools/bake_figures.py and
tools/export_sprite_kit.py, read by render/figures.FigureBank.

Why a new format: the old one was four full-cell 32-bit atlases (3968 x 21105 each, 1.34 GB
in memory, 76% of every cell empty). Twice the size at twice the facings in that layout would
need over 10 GB. Here every cell is cropped to the figure and stored as five 8-bit planes:

  mat    material id + 1 (0 = empty)            render/figure3d.MATERIALS
  shade  lighting, 1..255 (0 = empty)
  spec   the gloss to add (helmet, mask, shoes, ball, visor)
  du     decal u, packed with its kind: 1..84 helmet logo, 85..169 back number panel,
         170..254 chest panel (0 = none)
  dv     decal v, 0..255

One PNG per pose (poses/<name>.png): the cells shelf-packed into a strip, the five planes
stacked as five bands of the same layout (an 8-bit grey image). figures.json:

  {"format": 2, "height", "elev", "yaws", "materials", "shade_max",
   "poses": {name: {"file", "band_h", "cells": [[[x, y, w, h, fx, fy] per facing] per frame]}}}

(x, y, w, h) is the crop inside a band, (fx, fy) the feet inside the crop.
"""
import json
from pathlib import Path

import pygame

FORMAT = 2
PLANES = ("mat", "shade", "spec", "du", "dv")
STRIP_W = 2048
GREY = [(i, i, i) for i in range(256)]


def kind_of(du):
    """0 helmet logo, 1 back panel, 2 chest panel (for a du byte > 0)."""
    return (du - 1) // 85


def u_of(du):
    """The decal u (-1..1) from a du byte > 0."""
    return (((du - 1) % 85) + 0.5) / 84 * 2 - 1


# ----- writing (the bake tools) --------------------------------------------------------------------

def pack_pose(frames):
    """frames: [[(rect, foot, planes) per facing] per frame], rect = (x, y, w, h) in the full
    cell, foot = the feet in the full cell, planes = the five byte strings (w * h each).
    Returns (image, cells, band_h)."""
    placed, x, y, shelf = [], 0, 0, 0
    for facings in frames:
        row = []
        for (cx, cy, w, h), foot, planes in facings:
            if x + w > STRIP_W:
                x, y, shelf = 0, y + shelf, 0
            row.append((x, y, w, h, foot[0] - cx, foot[1] - cy, planes))
            x += w
            shelf = max(shelf, h)
        placed.append(row)
    band_h = max(1, y + shelf)
    buf = bytearray(STRIP_W * band_h * len(PLANES))
    for row in placed:
        for px, py, w, h, _fx, _fy, planes in row:
            for b, plane in enumerate(planes):
                base = b * band_h
                for r in range(h):
                    o = (base + py + r) * STRIP_W + px
                    buf[o:o + w] = plane[r * w:(r + 1) * w]
    img = pygame.image.frombytes(bytes(buf), (STRIP_W, band_h * len(PLANES)), "P")
    img.set_palette(GREY)
    cells = [[[px, py, w, h, fx, fy] for px, py, w, h, fx, fy, _p in row] for row in placed]
    return img, cells, band_h


def write(folder, poses, meta):
    """poses: name -> frames (as pack_pose). meta: height, elev, yaws, materials, shade_max
    (and anything else to keep). Writes poses/*.png and figures.json."""
    folder = Path(folder)
    (folder / "poses").mkdir(parents=True, exist_ok=True)
    index = {}
    for name, frames in poses.items():
        img, cells, band_h = pack_pose(frames)
        pygame.image.save(img, str(folder / "poses" / f"{name}.png"))
        index[name] = {"file": f"poses/{name}.png", "band_h": band_h, "cells": cells}
    out = dict(meta, format=FORMAT, poses=index)
    (folder / "figures.json").write_text(json.dumps(out, separators=(",", ":")))
    return out


# ----- reading -----------------------------------------------------------------------------------------

class Pose:
    """One loaded pose: its strip and a cell's five planes as 8-bit subsurfaces."""

    def __init__(self, image, spec):
        self.image = image
        self.cells = spec["cells"]
        self.band_h = spec["band_h"]

    def planes(self, frame, yaw):
        x, y, w, h, fx, fy = self.cells[frame][yaw]
        if w == 0:
            return None, (fx, fy)
        bh = self.band_h
        out = []
        for b in range(len(PLANES)):
            sub = self.image.subsurface((x, y + b * bh, w, h))
            out.append(sub)
        return out, (fx, fy)


def load_image(folder, spec):
    """The pose's strip (8-bit). Safe to call from a loader thread (pygame releases the GIL)."""
    img = pygame.image.load(str(Path(folder) / spec["file"]))
    return img
