"""Our own front end (M6): title, main menu, exhibition setup, controls, pause and postgame.
Nothing here follows NHL '94's menus (user direction). Each screen: handle(actions) -> event
string or None, draw(surface). Actions: up/down/left/right/a/b/c/start/back."""
import math

import pygame

from engine import options as opt
from hockey import boxscore
from hockey import league as lg
from render import logos

W, H = 768, 672
BG, PANEL, HI = (12, 16, 30), (24, 30, 52), (255, 214, 40)
TEXT, DIM = (240, 242, 248), (140, 150, 175)


class Fonts:
    def __init__(self):
        self.huge = pygame.font.Font(None, 96)
        self.big = pygame.font.Font(None, 56)
        self.mid = pygame.font.Font(None, 34)
        self.sm = pygame.font.Font(None, 24)
        self.xs = pygame.font.Font(None, 20)


def _ice_backdrop(s, t):
    s.fill(BG)
    for i in range(0, H, 3):
        k = 0.5 + 0.5 * math.sin(i * 0.02 + t * 0.01)
        pygame.draw.line(s, (16 + int(10 * k), 22 + int(14 * k), 44 + int(20 * k)), (0, i), (W, i))
    for x in range(-200, W + 200, 48):                    # sweeping stick-blade stripes
        pygame.draw.line(s, (30, 40, 70), (x + (t % 48), 0), (x - 300 + (t % 48), H), 2)


def _text(s, f, txt, pos, color=TEXT, center=False, shadow=True):
    img = f.render(txt, True, color)
    r = img.get_rect(center=pos) if center else img.get_rect(topleft=pos)
    if shadow:
        s.blit(f.render(txt, True, (0, 0, 0)), r.move(2, 2))
    s.blit(img, r)
    return r


class Title:
    def __init__(self, fonts):
        self.f, self.t = fonts, 0

    def handle(self, acts):
        if acts & {"start", "a", "c"}:
            return "menu"
        return None

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.mid, "FRONT PAGE SPORTS", (W // 2, 200), DIM, center=True)
        _text(s, self.f.huge, "HOCKEY PRO", (W // 2, 270), TEXT, center=True)
        pygame.draw.line(s, HI, (180, 320), (W - 180, 320), 3)
        if (self.t // 30) % 2 == 0:
            _text(s, self.f.mid, "PRESS START", (W // 2, 460), HI, center=True)
        _text(s, self.f.xs, "An original game. Player names and Front Page Hockey League teams are fictional.",
              (W // 2, 630), DIM, center=True, shadow=False)


class ListMenu:
    def __init__(self, fonts, title, items, events):
        self.f, self.title, self.items, self.events = fonts, title, items, events
        self.i, self.t = 0, 0

    def handle(self, acts):
        if "up" in acts:
            self.i = (self.i - 1) % len(self.items)
        if "down" in acts:
            self.i = (self.i + 1) % len(self.items)
        if acts & {"a", "c", "start"}:
            return self.events[self.i]
        if "back" in acts or "b" in acts:
            return self.events[-1] if self.events[-1] in ("resume", "title") else None
        return None

    def draw(self, s, overlay=False):
        self.t += 1
        if overlay:
            shade = pygame.Surface((W, H), pygame.SRCALPHA)
            shade.fill((0, 0, 10, 170))
            s.blit(shade, (0, 0))
        else:
            _ice_backdrop(s, self.t)
        _text(s, self.f.big, self.title, (W // 2, 170), TEXT, center=True)
        for k, item in enumerate(self.items):
            col = HI if k == self.i else TEXT
            r = _text(s, self.f.mid, item, (W // 2, 270 + k * 52), col, center=True)
            if k == self.i:
                pygame.draw.polygon(s, HI, [(r.left - 26, r.centery - 9), (r.left - 26, r.centery + 9), (r.left - 12, r.centery)])


class Setup:
    """Exhibition setup: teams, who plays, period length, difficulty and the rules."""

    def __init__(self, fonts, opts, league):
        self.f, self.o, self.league = fonts, opts, league
        self.ids = [t["id"] for t in league["teams"]]
        self.rows = ["league", "home", "away", "players", "period", "difficulty", "offsides", "icing", "penalties",
                     "overtime", "line_changes", "replays", "sound", "START GAME", "BACK"]
        self.i, self.t = 0, 0

    def _team(self, key):
        return lg.team_by_id(self.league, self.o[key])

    def label(self, row):
        o = self.o
        if row == "league":
            return "LEAGUE", lg.LEAGUES.get(o["league"], lg.LEAGUES["fphl"])[1]
        if row in ("home", "away"):
            tm = self._team(row)
            return ("HOME" if row == "home" else "AWAY"), f"{tm['city']} {tm['name']}"
        if row == "players":
            return "PLAYERS", opt.PLAYERS[o["players"]]
        if row == "period":
            return "PERIOD LENGTH", opt.PERIODS[o["period"]][0]
        if row == "difficulty":
            return "DIFFICULTY", opt.DIFFS[o["difficulty"]].upper()
        if row == "overtime":
            return "OVERTIME", opt.OT[o["overtime"]][0]
        if row in ("offsides", "icing", "penalties", "line_changes", "replays", "sound"):
            return row.replace("_", " ").upper(), "ON" if o[row] else "OFF"
        return row, ""

    def _cycle(self, row, d):
        o = self.o
        if row == "league":
            keys = list(lg.LEAGUES)
            o["league"] = keys[(keys.index(o["league"]) + d) % len(keys)] if o["league"] in keys else keys[0]
            self.league = lg.load(which=o["league"])
            lg.fit_teams(o, self.league)
            self.ids = [t["id"] for t in self.league["teams"]]
        elif row in ("home", "away"):
            i = self.ids.index(o[row])
            other = o["away" if row == "home" else "home"]
            i = (i + d) % len(self.ids)
            if self.ids[i] == other:
                i = (i + d) % len(self.ids)
            o[row] = self.ids[i]
        elif row == "players":
            o[row] = (o[row] + d) % len(opt.PLAYERS)
        elif row == "period":
            o[row] = (o[row] + d) % len(opt.PERIODS)
        elif row == "difficulty":
            o[row] = (o[row] + d) % len(opt.DIFFS)
        elif row == "overtime":
            o[row] = (o[row] + d) % len(opt.OT)
        elif row in ("offsides", "icing", "penalties", "line_changes", "replays", "sound"):
            o[row] = not o[row]

    def handle(self, acts):
        row = self.rows[self.i]
        if "up" in acts:
            self.i = (self.i - 1) % len(self.rows)
        if "down" in acts:
            self.i = (self.i + 1) % len(self.rows)
        if "left" in acts:
            self._cycle(row, -1)
        if "right" in acts:
            self._cycle(row, 1)
        if acts & {"a", "c", "start"}:
            if row == "START GAME" or "start" in acts:
                return "start"
            if row == "BACK":
                return "menu"
            self._cycle(row, 1)
        if "back" in acts:
            return "menu"
        return None

    def _card(self, s, key, x):
        tm = self._team(key)
        c = tuple(tm["colors"]["home"])
        r = pygame.Rect(x, 70, 330, 110)
        pygame.draw.rect(s, PANEL, r, border_radius=10)
        pygame.draw.rect(s, c, (r.left, r.top, 14, r.h), border_top_left_radius=10, border_bottom_left_radius=10)
        _text(s, self.f.xs, "HOME" if key == "home" else "AWAY", (r.left + 26, r.top + 10), DIM, shadow=False)
        s.blit(logos.logo(tm, 76), (r.right - 86, r.top + 17))
        city = self.f.mid if self.f.mid.size(tm["city"].upper())[0] <= r.w - 120 else self.f.sm
        _text(s, city, tm["city"].upper(), (r.left + 26, r.top + 30))
        acc = tuple(tm["colors"]["accent"])
        if sum(acc) < 240:                                   # too dark on the card: use the trim colour
            acc = tuple(tm["colors"]["trim"])
        if sum(acc) < 240:                                   # still too dark: plain text
            acc = TEXT
        _text(s, self.f.sm, tm["name"].upper(), (r.left + 26, r.top + 60), acc)
        sk = [p for p in tm["players"] if p["pos"] != "G"]
        ovr = sum(sum(p["ratings"].values()) / len(p["ratings"]) for p in sk) / len(sk)
        g = max((p for p in tm["players"] if p["pos"] == "G"), key=lambda p: sum(p["ratings"].values()))
        gov = sum(g["ratings"].values()) / len(g["ratings"])
        _text(s, self.f.xs, f"SKATERS {ovr:.0f}   GOAL {gov:.0f}", (r.left + 26, r.top + 86), DIM, shadow=False)

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.big, "EXHIBITION", (W // 2, 38), TEXT, center=True)
        self._card(s, "home", 40)
        self._card(s, "away", W - 370)
        _text(s, self.f.mid, "VS", (W // 2, 125), HI, center=True)
        y = 200
        for k, row in enumerate(self.rows):
            sel = k == self.i
            if row in ("START GAME", "BACK"):
                _text(s, self.f.mid, row, (W // 2, y + 14), HI if sel else TEXT, center=True)
                y += 36
                continue
            name, val = self.label(row)
            if sel:
                pygame.draw.rect(s, (40, 50, 86), (90, y - 3, W - 180, 30), border_radius=6)
            _text(s, self.f.sm, name, (110, y + 2), HI if sel else DIM, shadow=False)
            shown = f"<  {val}  >" if sel else val
            _text(s, self.f.sm, shown, (W // 2 + 170, y + 12), TEXT, center=True, shadow=False)
            y += 29


class Controls:
    def __init__(self, fonts):
        self.f, self.t = fonts, 0

    def handle(self, acts):
        if acts & {"a", "b", "c", "start", "back"}:
            return "back"
        return None

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.big, "CONTROLS", (W // 2, 50), TEXT, center=True)
        rows = [("", "OFFENSE", "DEFENSE"), ("A", "SPEED BURST", "POKE CHECK"), ("B", "PASS (CONTROL FOLLOWS)", "SWITCH SKATER"),
                ("C", "SHOOT: TAP WRIST / HOLD SLAP", "BODY CHECK"), ("", "C WHILE A PASS COMES: ONE-TIMER", ""),
                ("", "FACEOFF: B OR C RIGHT AFTER THE DROP", "")]
        y = 110
        for a, o, d in rows:
            _text(s, self.f.sm, a, (80, y), HI, shadow=False)
            _text(s, self.f.sm, o, (120, y), TEXT, shadow=False)
            _text(s, self.f.sm, d, (520, y), TEXT, shadow=False)
            y += 34
        y += 20
        keys = [("1 PLAYER", "MOVE: ARROWS / WASD    A: J or Z    B: K or X    C: L or C    START: ENTER"),
                ("2P - PLAYER 1", "MOVE: WASD    A: J    B: K    C: L    START: ENTER"),
                ("2P - PLAYER 2", "MOVE: ARROWS    A: ,    B: .    C: /    START: RIGHT SHIFT"),
                ("CONTROLLERS", "GENESIS A-B-C = X / A / B FACE BUTTONS; LEFT STICK OR D-PAD; P2 USES PAD 2"),
                ("ANY TIME", "ESC: PAUSE MENU    F12: SCREENSHOT")]
        for head, line in keys:
            _text(s, self.f.sm, head, (60, y), HI, shadow=False)
            _text(s, self.f.xs, line, (60, y + 24), TEXT, shadow=False)
            y += 62
        _text(s, self.f.sm, "PRESS ANY BUTTON", (W // 2, 640), DIM, center=True, shadow=False)


class PostGame:
    """Final score, three stars, team stats, scoring summary, then each team's players."""

    def __init__(self, fonts, game):
        self.f, self.g = fonts, game
        self.page, self.t = 0, 0
        self.stars = boxscore.three_stars(game)
        self.lines = [boxscore.team_line(game, tm) for tm in game.teams]

    def handle(self, acts):
        if "left" in acts:
            self.page = (self.page - 1) % 3
        if "right" in acts:
            self.page = (self.page + 1) % 3
        if acts & {"a", "c", "start", "back"}:
            return "menu"
        return None

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        g = self.g
        a, b = g.teams
        so = "  (SO)" if g.shootout else "  (OT)" if g.overtime else ""
        _text(s, self.f.mid, "FINAL" + so, (W // 2, 26), DIM, center=True)
        for k, tm in enumerate((a, b)):
            x = 170 if k == 0 else W - 170
            pygame.draw.rect(s, tm.color, (x - 120, 50, 240, 8), border_radius=3)
            _text(s, self.f.sm, tm.name.upper(), (x, 76), TEXT, center=True)
            _text(s, self.f.huge, str(tm.score), (x, 130), HI, center=True)
        _text(s, self.f.xs, "LEFT / RIGHT: MORE STATS     A: CONTINUE", (W // 2, 650), DIM, center=True, shadow=False)
        if self.page == 0:
            self._summary(s)
        else:
            self._players(s, g.teams[self.page - 1])

    def _summary(self, s):
        y = 180
        _text(s, self.f.sm, "THREE STARS", (60, y), HI)
        for k, st in enumerate(self.stars):
            _text(s, self.f.sm, f"{'*' * (k + 1):3s} {st['name']}  ({st['team']})  {st['line']}", (60, y + 30 + k * 26), TEXT, shadow=False)
        y = 310
        heads = ["", "SHOTS", "HITS", "PIM", "PP", "FO"]
        for i, h in enumerate(heads):
            _text(s, self.f.xs, h, (60 + i * 110, y), DIM, shadow=False)
        for k, ln in enumerate(self.lines):
            vals = [ln["abbr"], ln["shots"], ln["hits"], ln["pim"], ln["pp"], ln["faceoffs"]]
            for i, v in enumerate(vals):
                _text(s, self.f.sm, str(v), (60 + i * 110, y + 24 + k * 26), TEXT, shadow=False)
        y = 400
        _text(s, self.f.sm, "SCORING", (60, y), HI)
        for k, (per, clk, abbr, scorer, assists, kind) in enumerate(self.g.goals_log[-8:]):
            ast = ", ".join(x.split()[-1] for x in assists) if assists else "unassisted"
            line = f"{per:3s} {clk:>5s}  {abbr}  {scorer}" + (f" ({ast})" if kind != "SO" else "") + (f"  {kind}" if kind else "")
            _text(s, self.f.xs, line, (60, y + 28 + k * 22), TEXT, shadow=False)

    def _players(self, s, tm):
        y = 180
        cols = [("#", 50), ("PLAYER", 90), ("POS", 300), ("G", 350), ("A", 390), ("PTS", 430), ("+/-", 480),
                ("SOG", 530), ("HIT", 580), ("PIM", 630), ("TOI", 680)]
        _text(s, self.f.sm, tm.name.upper(), (50, y - 2), tm.color)
        y += 30
        for h, x in cols:
            _text(s, self.f.xs, h, (x, y), DIM, shadow=False)
        rows = boxscore.skater_rows(self.g, tm)
        for k, r in enumerate(rows[:16]):
            vals = [r["num"], r["name"], r["pos"], r["g"], r["a"], r["pts"], r["pm"], r["sog"], r["hits"], r["pim"], r["toi"]]
            for (h, x), v in zip(cols, vals):
                _text(s, self.f.xs, str(v), (x, y + 22 + k * 21), TEXT, shadow=False)
        gr = boxscore.goalie_row(self.g, tm)
        yy = y + 22 + 16 * 21 + 10
        _text(s, self.f.xs, f"G  #{gr['num']} {gr['name']}   SA {gr['sa']}  GA {gr['ga']}  SV {gr['sv']}  SV% {gr['svpct']}",
              (50, yy), HI, shadow=False)


class OptionsScreen:
    """M9: display, sound, accessibility and assists, plus keyboard remapping."""

    def __init__(self, fonts, opts):
        self.f, self.o = fonts, opts
        self.rows = ["fullscreen", "volume", "game_speed", "auto_switch", "aim_assist", "team_markers", "large_text",
                     "REMAP KEYBOARD", "RESET CONTROLS", "BACK"]
        self.i, self.t = 0, 0

    def label(self, row):
        o = self.o
        if row == "volume":
            return "VOLUME", f"{o['volume'] * 10}%"
        if row == "game_speed":
            return "GAME SPEED", opt.SPEEDS[o["game_speed"]][0]
        names = {"fullscreen": "FULLSCREEN (F11)", "auto_switch": "AUTO-SWITCH ON DEFENSE", "aim_assist": "AIM ASSIST",
                 "team_markers": "TEAM SHAPE MARKERS", "large_text": "LARGE TEXT"}
        return names[row], "ON" if o[row] else "OFF"

    def handle(self, acts):
        row = self.rows[self.i]
        if "up" in acts:
            self.i = (self.i - 1) % len(self.rows)
        if "down" in acts:
            self.i = (self.i + 1) % len(self.rows)
        for d, key in ((-1, "left"), (1, "right")):
            if key in acts and row not in ("REMAP KEYBOARD", "RESET CONTROLS", "BACK"):
                self._change(row, d)
        if acts & {"a", "c", "start"}:
            if row == "BACK":
                return "back"
            if row == "REMAP KEYBOARD":
                return "remap"
            if row == "RESET CONTROLS":
                return "reset_controls"
            self._change(row, 1)
        if acts & {"b", "back"}:
            return "back"
        return None

    def _change(self, row, d):
        o = self.o
        if row == "volume":
            o["volume"] = max(0, min(10, o["volume"] + d))
        elif row == "game_speed":
            o["game_speed"] = (o["game_speed"] + d) % len(opt.SPEEDS)
        else:
            o[row] = not o[row]

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.big, "OPTIONS", (W // 2, 60), TEXT, center=True)
        y = 140
        for k, row in enumerate(self.rows):
            sel = k == self.i
            if row in ("REMAP KEYBOARD", "RESET CONTROLS", "BACK"):
                _text(s, self.f.mid, row, (W // 2, y + 14), HI if sel else TEXT, center=True)
                y += 44
                continue
            name, val = self.label(row)
            if sel:
                pygame.draw.rect(s, (40, 50, 86), (90, y - 3, W - 180, 34), border_radius=6)
            _text(s, self.f.sm, name, (110, y + 5), HI if sel else DIM, shadow=False)
            _text(s, self.f.sm, f"<  {val}  >" if sel else val, (W // 2 + 170, y + 14), TEXT, center=True, shadow=False)
            y += 42


class RemapScreen:
    """Pick an action, then press the key to use for it. Saved to saves/controls.json."""

    def __init__(self, fonts, bindings):
        from engine.controls import ACTIONS, LABELS
        self.f, self.b = fonts, bindings
        self.actions, self.labels = ACTIONS, LABELS
        self.i, self.t, self.waiting, self.msg = 0, 0, False, ""

    def key(self, name):
        """A raw key name while waiting for one."""
        if not self.waiting:
            return
        ok, self.msg = self.b.bind("keyboard", self.actions[self.i], name)
        self.waiting = False
        if ok:
            self.b.save()

    def handle(self, acts):
        if self.waiting:
            return None
        if "up" in acts:
            self.i = (self.i - 1) % (len(self.actions) + 1)
        if "down" in acts:
            self.i = (self.i + 1) % (len(self.actions) + 1)
        if acts & {"a", "c", "start"}:
            if self.i == len(self.actions):
                return "back"
            self.waiting, self.msg = True, "PRESS THE NEW KEY"
        if "back" in acts:
            return "back"
        return None

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.big, "REMAP KEYBOARD", (W // 2, 50), TEXT, center=True)
        y = 120
        for k, a in enumerate(self.actions + ["BACK"]):
            sel = k == self.i
            if a == "BACK":
                _text(s, self.f.mid, "BACK", (W // 2, y + 20), HI if sel else TEXT, center=True)
                break
            if sel:
                pygame.draw.rect(s, (40, 50, 86), (90, y - 3, W - 180, 34), border_radius=6)
            _text(s, self.f.sm, self.labels.get(a, a.upper()), (110, y + 5), HI if sel else DIM, shadow=False)
            keys = ", ".join(n.upper() for n in self.b.keys(a))
            _text(s, self.f.sm, "..." if sel and self.waiting else keys, (W // 2 + 150, y + 14), TEXT, center=True, shadow=False)
            y += 44
        if self.msg:
            _text(s, self.f.sm, self.msg, (W // 2, 620), HI, center=True)
