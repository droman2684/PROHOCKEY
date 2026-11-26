"""Hockey figures from the shared sprite kit (its hockey outfit, our own 3D player): load the pack
baked by tools/bake_hockey_figures.py, colour it per team, scale, cache.

Colouring is the kit's recipe (sprite_kit/README.md): pixel = material colour x shade + gloss,
over a dark silhouette. The hockey outfit (football repo, render/poses_hockey.py, drawn to the
reference sheets in art/reference/gemini_templates): helmet with a half visor, a loose jersey with
a trim yoke, arm and hem stripes, breezers, striped socks over shin pads, skates, gloves and the
stick, which is part of the sprite (it follows every pose). Goalies: a caged mask, tall leg pads,
blocker and catching glove, a paddle stick.

Facing: kit column c is c x 11.25 deg; 0 = back to the camera (skating up the screen = toward
the top net), 8 = screen-left, 16 = toward the camera, 24 = screen-right.
"""
import json
import math
from collections import OrderedDict
from pathlib import Path

import paths

import numpy as np
import pygame

from render import figpack

ASSETS = paths.ASSETS / "figures"
SKINS = [(232, 190, 150), (198, 150, 110), (150, 105, 70), (110, 75, 50)]
SKATE, CAGE, DARK = (30, 30, 34), (210, 210, 215), (24, 24, 28)
PAD_WHITE = (238, 236, 228)
STEEL, STICK, VISOR = (214, 220, 230), (92, 62, 36), (176, 206, 224)
EDGE_RGB = (16, 18, 22)
CACHE_MAX = 6000
BUILD_BUDGET = 6          # new sprites built per frame at most (when a stand-in exists)


def yaw_index(facing):
    """Rink facing (radians, 0 = +x right, pi/2 = toward the top net) -> kit column 0..31."""
    deg = math.degrees(facing)
    return int(round((deg - 90.0) / 11.25)) % 32


def skater_palette(color, trim, accent, skin=0):
    """Jersey, helmet and socks in the team colour; yoke, arm, hem and sock stripes in the trim;
    breezers and gloves in the accent (or near-black when the accent is light)."""
    dark = DARK if sum(accent) > 600 else accent
    return {"jersey": color, "pants": dark, "sock": color, "shoe": SKATE, "skin": SKINS[skin % len(SKINS)],
            "helmet": color, "stripe": trim, "mask": CAGE, "glove": dark, "ball": STICK, "belt": trim,
            "hair": (44, 30, 22), "hat": color, "visor": VISOR, "blade": STEEL, "stick": STICK,
            "pad": PAD_WHITE, "shell": color}


def goalie_palette(color, trim, accent, skin=0):
    """White pads, blocker and catcher (the catcher's pocket in the trim), a team-colour mask with
    a dark opening behind the cage."""
    p = skater_palette(color, trim, accent, skin)
    p.update({"glove": trim, "visor": DARK, "mask": CAGE, "pad": PAD_WHITE})
    return p


class Figures:
    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else ASSETS
        self.meta = json.loads((self.folder / "figures.json").read_text())
        self.materials = self.meta["materials"]
        self.height = self.meta["height"]
        self._poses = {}
        self._cache = OrderedDict()
        self._recent = {}          # (pose, yaw, key, height) -> last built sprite: a stand-in while over budget
        self.builds = 0
        self.budget = BUILD_BUDGET

    def begin_frame(self):
        """Call once per drawn frame: new sprite builds are rationed (football's MISS_BUDGET idea),
        so the first seconds of a game don't stutter while every pose and facing gets built."""
        self.builds = 0

    def preload(self):
        """Decode every pose strip now (a few hundred ms at startup) instead of mid-play, where the
        first skate or shot in a new pose would cost a 30-40 ms frame."""
        for name in self.meta["poses"]:
            self._pose(name)

    def frames(self, pose):
        return len(self.meta["poses"][pose]["cells"])

    def _pose(self, name):
        p = self._poses.get(name)
        if p is None:
            spec = self.meta["poses"][name]
            p = figpack.Pose(figpack.load_image(self.folder, spec), spec)
            self._poses[name] = p
        return p

    def sprite(self, pose, frame, yaw, palette, key, height_px):
        """(surface, (foot_x, foot_y)) for a pose at a screen height in px. Cached."""
        frame = frame % self.frames(pose)
        ck = (pose, frame, yaw, key, height_px)
        hit = self._cache.get(ck)
        if hit is not None:
            self._cache.move_to_end(ck)
            return hit
        near = self._recent.get((pose, yaw, key, height_px))
        if self.builds >= self.budget and near is not None:
            return near                               # over budget: a neighbouring frame this time
        self.builds += 1
        out = self._build(pose, frame, yaw, palette, height_px)
        self._recent[(pose, yaw, key, height_px)] = out
        self._cache[ck] = out
        if len(self._cache) > CACHE_MAX:
            self._cache.popitem(last=False)
        return out

    def _build(self, pose, frame, yaw, palette, height_px):
        planes, (fx, fy) = self._pose(pose).planes(frame, yaw)
        if planes is None:
            return pygame.Surface((1, 1), pygame.SRCALPHA), (0, 0)
        w, h = planes[0].get_size()
        mat = np.frombuffer(pygame.image.tobytes(planes[0], "P"), np.uint8).reshape(h, w)
        shade = np.frombuffer(pygame.image.tobytes(planes[1], "P"), np.uint8).reshape(h, w).astype(np.float32) / 255.0
        spec = np.frombuffer(pygame.image.tobytes(planes[2], "P"), np.uint8).reshape(h, w).astype(np.float32)
        lut = np.zeros((len(self.materials) + 1, 3), np.float32)
        for i, m in enumerate(self.materials):
            lut[i + 1] = palette.get(m, (200, 200, 200))
        rgb = lut[mat] * shade[..., None] + spec[..., None]
        rgb = np.clip(rgb, 0, 255)
        alpha = (mat > 0)
        # a 1-px dark outline round the silhouette (the kit's soft edge, simplified)
        M = 2
        H2, W2 = h + 2 * M, w + 2 * M
        big = np.zeros((H2, W2, 4), np.uint8)
        grown = np.zeros((H2, W2), bool)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            grown[M + dy:M + dy + h, M + dx:M + dx + w] |= alpha
        big[grown, :3] = EDGE_RGB
        big[grown, 3] = 150
        inner = big[M:M + h, M:M + w]
        inner[alpha, :3] = rgb[alpha].astype(np.uint8)
        inner[alpha, 3] = 255
        surf = pygame.image.frombytes(big.tobytes(), (W2, H2), "RGBA")
        k = height_px / float(self.height)
        tw, th = max(1, round(W2 * k)), max(1, round(H2 * k))
        surf = pygame.transform.smoothscale(surf, (tw, th))
        return surf, ((fx + M) * k, (fy + M) * k)


# ----- pose choice -------------------------------------------------------------------------------------
STRIDE_FT = 11.0          # distance per full 16-frame skating cycle (two strides)


def skater_pose(s, celebrating=False):
    """(pose, frame) from a skater's state. Cosmetic only."""
    anim = s.tags.get("anim")
    if s.down_ticks:
        return ("fall", 0 if s.down_ticks > 52 else 1) if s.down_ticks > 40 else ("down", 0)
    if s.recover_ticks and s.tags.get("was_down"):
        return "getup", 0 if s.recover_ticks > 10 else 1
    if anim:
        name, left = anim
        if name == "slap":
            return "slap", 0 if left > 8 else 1
        if name in ("wrist", "shoot"):
            return "wrist", 0 if left > 8 else 1
        if name == "pass":
            return "pass", 0
        if name == "check":
            return "check", 0 if left > 9 else 1
    if s.winding:
        return "windup", 0
    if celebrating:
        return "celebrate", 0
    sp = s.speed
    if sp < 3.0:
        return "ready", 0
    fwd = math.cos(s.facing) * s.vx + math.sin(s.facing) * s.vy
    if fwd < -0.5 * sp:
        return "backskate", int(s.stride / STRIDE_FT * 12) % 12
    if s.tags.get("coast"):
        return "glide", 0
    return "skate", int(s.stride / STRIDE_FT * 16) % 16


def goalie_pose(g):
    if g.pose == "cover":
        return "g_cover", 0
    if g.pose == "save":
        return "g_" + getattr(g, "save_kind", "butterfly"), 0
    return "g_ready", 0
