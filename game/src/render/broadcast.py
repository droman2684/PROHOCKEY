"""Broadcast HUD (M5): a scorebug, power-play clock, shots, name tags, charge meters, and
banner stings for goals, penalties and stoppages. Reads the game; never changes it."""
import pygame

from render import logos

TEXT = (245, 245, 245)
PANEL = (14, 16, 26)


def _panel(s, rect, alpha=215, radius=8):
    p = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(p, PANEL + (alpha,), p.get_rect(), border_radius=radius)
    s.blit(p, rect.topleft)


class Broadcast:
    def __init__(self, large=False):
        k = 1.3 if large else 1.0                     # M9 accessibility: large text
        self.f = pygame.font.Font(None, int(26 * k))
        self.fs = pygame.font.Font(None, int(20 * k))
        self.fb = pygame.font.Font(None, 80)
        self.fm = pygame.font.Font(None, 40)
        self.tick = 0

    def draw(self, s, g, arena, replay=False):
        self.tick += 1
        self._scorebug(s, g)
        if not replay:
            self._tags(s, g, arena)
            self._banner(s, g)
        if replay and (self.tick // 20) % 2 == 0:
            r = pygame.Rect(s.get_width() - 130, 14, 110, 32)
            pygame.draw.rect(s, (200, 20, 30), r, border_radius=6)
            t = self.f.render("REPLAY", True, TEXT)
            s.blit(t, t.get_rect(center=r.center))

    def _scorebug(self, s, g):
        k = self.f.get_height() / 18.0
        r = pygame.Rect(12, 10, int(318 * min(1.25, k)), int(62 * min(1.25, k)))
        _panel(s, r)
        y = r.top + 6
        for tm in g.teams:
            data = getattr(tm, "data", None)
            if isinstance(data, dict) and "colors" in data:
                s.blit(logos.logo(data, 22), (r.left + 3, y))
            else:
                pygame.draw.rect(s, tm.color, (r.left + 8, y + 2, 8, 20), border_radius=2)
            s.blit(self.f.render(tm.abbr, True, TEXT), (r.left + 28, y + 2))
            sc = self.f.render(str(tm.score), True, (255, 230, 120))
            s.blit(sc, (r.left + 98 - sc.get_width(), y + 2))
            sog = self.fs.render(f"SOG {tm.shots}", True, (160, 175, 200))
            s.blit(sog, (r.left + 108, y + 5))
            y += 26
        box = pygame.Rect(r.left + 176, r.top + 6, 134, 50)
        pygame.draw.rect(s, (30, 34, 50), box, border_radius=6)
        per = self.f.render(g.period_name(), True, (255, 230, 120))
        s.blit(per, (box.left + 10, box.top + 6))
        clk = self.f.render(g.clock_text(), True, TEXT)
        s.blit(clk, (box.right - clk.get_width() - 10, box.top + 6))
        st = self._strength(g)
        if st:
            t = self.fs.render(st, True, (255, 200, 90))
            s.blit(t, (box.left + 10, box.top + 30))
        if g.phase == "SHOOTOUT" and g.shootout:
            res = g.shootout["results"]
            for i, tm in enumerate(g.teams):
                for k, ok in enumerate(res[i]):
                    pygame.draw.circle(s, (80, 220, 90) if ok else (220, 60, 60), (r.left + 140 + k * 10, r.top + 16 + i * 26), 4)

    def _strength(self, g):
        for tm in g.teams:
            if tm.boxed:
                left = min(b[1] for b in tm.boxed)
                other = g.teams[1 - tm.idx]
                if len(other.skaters) > len(tm.skaters):
                    m, sec = int(left) // 60, int(left) % 60
                    return f"PP {other.abbr} {m}:{sec:02d}"
        return ""

    def _tags(self, s, g, arena):
        humans = g.humans() if hasattr(g, "humans") else []
        for i, h in enumerate(humans):
            sk = g.ctrl.get(h)
            if sk is None:
                continue
            x, y = arena.to_screen(sk.x, sk.y)
            name = g.name_of(sk).split()[-1].upper()
            t = self.fs.render(f"#{sk.number} {name}", True, TEXT)
            bg = pygame.Rect(0, 0, t.get_width() + 8, t.get_height() + 2)
            bg.midtop = (x, y + 8)
            _panel(s, bg, 170, 4)
            s.blit(t, (bg.left + 4, bg.top + 1))
            ch = g.charges.get(h)
            if ch is not None:
                k = min(1.0, ch / g.t.stick.slap_full_charge)
                bar = pygame.Rect(x - 22, y - 70, 44, 7)
                pygame.draw.rect(s, (40, 40, 50), bar)
                col = (240, 200, 40) if ch >= g.t.stick.slap_min_charge else (160, 200, 255)
                pygame.draw.rect(s, col, (bar.left, bar.top, int(bar.w * k), bar.h))

    def _banner(self, s, g):
        msg = g.message
        W = s.get_width()
        if g.phase == "FACEOFF" and not msg:
            msg = "FACEOFF"
        if not msg:
            return
        if msg.startswith("GOAL") and getattr(g, "message_team", None) is not None:
            tm = g.teams[g.message_team]
            band = pygame.Rect(0, 230, W, 130)
            p = pygame.Surface(band.size, pygame.SRCALPHA)
            p.fill(tm.color + (215,))
            s.blit(p, band.topleft)
            pygame.draw.rect(s, tm.trim, (0, band.top, W, 6))
            pygame.draw.rect(s, tm.trim, (0, band.bottom - 6, W, 6))
            t = self.fb.render(f"GOAL!  {tm.abbr}", True, TEXT)
            s.blit(self.fb.render(f"GOAL!  {tm.abbr}", True, (0, 0, 0)), t.get_rect(center=(W // 2 + 3, band.top + 48)))
            s.blit(t, t.get_rect(center=(W // 2, band.top + 45)))
            if g.goals_log:
                per, clk, abbr, scorer, assists, kind = g.goals_log[-1]
                line = scorer.upper() + ("  (" + ", ".join(a.split()[-1] for a in assists) + ")" if assists else "") + \
                    ("  POWER PLAY" if kind == "PP" else "")
                t2 = self.f.render(line, True, TEXT)
                s.blit(t2, t2.get_rect(center=(W // 2, band.top + 96)))
            return
        if g.phase == "FINAL":
            a, b = g.teams
            msg = f"FINAL   {a.abbr} {a.score}  -  {b.abbr} {b.score}" + ("  (SO)" if g.shootout else "")
        t = self.fm.render(msg, True, TEXT)
        r = t.get_rect(center=(W // 2, 120))
        _panel(s, r.inflate(36, 18), 220)
        s.blit(t, r)
