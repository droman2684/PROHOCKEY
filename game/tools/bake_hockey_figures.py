"""Bake the hockey figure pack from the shared sprite kit (hockey outfit), at half size.

Reads E:/FrontPageSportsFootballPro/sprite_kit/hockey/layers (our own 3D player dressed for hockey:
skates, breezers, shin pads, stick; goalie pads, blocker and catcher; render/poses_hockey.py there) and writes game/assets/figures/ in the same packed format
(render/figpack.py): 32 facings, cells at 120 px instead of 240. Every pose in the kit.
The game then needs nothing from the football repo. Dev-time tool; run once after the kit changes.

Downscale: material ids and gloss by nearest neighbour (ids can't be blended); shading by
averaging each 2x2 block over the covered pixels.
Usage: python game/tools/bake_hockey_figures.py [kit_layers_folder]
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import numpy as np  # noqa: E402
import pygame  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from render import figpack  # noqa: E402

KIT = Path("E:/FrontPageSportsFootballPro/sprite_kit/hockey/layers")
OUT = Path(__file__).resolve().parents[1] / "assets" / "figures"
K = 2   # downscale factor


def shrink(planes, w, h):
    mat, shade, spec, du, dv = [np.frombuffer(p, np.uint8).reshape(h, w) for p in planes]
    H, W = h // K, w // K
    if H == 0 or W == 0:
        return None
    m = mat[:H * K, :W * K]
    s = shade[:H * K, :W * K].astype(np.float32)
    cov = (m > 0).astype(np.float32)
    blk = lambda a: a.reshape(H, K, W, K)                               # noqa: E731
    covsum = blk(cov).sum(axis=(1, 3))
    shade2 = np.where(covsum > 0, blk(s * cov).sum(axis=(1, 3)) / np.maximum(covsum, 1), 0)
    keep = covsum >= (K * K) / 2                                       # mostly covered -> drawn
    mat2 = np.where(keep, m[K // 2::K, K // 2::K], 0)
    shade2 = np.where(keep, np.clip(shade2, 1, 255), 0)
    spec2 = np.where(keep, spec[:H * K:K, :W * K:K], 0)
    du2 = np.where(keep, du[:H * K:K, :W * K:K], 0)
    dv2 = np.where(keep, dv[:H * K:K, :W * K:K], 0)
    return [a.astype(np.uint8).tobytes() for a in (mat2, shade2, spec2, du2, dv2)], W, H


def main():
    kit = Path(sys.argv[1]) if len(sys.argv) > 1 else KIT
    pygame.init()
    meta = json.loads((kit / "figures.json").read_text())
    out = {}
    for name in meta["poses"]:
        spec = meta["poses"][name]
        img = pygame.image.load(str(kit / spec["file"]))
        pose = figpack.Pose(img, spec)
        frames = []
        for fi, facings in enumerate(spec["cells"]):
            row = []
            for yaw, (x, y, w, h, fx, fy) in enumerate(facings):
                planes, foot = pose.planes(fi, yaw)
                if planes is None:
                    row.append(((0, 0, 1, 1), (0, 0), [bytes(1)] * 5))
                    continue
                raw = [pygame.image.tobytes(p, "P") for p in planes]
                r = shrink(raw, w, h)
                if r is None:
                    row.append(((0, 0, 1, 1), (0, 0), [bytes(1)] * 5))
                    continue
                pl, W, H = r
                row.append(((0, 0, W, H), (foot[0] // K, foot[1] // K), pl))
            frames.append(row)
        out[name] = frames
        print("baked", name, len(frames), "frames")
    keep = {k: v for k, v in meta.items() if k not in ("poses", "format")}
    keep["height"] = meta["height"] // K
    keep["source"] = "sprite_kit/hockey (shared 3D player, hockey outfit), halved by tools/bake_hockey_figures.py"
    figpack.write(OUT, out, keep)
    size = sum(f.stat().st_size for f in (OUT / "poses").glob("*.png"))
    print("wrote", OUT, f"{size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
