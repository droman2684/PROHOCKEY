"""Vertical rink renderer for the 256x224 canvas (placeholder art, all original; M5 replaces it).

World feet -> canvas pixels at SCALE px/ft; +y (toward the top net) is up-screen. The camera
scrolls vertically only: the 85 ft width fills the screen with the boards at the edges.
Draw order is far-to-near (higher y first) so nearer skaters overlap farther ones.
"""
import math

import pygame

W, H = 256, 224
SCALE = 2.75                       # px per foot: 85 ft -> 234 px, leaving room for the boards
HUD_H = 18
VIEW_H = H - HUD_H

ICE = (232, 242, 250)
ICE_SHADE = (214, 230, 244)
STANDS = (28, 32, 52)
STANDS_DOT = (46, 52, 80)
BOARD = (250, 250, 250)
KICK = (236, 196, 40)
RED = (204, 34, 44)
BLUE = (30, 80, 200)
CREASE = (150, 196, 240)
NET = (190, 196, 206)
SHADOW = (150, 164, 186)
HOME = (24, 92, 190)
HOME_TRIM = (250, 250, 250)
AWAY = (24, 110, 64)
AWAY_PAD = (240, 240, 232)
SKIN = (232, 190, 150)
STICK = (120, 80, 40)
BLADE = (30, 30, 30)
TEXT = (245, 245, 245)


def half_width_at(rink, y):
    """Rink half-width at height y (narrower in the rounded corners)."""
    iy = rink.hl - rink.cr
    if abs(y) <= iy:
        return rink.hw
    dy = abs(y) - iy
    if dy >= rink.cr:
        return 0.0
    return rink.hw - rink.cr + math.sqrt(rink.cr ** 2 - dy ** 2)


class RinkView:
    def __init__(self, rink):
        self.rink = rink
        self.font = pygame.font.Font(None, 14)
        self.big = pygame.font.Font(None, 40)
        self.mid = pygame.font.Font(None, 20)
        self.cam_y = 0.0

    # ----- coordinates -------------------------------------------------------------------
    def sx(self, x):
        return W / 2 + x * SCALE

    def sy(self, y):
        return VIEW_H / 2 - (y - self.cam_y) * SCALE

    def pt(self, x, y):
        return int(round(self.sx(x))), int(round(self.sy(y)))

    # ----- rink ----------------------------------------------------------------------------
    def draw_rink(self, surf):
        r = self.rink
        surf.fill(STANDS)
        for yy in range(0, VIEW_H, 6):                       # crowd texture, scrolls with the camera
            off = int(self.cam_y * SCALE) % 6
            for xx in range(2 + (yy // 6) % 2 * 3, W, 6):
                surf.set_at((xx, (yy + off) % VIEW_H), STANDS_DOT)
        x0, y0 = self.pt(-r.hw, r.hl)
        rect = pygame.Rect(x0, y0, int(2 * r.hw * SCALE), int(2 * r.hl * SCALE))
        rad = int(r.cr * SCALE)
        pygame.draw.rect(surf, KICK, rect.inflate(6, 6), border_radius=rad + 3)
        pygame.draw.rect(surf, BOARD, rect.inflate(3, 3), border_radius=rad + 2)
        pygame.draw.rect(surf, ICE, rect, border_radius=rad)
        # gentle ice shading bands (flood marks)
        for k in range(-90, 91, 30):
            hw = half_width_at(r, k) - 4
            if hw > 0:
                pygame.draw.line(surf, ICE_SHADE, self.pt(-hw, k), self.pt(hw, k), 1)
        # lines
        self._hline(surf, 0.0, RED, 1.0, dashed=True)
        for b in (r.blue_line, -r.blue_line):
            self._hline(surf, b, BLUE, 1.0)
        for g in (r.goal_line, -r.goal_line):
            self._hline(surf, g, RED, 0.17)
        # circles and dots
        pygame.draw.circle(surf, BLUE, self.pt(0, 0), int(15 * SCALE), 1)
        pygame.draw.circle(surf, BLUE, self.pt(0, 0), 2)
        for sx_ in (-22, 22):
            for sy_ in (69, -69):
                pygame.draw.circle(surf, RED, self.pt(sx_, sy_), int(15 * SCALE), 1)
                pygame.draw.circle(surf, RED, self.pt(sx_, sy_), 2)
            for sy_ in (20, -20):
                pygame.draw.circle(surf, RED, self.pt(sx_, sy_), 2)
        # creases and nets
        for sign, g in r.nets():
            pts = [self.pt(math.cos(a) * r.crease, g - sign * math.sin(a) * r.crease)
                   for a in [i * math.pi / 16 for i in range(17)]]
            pygame.draw.polygon(surf, CREASE, pts)
            pygame.draw.lines(surf, RED, False, pts, 1)

    def _hline(self, surf, y, color, width_ft, dashed=False):
        hw = half_width_at(self.rink, y)
        if hw <= 0:
            return
        w = max(1, int(round(width_ft * SCALE)))
        a, b = self.pt(-hw, y), self.pt(hw, y)
        if not dashed:
            pygame.draw.line(surf, color, a, b, w)
            return
        x = a[0]
        while x < b[0]:
            pygame.draw.line(surf, color, (x, a[1]), (min(x + 6, b[0]), a[1]), w)
            x += 9

    def draw_net(self, surf, sign):
        x0, x1, y0, y1 = self.rink.net_box(sign)
        a, b = self.pt(x0, y1), self.pt(x1, y0)
        rect = pygame.Rect(a[0], a[1], b[0] - a[0], b[1] - a[1])
        pygame.draw.rect(surf, NET, rect)
        for xx in range(rect.left + 2, rect.right, 3):                   # mesh
            pygame.draw.line(surf, (160, 166, 178), (xx, rect.top), (xx, rect.bottom))
        pygame.draw.rect(surf, RED, rect, 1)
        # the crossbar sits at 4 ft: draw it lifted toward the viewer as a bright bar
        lip = self.pt(0, sign * self.rink.goal_line)[1]
        pygame.draw.line(surf, RED, (rect.left, lip - 3), (rect.right, lip - 3), 2)
        pygame.draw.line(surf, RED, (rect.left, lip - 3), (rect.left, lip), 2)
        pygame.draw.line(surf, RED, (rect.right, lip - 3), (rect.right, lip), 2)

    # ----- actors ----------------------------------------------------------------------------
    def draw_skater(self, surf, s, carrying=False, winding=False, color=HOME, trim=HOME_TRIM, controlled=False):
        cx, cy = self.pt(s.x, s.y)
        if controlled:                                                    # your skater: a ring on the ice
            pygame.draw.ellipse(surf, (255, 210, 40), (cx - 7, cy - 2, 15, 6), 1)
        if getattr(s, "down_ticks", 0):                                   # flattened: lying on the ice
            fx = math.cos(math.atan2(s.vy, s.vx) if s.speed > 1 else s.facing)
            pygame.draw.ellipse(surf, SHADOW, (cx - 7, cy - 1, 15, 4))
            pygame.draw.ellipse(surf, color, (cx - 6, cy - 5, 12, 6))
            pygame.draw.circle(surf, (20, 20, 30), (cx + (5 if fx >= 0 else -5), cy - 3), 3)
            return
        pygame.draw.ellipse(surf, SHADOW, (cx - 5, cy - 1, 11, 4))
        phase = math.sin(s.stride * 0.9) if s.speed > 1.5 else 0.0
        fx, fy = math.cos(s.facing), -math.sin(s.facing)                 # screen-space facing
        # legs: two skates scissoring along the direction of travel
        for side in (-1, 1):
            lx = cx + side * 2 + int(fx * phase * 2 * side)
            ly = cy - 1 + int(fy * phase * 2 * side)
            pygame.draw.line(surf, (40, 40, 40), (lx, ly - 5), (lx, ly), 2)
        body = pygame.Rect(cx - 4, cy - 13, 9, 9)
        pygame.draw.ellipse(surf, color, body)
        pygame.draw.line(surf, trim, (body.left + 1, body.centery + 2), (body.right - 2, body.centery + 2), 1)
        pygame.draw.circle(surf, (20, 20, 30), (cx, cy - 15), 3)                # helmet
        pygame.draw.circle(surf, SKIN, (cx + int(fx * 1.5), cy - 15 + int(fy * 1.5)), 1)
        # stick: from the hands toward the blade; drawn back over the shoulder while winding up
        hx, hy = cx + int(fx * 3), cy - 8 + int(fy * 3)
        if winding:
            bx, by = cx - int(fx * 9) + int(-fy * 4), cy - 14 - int(fy * 9)
        else:
            bx, by = cx + int(fx * 9), cy - 3 + int(fy * 9)
        pygame.draw.line(surf, STICK, (hx, hy), (bx, by), 1)
        pygame.draw.line(surf, BLADE, (bx, by), (bx + int(-fy * 2), by + int(fx * 2)), 2)
        if s.burst_left:
            pygame.draw.line(surf, (255, 255, 255), (cx - int(fx * 8), cy - 6 - int(fy * 8)),
                             (cx - int(fx * 13), cy - 6 - int(fy * 13)), 1)

    def draw_goalie(self, surf, g, color=AWAY):
        cx, cy = self.pt(g.x, g.y)
        pygame.draw.ellipse(surf, SHADOW, (cx - 7, cy - 1, 15, 4))
        wide = g.pose in ("save", "cover")
        pad_w = 7 if wide else 4
        for side in (-1, 1):                                              # leg pads
            pygame.draw.rect(surf, AWAY_PAD, (cx + side * pad_w - 2, cy - 7, 4, 7))
        body = pygame.Rect(cx - 6, cy - 16, 12, 11)
        pygame.draw.ellipse(surf, color, body)
        pygame.draw.rect(surf, AWAY_PAD, (cx - 9 if not wide else cx - 11, cy - 13, 4, 4))   # blocker
        pygame.draw.circle(surf, (120, 70, 30), (cx + 8 if not wide else cx + 10, cy - 12), 3)  # glove
        pygame.draw.circle(surf, AWAY_PAD, (cx, cy - 18), 3)                   # mask
        pygame.draw.line(surf, STICK, (cx - 3, cy - 6), (cx - 2, cy + 1), 2)

    def draw_puck(self, surf, p):
        gx, gy = self.pt(p.x, p.y)
        if p.in_net:
            pygame.draw.ellipse(surf, (20, 20, 20), (gx - 2, gy - 1, 4, 3))
            return
        pygame.draw.ellipse(surf, SHADOW, (gx - 2, gy, 5, 2))
        lift = int(p.z * SCALE * 0.9)
        pygame.draw.ellipse(surf, (10, 10, 10), (gx - 2, gy - 1 - lift, 4, 3))
        if p.speed > 55 and not p.carrier:                                # streak on hard shots
            ux, uy = -p.vx / p.speed, p.vy / p.speed
            pygame.draw.line(surf, (110, 110, 130), (gx, gy - lift), (gx + int(ux * 6), gy - lift + int(uy * 6)), 1)

    # ----- frame -------------------------------------------------------------------------------
    def draw(self, surf, drill):
        self.cam_y = drill.camera.y if getattr(drill, "camera", None) else 0.0
        view = surf.subsurface((0, 0, W, VIEW_H))
        self.draw_rink(view)
        items = [(self.rink.goal_line + 1, "net", 1), (-self.rink.goal_line + 1, "net", -1),
                 (drill.goalie.y, "goalie", drill.goalie), (drill.skater.y, "skater", drill.skater),
                 (drill.puck.y + 0.01, "puck", drill.puck)]
        for _, kind, obj in sorted(items, key=lambda it: -it[0]):
            if kind == "net":
                self.draw_net(view, obj)
            elif kind == "goalie":
                self.draw_goalie(view, obj)
            elif kind == "skater":
                self.draw_skater(view, obj, drill.puck.carrier is obj, obj.winding)
            else:
                self.draw_puck(view, obj)
        self.draw_hud(surf, drill)

    def draw_hud(self, surf, drill):
        pygame.draw.rect(surf, (12, 14, 24), (0, VIEW_H, W, HUD_H))
        pygame.draw.line(surf, KICK, (0, VIEW_H), (W, VIEW_H), 1)
        st = drill.stats
        pct = f"{st['saves'] / st['shots']:.3f}".lstrip("0") if st["shots"] else "---"
        txt = f"SHOTS {st['shots']}   GOALS {st['goals']}   SV% {pct}"
        surf.blit(self.font.render(txt, True, TEXT), (4, VIEW_H + 4))
        if drill.charge is not None:                                      # slap-shot charge meter
            t = drill.t.stick
            k = min(1.0, drill.charge / t.slap_full_charge)
            pygame.draw.rect(surf, (60, 60, 70), (190, VIEW_H + 5, 60, 8))
            col = (240, 200, 40) if drill.charge >= t.slap_min_charge else (160, 200, 255)
            pygame.draw.rect(surf, col, (190, VIEW_H + 5, int(60 * k), 8))
        elif drill.last_shot:
            kind, sp = drill.last_shot
            mph = sp * 0.6818
            surf.blit(self.font.render(f"{kind.upper()} {mph:.0f} MPH", True, (170, 190, 220)), (182, VIEW_H + 4))
        if drill.message:
            f = self.big if drill.message.startswith("GOAL") else self.mid
            img = f.render(drill.message, True, (255, 230, 60) if drill.message.startswith("GOAL") else TEXT)
            sh = f.render(drill.message, True, (0, 0, 0))
            r = img.get_rect(center=(W // 2, VIEW_H // 2 - 20))
            surf.blit(sh, r.move(2, 2))
            surf.blit(img, r)


    # ----- full game (M2/M3) ------------------------------------------------------------------
    def draw_game(self, surf, game):
        self.cam_y = game.camera.y if getattr(game, "camera", None) else 0.0
        view = surf.subsurface((0, 0, W, VIEW_H))
        self.draw_rink(view)
        items = [(self.rink.goal_line + 1, 0, "net", 1), (-self.rink.goal_line + 1, 0, "net", -1),
                 (game.puck.y + 0.01, 1, "puck", game.puck)]
        for tm in game.teams:
            items.append((tm.goalie.y, 2, "goalie", tm.goalie))
            items.extend((s.y, 3, "skater", s) for s in tm.skaters)
        for _, _, kind, obj in sorted(items, key=lambda it: (-it[0], it[1])):
            if kind == "net":
                self.draw_net(view, obj)
            elif kind == "puck":
                self.draw_puck(view, obj)
            elif kind == "goalie":
                tm = game.teams[obj.team]
                self.draw_goalie(view, obj, color=_shade(tm.color, 0.75))
            else:
                tm = game.teams[obj.team]
                self.draw_skater(view, obj, game.puck.carrier is obj, obj.winding, tm.color,
                                 HOME_TRIM, obj is game.controlled and game.human is not None)
        self.draw_scoreboard(surf, game)

    def draw_scoreboard(self, surf, game):
        pygame.draw.rect(surf, (12, 14, 24), (0, VIEW_H, W, HUD_H))
        pygame.draw.line(surf, KICK, (0, VIEW_H), (W, VIEW_H), 1)
        a, b = game.teams
        x = 4
        for tm in (a, b):
            pygame.draw.rect(surf, tm.color, (x, VIEW_H + 5, 6, 8))
            img = self.font.render(f"{tm.abbr} {tm.score}", True, TEXT)
            surf.blit(img, (x + 9, VIEW_H + 4))
            x += 13 + img.get_width() + 8
        per = self.font.render(f"{game.period_name()}  {game.clock_text()}", True, (255, 230, 120))
        surf.blit(per, (x + 4, VIEW_H + 4))
        sog = self.font.render(f"SOG {a.shots}-{b.shots}", True, (170, 190, 220))
        if game.charge is not None:
            t = game.t.stick
            k = min(1.0, game.charge / t.slap_full_charge)
            pygame.draw.rect(surf, (60, 60, 70), (W - 64, VIEW_H + 5, 60, 8))
            col = (240, 200, 40) if game.charge >= t.slap_min_charge else (160, 200, 255)
            pygame.draw.rect(surf, col, (W - 64, VIEW_H + 5, int(60 * k), 8))
        else:
            surf.blit(sog, (W - sog.get_width() - 4, VIEW_H + 4))
        if game.message:
            msg = game.message
            goal = msg.startswith("GOAL")
            if goal and getattr(game, "message_team", None) is not None:
                msg = f"GOAL!  {game.teams[game.message_team].abbr}"
            if game.phase == "FINAL":
                msg = f"FINAL  {a.abbr} {a.score} - {b.abbr} {b.score}"
            f = self.big if goal else self.mid
            img = f.render(msg, True, (255, 230, 60) if goal else TEXT)
            sh = f.render(msg, True, (0, 0, 0))
            r = img.get_rect(center=(W // 2, VIEW_H // 2 - 20))
            surf.blit(sh, r.move(2, 2))
            surf.blit(img, r)
        if game.phase == "FACEOFF":
            img = self.mid.render("FACEOFF", True, TEXT)
            surf.blit(img, img.get_rect(center=(W // 2, 14)))


def _shade(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)
