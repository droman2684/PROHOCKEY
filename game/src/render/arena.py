"""M5 arena renderer: the full game at 768x672, drawn natively (no pixel upscale).

The rink (ice texture, markings, boards with our own ad panels, glass, crowd) is rendered once
to a tall surface; each frame blits the slice the vertical camera sees, then draws nets,
figures (the shared 3D kit's hockey outfit, coloured per team, sticks included), the puck, effects and the broadcast HUD.
World feet -> pixels at SCALE; +y (toward the top net) is up the screen.
"""
import math
import random

import pygame

from render import logos
from render.figures import Figures, goalie_palette, goalie_pose, skater_palette, skater_pose, yaw_index

W, H = 768, 672
SCALE = 8.25                       # px per foot: the 85 ft rink is 701 px wide
MARGIN_FT = 14.0                   # stands drawn past the end boards
FIG_H = 60                         # a skater's height on screen, px
GOALIE_H = 64
ICE = (233, 241, 248)
RED, BLUE = (200, 30, 40), (24, 70, 190)
CREASE = (150, 200, 245)
BOARD, KICK = (246, 246, 242), (232, 190, 40)
TEXT = (245, 245, 245)
P_RING = [(255, 214, 40), (90, 220, 255)]
SPONSORS = ["FRONT PAGE SPORTS", "GLACIER WATER", "NORTHERN RAIL", "HARBOR BANK", "PUCK & PINT",
            "BREAKAWAY BURGERS", "COLD SNAP COLA", "IRONWOOD TOOLS", "LAKESIDE AUTO", "SUMMIT RADIO"]


FIGS = None


def _shared_figures():
    """One preloaded figure bank per process: later games reuse its strips and sprite cache."""
    global FIGS
    FIGS = Figures()
    FIGS.preload()
    return FIGS


def half_width_at(rink, y):
    iy = rink.hl - rink.cr
    if abs(y) <= iy:
        return rink.hw
    dy = abs(y) - iy
    if dy >= rink.cr:
        return 0.0
    return rink.hw - rink.cr + math.sqrt(rink.cr ** 2 - dy ** 2)


class Arena:
    def __init__(self, rink, crowd_colors=((60, 70, 110), (150, 40, 40)), seed=7, center=None):
        self.rink = rink
        self.center = center                    # a team dict: its logo at center ice (else our emblem)
        self.figs = FIGS if FIGS is not None else _shared_figures()
        self.font = pygame.font.Font(None, 22)
        self.small = pygame.font.Font(None, 18)
        self.big = pygame.font.Font(None, 72)
        self.mid = pygame.font.Font(None, 40)
        self.cam_y = 0.0
        self.shake = 0.0
        self.markers = False
        self.top_ft = rink.hl + MARGIN_FT
        self.surf = self._prerender(crowd_colors, seed)

    # ----- coordinates ------------------------------------------------------------------------------
    def rx(self, x):
        return W / 2 + x * SCALE

    def ry(self, y):
        return (self.top_ft - y) * SCALE

    def to_screen(self, x, y, z=0.0):
        top = self.ry(self.cam_y) - H / 2
        return self.rx(x) + self._sx, self.ry(y) - top - z * SCALE * 0.82 + self._sy

    # ----- the static rink ------------------------------------------------------------------------------
    def _prerender(self, crowd_colors, seed):
        r = self.rink
        rng = random.Random(seed)
        hh = int(2 * self.top_ft * SCALE)
        s = pygame.Surface((W, hh))
        s.fill((22, 24, 34))
        # crowd: tiers of seats with people in team and neutral colours
        palette = list(crowd_colors) + [(200, 200, 200), (40, 40, 50), (180, 150, 110), (90, 120, 160)]
        for y in range(0, hh, 7):
            for x in range(0, W, 6):
                if rng.random() < 0.82:
                    c = rng.choice(palette)
                    k = 0.55 + 0.35 * rng.random()
                    pygame.draw.circle(s, tuple(int(v * k) for v in c), (x + rng.randint(0, 2), y + rng.randint(0, 2)), 2)
        rect = pygame.Rect(int(self.rx(-r.hw)), int(self.ry(r.hl)), int(2 * r.hw * SCALE), int(2 * r.hl * SCALE))
        rad = int(r.cr * SCALE)
        # glass (a pale band), boards, kick plate
        pygame.draw.rect(s, (70, 84, 104), rect.inflate(46, 46), border_radius=rad + 23)
        pygame.draw.rect(s, (120, 140, 160), rect.inflate(40, 40), border_radius=rad + 20, width=3)
        pygame.draw.rect(s, BOARD, rect.inflate(26, 26), border_radius=rad + 13)
        pygame.draw.rect(s, KICK, rect.inflate(10, 10), border_radius=rad + 5)
        # ad panels on the side boards
        f = pygame.font.Font(None, 20)
        for side in (-1, 1):
            x0 = rect.left - 12 if side < 0 else rect.right + 1
            y = rect.top + rad + 10
            i = 0 if side < 0 else 5
            while y < rect.bottom - rad - 60:
                name = SPONSORS[i % len(SPONSORS)]
                panel = pygame.Rect(x0, y, 11, 70)
                pygame.draw.rect(s, (30, 60, 120) if i % 2 else (160, 30, 40), panel)
                txt = pygame.transform.rotate(f.render(name[:9], True, (250, 250, 250)), 90 * side)
                s.blit(txt, txt.get_rect(center=panel.center))
                y += 90
                i += 1
        # ice with a faint texture and skate scratches
        ice = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(ice, ICE + (255,), ice.get_rect(), border_radius=rad)
        mask = pygame.mask.from_surface(ice)
        for _ in range(9000):
            x, y = rng.randrange(rect.w), rng.randrange(rect.h)
            if mask.get_at((x, y)):
                v = rng.randint(-10, 6)
                ice.set_at((x, y), (min(255, ICE[0] + v), min(255, ICE[1] + v), min(255, ICE[2] + v), 255))
        for _ in range(260):
            x, y = rng.randrange(rect.w), rng.randrange(rect.h)
            a = rng.uniform(0, math.pi)
            L = rng.uniform(8, 40)
            end = (x + math.cos(a) * L, y + math.sin(a) * L)
            if mask.get_at((x, y)) and 0 <= end[0] < rect.w and 0 <= end[1] < rect.h and mask.get_at((int(end[0]), int(end[1]))):
                pygame.draw.aaline(ice, (210, 222, 234, 255), (x, y), end)
        s.blit(ice, rect.topleft)
        self._markings(s)
        # soft arena lighting: brighter mid-ice, darker ends
        shade = pygame.Surface((W, hh), pygame.SRCALPHA)
        for i in range(0, hh, 4):
            d = abs(i - hh / 2) / (hh / 2)
            pygame.draw.rect(shade, (0, 0, 20, int(38 * d * d)), (0, i, W, 4))
        s.blit(shade, (0, 0))
        return s.convert() if pygame.display.get_surface() else s

    def _hline(self, s, y, color, width_ft):
        hw = half_width_at(self.rink, y)
        if hw <= 0:
            return
        w = max(2, int(round(width_ft * SCALE)))
        pygame.draw.line(s, color, (self.rx(-hw) + 2, self.ry(y)), (self.rx(hw) - 2, self.ry(y)), w)

    def _circle(self, s, x, y, rad_ft, color, width=2):
        pygame.draw.circle(s, color, (int(self.rx(x)), int(self.ry(y))), int(rad_ft * SCALE), width)

    def _markings(self, s):
        r = self.rink
        self._hline(s, 0.0, RED, 1.0)
        for b in (r.blue_line, -r.blue_line):
            self._hline(s, b, BLUE, 1.0)
        for g in (r.goal_line, -r.goal_line):
            self._hline(s, g, RED, 0.25)
        self._circle(s, 0, 0, 15, BLUE, 3)
        # center logo: the home team's (render/logos.py), or our league's emblem
        c = (int(self.rx(0)), int(self.ry(0)))
        pygame.draw.circle(s, (250, 250, 252), c, int(6.5 * SCALE))
        pygame.draw.circle(s, BLUE, c, int(6.5 * SCALE), 4)
        pygame.draw.circle(s, RED, c, int(5.3 * SCALE), 2)
        if self.center is not None:
            img = logos.logo(self.center, int(9.6 * SCALE)).copy()
            img.set_alpha(215)                  # painted under the ice surface
            s.blit(img, img.get_rect(center=c))
        else:
            lf = pygame.font.Font(None, 46)
            t = lf.render("FPHL", True, BLUE)
            s.blit(t, t.get_rect(center=c))
        for sx in (-22, 22):
            for sy in (69, -69):
                self._circle(s, sx, sy, 15, RED, 2)
                pygame.draw.circle(s, RED, (int(self.rx(sx)), int(self.ry(sy))), int(1.0 * SCALE))
                for hx in (-1, 1):                     # hash marks
                    for hy in (-1, 1):
                        x0 = self.rx(sx + hx * 15)
                        pygame.draw.line(s, RED, (x0, self.ry(sy + hy * 2)), (x0 + hx * 2.0 * SCALE, self.ry(sy + hy * 2)), 2)
            for sy in (20, -20):
                pygame.draw.circle(s, RED, (int(self.rx(sx)), int(self.ry(sy))), int(1.0 * SCALE))
        for sign, g in r.nets():
            pts = [(self.rx(math.cos(a) * r.crease), self.ry(g - sign * math.sin(a) * r.crease))
                   for a in [i * math.pi / 24 for i in range(25)]]
            pygame.draw.polygon(s, CREASE, pts)
            pygame.draw.lines(s, RED, False, pts, 2)
            # trapezoid behind the net
            for side in (-1, 1):
                pygame.draw.line(s, RED, (self.rx(side * 11), self.ry(g)), (self.rx(side * 14), self.ry(sign * r.hl)), 2)

    # ----- dynamic pieces ------------------------------------------------------------------------------------
    def draw_net(self, s, sign):
        r = self.rink
        x0, x1, y0, y1 = r.net_box(sign)
        g = sign * r.goal_line
        back = y1 if sign > 0 else y0
        mouth_l, mouth_r = self.to_screen(x0, g), self.to_screen(x1, g)
        back_l, back_r = self.to_screen(x0, back), self.to_screen(x1, back)
        top = r.net_h
        tl, tr = self.to_screen(x0, g, top), self.to_screen(x1, g, top)
        btl, btr = self.to_screen(x0, back, top * 0.6), self.to_screen(x1, back, top * 0.6)
        mesh = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.polygon(mesh, (230, 230, 235, 150), [tl, tr, btr, btl])
        pygame.draw.polygon(mesh, (220, 220, 228, 120), [btl, btr, back_r, back_l])
        for k in range(1, 8):
            u = k / 8
            a = (tl[0] + (tr[0] - tl[0]) * u, tl[1])
            b = (btl[0] + (btr[0] - btl[0]) * u, btl[1])
            pygame.draw.line(mesh, (170, 170, 180, 160), a, b, 1)
        s.blit(mesh, (0, 0))
        for a, b in ((mouth_l, tl), (mouth_r, tr), (tl, tr)):
            pygame.draw.line(s, RED, a, b, 4)
        pygame.draw.line(s, (180, 30, 36), back_l, back_r, 3)

    def draw_skater(self, s, sk, team, controlled_by=None, celebrating=False, carrying=False):
        pose, frame = skater_pose(sk, celebrating)
        yaw = yaw_index(sk.facing)
        key = ("sk", team.idx)
        pal = skater_palette(team.color, team.trim, team.accent, sk.number % 3)
        img, (fx, fy) = self.figs.sprite(pose, frame, yaw, pal, key, FIG_H)
        sx, sy = self.to_screen(sk.x, sk.y)
        # shadow + ice reflection
        pygame.draw.ellipse(s, (150, 165, 185), (sx - 13, sy - 4, 26, 9))
        refl = pygame.transform.flip(img, False, True)
        refl.set_alpha(34)
        s.blit(refl, (sx - fx, sy - (img.get_height() - fy)))
        if controlled_by is not None:
            # P1 a solid ring, P2 a double ring: told apart by shape, not only colour
            pygame.draw.ellipse(s, P_RING[controlled_by], (sx - 17, sy - 6, 34, 12), 3)
            if controlled_by == 1:
                pygame.draw.ellipse(s, P_RING[1], (sx - 22, sy - 8, 44, 16), 2)
        s.blit(img, (sx - fx, sy - fy))          # (the stick is part of the sprite: it follows every pose)
        if self.markers:
            self._marker(s, team.idx, sx, sy - fy - 6, team.color)

    def _marker(self, s, idx, x, y, color):
        """Colour-blind aid: home = circle, away = triangle, outlined so the shape reads on any ice."""
        if idx == 0:
            pygame.draw.circle(s, (0, 0, 0), (int(x), int(y)), 6)
            pygame.draw.circle(s, color, (int(x), int(y)), 4)
        else:
            pts = [(x, y - 6), (x - 6, y + 5), (x + 6, y + 5)]
            pygame.draw.polygon(s, (0, 0, 0), pts)
            pygame.draw.polygon(s, color, [(x, y - 3), (x - 3.5, y + 3), (x + 3.5, y + 3)])

    def draw_goalie(self, s, g, team):
        pose, frame = goalie_pose(g)
        yaw = yaw_index(g.facing)
        pal = goalie_palette(team.color, team.trim, team.accent)
        img, (fx, fy) = self.figs.sprite(pose, frame, yaw, pal, ("g", team.idx), GOALIE_H)
        sx, sy = self.to_screen(g.x, g.y)
        pygame.draw.ellipse(s, (150, 165, 185), (sx - 16, sy - 5, 32, 10))
        s.blit(img, (sx - fx, sy - fy))

    def draw_puck(self, s, p):
        x, y = self.to_screen(p.x, p.y)
        if not p.in_net:
            pygame.draw.ellipse(s, (120, 130, 150), (x - 5, y - 2, 10, 5))
        px, py = self.to_screen(p.x, p.y, p.z)
        if p.speed > 50 and p.carrier is None and not p.in_net:
            ux, uy = -p.vx / p.speed, p.vy / p.speed
            for k in range(1, 5):
                pygame.draw.circle(s, (90, 90, 110), (int(px + ux * k * 5), int(py + uy * k * 5)), max(1, 4 - k))
        pygame.draw.ellipse(s, (12, 12, 14), (px - 5, py - 4, 10, 7))
        pygame.draw.ellipse(s, (60, 60, 66), (px - 4, py - 4, 8, 3))

    # ----- the frame -------------------------------------------------------------------------------------------
    def draw(self, s, game, fx=None, hud=None, replay=False):
        self.cam_y = game.camera.y if getattr(game, "camera", None) else 0.0
        self._sx = self._sy = 0
        self.figs.begin_frame()
        if fx is not None and fx.shake > 0:
            self._sx = random.uniform(-fx.shake, fx.shake)
            self._sy = random.uniform(-fx.shake, fx.shake)
        top = self.ry(self.cam_y) - H / 2
        s.fill((22, 24, 34))
        s.blit(self.surf, (self._sx, self._sy), pygame.Rect(0, int(top), W, H))
        items = [(self.rink.goal_line + 2, 0, "net", 1), (-self.rink.goal_line + 2, 0, "net", -1),
                 (game.puck.y - 0.01, 2, "puck", game.puck)]
        celebrating = None
        if game.phase == "GOAL":
            celebrating = getattr(game, "message_team", None)
        ctrl = {}
        for i, h in enumerate(game.humans() if hasattr(game, "humans") else []):
            c = game.ctrl.get(h)
            if c is not None:
                ctrl[id(c)] = i
        for tm in game.teams:
            items.append((tm.goalie.y, 1, "goalie", (tm.goalie, tm)))
            items.extend((sk.y, 1, "skater", (sk, tm)) for sk in tm.skaters)
        for _, _, kind, obj in sorted(items, key=lambda it: (-it[0], it[1])):
            if kind == "net":
                self.draw_net(s, obj)
            elif kind == "puck":
                self.draw_puck(s, obj)
            elif kind == "goalie":
                self.draw_goalie(s, *obj)
            else:
                sk, tm = obj
                self.draw_skater(s, sk, tm, ctrl.get(id(sk)), celebrating == tm.idx, game.puck.carrier is sk)
        if fx is not None:
            fx.draw(s, self)
        if hud is not None:
            hud.draw(s, game, self, replay)
