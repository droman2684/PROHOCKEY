"""Season and franchise screens (M7/M8): the hub, tables, bracket, lines, transactions, and the
offseason (awards, re-signing, draft, free agency). Our own design.

LeagueUI.handle(acts) returns None, "exit", or ("play", home, away) when the user's game should
be played in the engine; the app records it with franchise.finish_user_day and calls back().
"""
import pygame

from hockey import franchise as fr
from hockey import league as lg
from render import logos
from render.screens import BG, DIM, HI, PANEL, TEXT, _ice_backdrop, _text

W, H = 768, 672
ROWS_VISIBLE = 17


def _abbr(st, tid):
    return fr.team(st, tid)["abbr"] if tid else "FA"


class View:
    title = ""

    def handle(self, acts, ui):
        return None

    def draw(self, s, ui):
        pass


class MenuView(View):
    def __init__(self, title, items, header=None):
        self.title, self.items, self.header, self.i = title, items, header, 0

    def handle(self, acts, ui):
        items = self.items() if callable(self.items) else self.items
        if not items:
            return None
        if "up" in acts:
            self.i = (self.i - 1) % len(items)
        if "down" in acts:
            self.i = (self.i + 1) % len(items)
        self.i = min(self.i, len(items) - 1)
        if acts & {"a", "c", "start"}:
            return items[self.i][1]()
        if acts & {"b", "back"}:
            return ui.pop()
        return None

    def draw(self, s, ui):
        items = self.items() if callable(self.items) else self.items
        _text(s, ui.f.big, self.title, (W // 2, 36), TEXT, center=True)
        y = 80
        if self.header:
            for line in self.header():
                _text(s, ui.f.sm, line, (W // 2, y), DIM if y > 80 else HI, center=True, shadow=False)
                y += 26
        y += 14
        for k, (label, _) in enumerate(items):
            sel = k == self.i
            if sel:
                pygame.draw.rect(s, (40, 50, 86), (W // 2 - 200, y - 4, 400, 32), border_radius=6)
            _text(s, ui.f.mid, label, (W // 2, y + 12), HI if sel else TEXT, center=True)
            y += 38


class TableView(View):
    """Tabs (left/right) of columns + rows; A selects a row (if on_select)."""

    def __init__(self, title, tabs, on_select=None, footer="", on_start=None):
        self.title, self.tabs, self.on_select, self.footer, self.on_start = title, tabs, on_select, footer, on_start
        self.tab, self.i, self.top = 0, 0, 0
        self.marked = set()

    def _rows(self):
        name, cols, rows = self.tabs[self.tab]
        return cols, rows() if callable(rows) else rows

    def handle(self, acts, ui):
        cols, rows = self._rows()
        if "left" in acts and len(self.tabs) > 1:
            self.tab, self.i, self.top = (self.tab - 1) % len(self.tabs), 0, 0
        if "right" in acts and len(self.tabs) > 1:
            self.tab, self.i, self.top = (self.tab + 1) % len(self.tabs), 0, 0
        if "up" in acts:
            self.i = max(0, self.i - 1)
        if "down" in acts:
            self.i = min(max(0, len(rows) - 1), self.i + 1)
        if self.i < self.top:
            self.top = self.i
        if self.i >= self.top + ROWS_VISIBLE:
            self.top = self.i - ROWS_VISIBLE + 1
        if "start" in acts and self.on_start:
            return self.on_start()
        if acts & {"a", "c"} and self.on_select and rows:
            key = rows[min(self.i, len(rows) - 1)][0]
            return self.on_select(key)
        if acts & {"b", "back"}:
            return ui.pop()
        return None

    def draw(self, s, ui):
        cols, rows = self._rows()
        _text(s, ui.f.big, self.title, (W // 2, 30), TEXT, center=True)
        if len(self.tabs) > 1:
            width = sum(ui.f.sm.size(name)[0] + 26 for name, _, _ in self.tabs)
            if width > W - 120:
                name = self.tabs[self.tab][0]
                _text(s, ui.f.sm, f"<  {name}  ({self.tab + 1}/{len(self.tabs)})  >", (40, 64), HI, shadow=False)
            else:
                x = 40
                for k, (name, _, _) in enumerate(self.tabs):
                    r = _text(s, ui.f.sm, name, (x, 64), HI if k == self.tab else DIM, shadow=False)
                    x = r.right + 26
        y = 96
        for name, x, _w in cols:
            _text(s, ui.f.xs, name, (x, y), DIM, shadow=False)
        y += 24
        for k, row in enumerate(rows[self.top:self.top + ROWS_VISIBLE]):
            idx = self.top + k
            if idx == self.i and self.on_select:
                pygame.draw.rect(s, (40, 50, 86), (30, y - 3, W - 60, 25), border_radius=4)
            color = HI if row[0] in self.marked else TEXT
            for (name, x, w), v in zip(cols, row[1:]):
                txt = str(v)
                if w and len(txt) > w:
                    txt = txt[:w]
                _text(s, ui.f.xs, txt, (x, y + 2), color, shadow=False)
            y += 27
        if len(rows) > ROWS_VISIBLE:
            _text(s, ui.f.xs, f"{self.i + 1}/{len(rows)}", (W - 80, 70), DIM, shadow=False)
        foot = self.footer + ("   LEFT/RIGHT: TABS" if len(self.tabs) > 1 else "") + "   B: BACK"
        _text(s, ui.f.xs, foot, (W // 2, 648), DIM, center=True, shadow=False)
        if ui.flash:
            r = _text(s, ui.f.sm, ui.flash, (W // 2, 620), HI, center=True)
            _ = r


class MessageView(View):
    def __init__(self, title, lines, then=None):
        self.title, self.lines, self.then = title, lines, then

    def handle(self, acts, ui):
        if acts & {"a", "b", "c", "start", "back"}:
            ui.pop()
            return self.then() if self.then else None
        return None

    def draw(self, s, ui):
        _text(s, ui.f.big, self.title, (W // 2, 40), TEXT, center=True)
        y = 100
        for line in self.lines[:22]:
            _text(s, ui.f.sm, line, (70, y), TEXT, shadow=False)
            y += 24
        _text(s, ui.f.xs, "PRESS A TO CONTINUE", (W // 2, 648), DIM, center=True, shadow=False)


class BracketView(View):
    title = "PLAYOFFS"

    def handle(self, acts, ui):
        if acts & {"a", "b", "c", "start", "back"}:
            return ui.pop()
        return None

    def draw(self, s, ui):
        st = ui.st
        po = st["playoffs"]
        _text(s, ui.f.big, f"{st['year']} PLAYOFFS", (W // 2, 40), TEXT, center=True)
        if not po:
            _text(s, ui.f.mid, "THE PLAYOFFS HAVEN'T STARTED", (W // 2, 300), DIM, center=True)
            return
        rounds = po["rounds"] + ([po["series"]] if not po["champion"] else [])
        total = max(1, (len(po["seeds"]) - 1).bit_length())           # rounds in the whole bracket
        step = min(240, (W - 60) // total)
        bw = step - 30
        first = max(1, len(po["seeds"]) // 2)
        gap = min(90, 410 // first)                                   # 8 first-round series fit too
        bh = min(64, gap - 6)
        lh = bh // 2 - 4
        x = 30
        for r, rnd in enumerate(rounds):
            span = gap * (2 ** r)
            y = 100 + (span - gap) // 2
            for srs in rnd:
                box = pygame.Rect(x, y, bw, bh)
                pygame.draw.rect(s, PANEL, box, border_radius=6)
                for k, tid in enumerate((srs["hi"], srs["lo"])):
                    tm = fr.team(st, tid)
                    col = HI if srs["winner"] == tid else TEXT
                    ty = box.top + 4 + k * (bh // 2)
                    s.blit(logos.logo(tm, lh), (box.left + 6, ty))
                    _text(s, ui.f.xs if bh < 50 else ui.f.sm, tm["abbr"], (box.left + 10 + lh, ty), col, shadow=False)
                    _text(s, ui.f.xs if bh < 50 else ui.f.sm, str(srs["w"][k]), (box.right - 20, ty), col, shadow=False)
                y += span
            x += step
        if po["champion"]:
            tm = fr.team(st, po["champion"])
            _text(s, ui.f.mid, f"CHAMPIONS: {tm['city'].upper()} {tm['name'].upper()}", (W // 2, 560), HI, center=True)


class LeagueUI:
    def __init__(self, fonts, st):
        self.f, self.st = fonts, st
        self.stack = []
        self.flash = ""
        self.flash_t = 0
        self.t = 0
        self.pick = None             # trade/lines first selection
        self.stack.append(self._hub())

    # ----- navigation -----------------------------------------------------------------------------------
    def push(self, v):
        self.stack.append(v)

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop()
        return None

    def say(self, msg):
        self.flash, self.flash_t = msg, 150

    def save(self):
        fr.save(self.st)

    def handle(self, acts):
        self.t += 1
        if self.flash_t:
            self.flash_t -= 1
            if not self.flash_t:
                self.flash = ""
        ev = self.stack[-1].handle(acts, self)
        return ev

    def draw(self, s):
        _ice_backdrop(s, self.t)
        self.stack[-1].draw(s, self)
        if self.flash and not isinstance(self.stack[-1], TableView):
            _text(s, self.f.sm, self.flash, (W // 2, 620), HI, center=True)

    def back_from_game(self):
        """The app recorded the user's game; refresh."""
        self.save()
        self.say("GAME RECORDED - OTHER GAMES SIMULATED")
        self._after_progress()

    # ----- the hub ------------------------------------------------------------------------------------------
    def _header(self):
        st = self.st
        me = fr.team(st, st["user"])
        rec = fr.user_record(st)
        rank = [r["id"] for r in fr.standings(st)].index(st["user"]) + 1
        lines = [f"{me['city'].upper()} {me['name'].upper()}   {st['year']} {st['mode'].upper()}",
                 f"{rec['w']}-{rec['l']}-{rec['otl']}   {rec['pts']} PTS   {_ordinal(rank)} PLACE"]
        nxt = fr.user_game_today(st)
        if st["phase"] == "regular":
            lines.append(f"DAY {st['day'] + 1} OF {len(st['schedule'])}" +
                         (f"   NEXT: {_abbr(st, nxt[1])} at {_abbr(st, nxt[0])}" if nxt else ""))
        elif st["phase"] == "playoffs":
            s = fr.user_series(st)
            lines.append(f"PLAYOFFS ROUND {st['playoffs']['round']}" +
                         (f"   SERIES {_abbr(st, s['hi'])} {s['w'][0]}-{s['w'][1]} {_abbr(st, s['lo'])}" if s else "   (ELIMINATED / WAITING)"))
        else:
            ch = st["playoffs"]["champion"] if st.get("playoffs") else None
            if ch:
                lines.append(f"{st['year']} CHAMPIONS: {fr.team(st, ch)['abbr']}")
        if st["mode"] == "franchise":
            lines.append(f"PAYROLL ${fr.payroll(st, st['user']):.1f}M / CAP ${st['settings']['cap']:.1f}M")
        return lines

    def _hub(self):
        return MenuView("LEAGUE", self._hub_items, self._header)

    def _hub_items(self):
        st = self.st
        items = []
        ph = st["phase"]
        if ph in ("regular", "playoffs"):
            if fr.user_game_today(st):
                items.append(("PLAY NEXT GAME", self._play))
            items.append(("SIM NEXT DAY", self._sim_day))
            if ph == "regular":
                items.append(("SIM 7 DAYS", lambda: self._sim_days(7)))
                items.append(("SIM TO PLAYOFFS", self._sim_regular))
            else:
                items.append(("SIM PLAYOFFS", self._sim_playoffs))
        if ph == "offseason":
            items.append(("START OFFSEASON", self._offseason))
        if ph == "resign":
            items.append(("RE-SIGN PLAYERS", self._resign_view))
        if ph == "draft":
            items.append(("DRAFT", self._draft_view))
        if ph == "free_agency":
            items.append(("FREE AGENCY", self._fa_view))
            items.append(("START NEXT SEASON", self._next_season))
        items.append(("STANDINGS", self._standings))
        if st.get("playoffs"):
            items.append(("PLAYOFF BRACKET", lambda: self.push(BracketView())))
        items.append(("LEADERS", self._leaders))
        items.append(("MY TEAM", self._my_team))
        if st["mode"] == "franchise":
            items.append(("LINES", self._lines))
            if ph in ("regular", "playoffs", "free_agency", "offseason"):
                items.append(("TRANSACTIONS", self._transactions))
            items.append(("HISTORY & RECORDS", self._history))
        if st.get("awards"):
            items.append(("AWARDS", self._awards))
        items.append(("SAVE & EXIT", self._exit))
        return items

    def _exit(self):
        self.save()
        return "exit"

    def _after_progress(self):
        st = self.st
        if st["phase"] in ("done", "offseason") and st.get("awards") and not st.get("_shown_awards"):
            st["_shown_awards"] = st["year"]
            self._awards(champion=True)

    def _play(self):
        h, a = fr.user_game_today(self.st)
        return ("play", h, a)

    def _sim_day(self):
        fr.sim_day(self.st)
        self.save()
        self.say("DAY SIMULATED")
        self._after_progress()

    def _sim_days(self, n):
        for _ in range(n):
            if self.st["phase"] != "regular":
                break
            fr.sim_day(self.st)
        self.save()
        self.say(f"{n} DAYS SIMULATED")
        self._after_progress()

    def _sim_regular(self):
        fr.sim_to_end_of_regular(self.st)
        self.save()
        self.say("REGULAR SEASON COMPLETE - PLAYOFFS SET")
        self.push(BracketView())

    def _sim_playoffs(self):
        fr.sim_playoffs(self.st)
        self.save()
        self._after_progress()

    # ----- tables ---------------------------------------------------------------------------------------------
    def _standings(self):
        cols = [("TEAM", 50, 0), ("GP", 220, 0), ("W", 280, 0), ("L", 330, 0), ("OTL", 380, 0), ("PTS", 440, 0),
                ("GF", 510, 0), ("GA", 570, 0), ("DIFF", 630, 0), ("STRK", 690, 0)]

        def rows():
            out = []
            for k, r in enumerate(fr.standings(self.st)):
                tm = fr.team(self.st, r["id"])
                out.append([r["id"], f"{k + 1}. {tm['city']}", r["gp"], r["w"], r["l"], r["otl"], r["pts"], r["gf"], r["ga"],
                            f"{r['diff']:+d}", r["streak"]])
            return out
        self.push(TableView("STANDINGS", [("STANDINGS", cols, rows)]))

    def _leaders(self):
        st = self.st

        def board(key, pos=None, fmt="{:.0f}", min_gp=1):
            def rows():
                return [[pid, k + 1, name, _abbr(st, tid), fmt.format(v)]
                        for k, (v, name, tid, pid) in enumerate(fr.leaders(st, key, 15, pos=pos, min_gp=min_gp))]
            return rows
        cols = [("#", 50, 0), ("PLAYER", 90, 0), ("TEAM", 400, 0), ("", 520, 0)]
        gmin = max(1, len([r for r in st["results"] if not r.get("playoff")]) // 12)
        self.push(TableView("LEADERS", [("POINTS", cols, board("pts", "S")), ("GOALS", cols, board("g", "S")),
                                        ("ASSISTS", cols, board("a", "S")), ("PIM", cols, board("pim", "S")),
                                        ("SAVE %", cols, board("svpct", "G", "{:.3f}", gmin)),
                                        ("WINS", cols, board("w", "G"))]))

    def _my_team(self):
        st = self.st

        def rows():
            t = fr.team(st, st["user"])
            out = []
            for pid in t["roster"] + t["reserve"]:
                p = st["players"][pid]
                s = st["stats"].get(pid, {})
                where = "" if pid in t["roster"] else "R"
                inj = f"INJ {p['injury']}" if p["injury"] else ""
                if p["pos"] == "G":
                    sv = (s.get("sa", 0) - s.get("ga", 0)) / s["sa"] if s.get("sa") else 0
                    line = f"{s.get('gp', 0)} GP  {s.get('w', 0)}W  SV {sv:.3f}"
                else:
                    line = f"{s.get('gp', 0)} GP  {s.get('g', 0)}G {s.get('a', 0)}A  {s.get('pim', 0)} PIM"
                out.append([pid, p["number"], p["name"], p["pos"], p["age"], fr.overall(p), line,
                            f"${p['contract']['salary']:.1f}M x{p['contract']['years']}", where + inj])
            return out
        cols = [("#", 40, 0), ("PLAYER", 80, 18), ("POS", 250, 0), ("AGE", 300, 0), ("OVR", 345, 0), ("SEASON", 395, 0),
                ("CONTRACT", 600, 0), ("", 700, 0)]
        self.push(TableView("MY TEAM", [("ROSTER", cols, rows)]))

    def _awards(self, champion=False):
        st = self.st
        lines = []
        if st.get("playoffs") and st["playoffs"].get("champion"):
            tm = fr.team(st, st["playoffs"]["champion"])
            lines += [f"CHAMPIONS: {tm['city'].upper()} {tm['name'].upper()}", ""]
        for k, v in (st.get("awards") or {}).items():
            val = v["value"]
            shown = f"{val:.3f}" if isinstance(val, float) and val < 1 else f"{val:.0f}"
            lines.append(f"{k:16s} {v['name']} ({_abbr(st, v['team'])})  {shown}")
        if st["mode"] == "season" and st["phase"] == "done":
            lines += ["", "THE SEASON IS OVER. START A FRANCHISE TO KEEP GOING YEAR AFTER YEAR."]
        self.push(MessageView(f"{st['year']} AWARDS", lines))

    def _history(self):
        st = self.st
        lines = ["CHAMPIONS"]
        for h in st["history"][-10:]:
            mvp = h["awards"].get("MVP", {}).get("name", "-") if h.get("awards") else "-"
            lines.append(f"  {h['year']}  {_abbr(st, h['champion'])}   best record {_abbr(st, h['best_record'])} ({h['best_pts']} pts)   MVP {mvp}")
        lines += ["", "SINGLE-SEASON RECORDS"]
        for k, v in st["records"].items():
            lines.append(f"  {k:14s} {v['value']}  {v['name']} ({v['year']})")
        lines += ["", "CAREER POINTS"]
        for v, name, tid in fr.career_leaders(st, n=5):
            lines.append(f"  {v:4d}  {name} ({_abbr(st, tid)})")
        self.push(MessageView("HISTORY", lines))

    # ----- franchise: lines and transactions ----------------------------------------------------------------------
    def _roster_rows(self, tid, include_reserve=False, value=False):
        st = self.st
        t = fr.team(st, tid)
        out = []
        ids = t["roster"] + (t["reserve"] if include_reserve else [])
        order = {"C": 0, "LW": 1, "RW": 2, "LD": 3, "RD": 4, "G": 5}
        for pid in sorted(ids, key=lambda q: (order[st["players"][q]["pos"]], ids.index(q))):
            p = st["players"][pid]
            out.append([pid, p["pos"], p["number"], p["name"], p["age"], fr.overall(p),
                        f"{fr.trade_value(p):.0f}" if value else ("" if pid in t["roster"] else "RESERVE"),
                        f"${p['contract']['salary']:.1f}M", f"INJ {p['injury']}" if p["injury"] else ""])
        return out

    ROSTER_COLS = [("POS", 40, 0), ("#", 90, 0), ("PLAYER", 130, 20), ("AGE", 340, 0), ("OVR", 390, 0), ("", 440, 0),
                   ("SALARY", 540, 0), ("", 640, 0)]

    def _lines(self):
        self.pick = None
        view = TableView("LINES", [("DEPTH (TOP = 1ST LINE)", self.ROSTER_COLS, lambda: self._roster_rows(self.st["user"]))],
                         footer="A: PICK TWO PLAYERS OF A POSITION TO SWAP")

        def select(pid):
            st = self.st
            if self.pick is None:
                self.pick = pid
                view.marked = {pid}
                self.say(f"SWAP {st['players'][pid]['name']} WITH ...")
                return None
            a, self.pick = self.pick, None
            view.marked = set()
            if st["players"][a]["pos"] != st["players"][pid]["pos"]:
                self.say("PICK TWO PLAYERS OF THE SAME POSITION")
                return None
            fr.swap_depth(st, st["user"], a, pid)
            self.save()
            self.say("LINES UPDATED")
            return None
        view.on_select = select
        self.push(view)

    def _transactions(self):
        self.push(MenuView("TRANSACTIONS", [("TRADE", self._trade), ("FREE AGENTS", self._fa_view),
                                            ("CALL UP / SEND DOWN", self._updown), ("RELEASE A PLAYER", self._release)],
                           lambda: [f"CAP ROOM ${fr.cap_room(self.st, self.st['user']):.1f}M"]))

    def _updown(self):
        st = self.st

        def select(pid):
            t = fr.team(st, st["user"])
            ok, msg = fr.move_to_reserve(st, pid) if pid in t["roster"] else fr.call_up(st, pid)
            self.save()
            self.say(msg.upper())
        self.push(TableView("CALL UP / SEND DOWN", [("ROSTER + RESERVE", self.ROSTER_COLS,
                                                     lambda: self._roster_rows(st["user"], True))], select, "A: MOVE"))

    def _release(self):
        st = self.st
        armed = {}

        def select(pid):
            if armed.get("pid") != pid:
                armed["pid"] = pid
                self.say(f"PRESS A AGAIN TO RELEASE {st['players'][pid]['name'].upper()}")
                return None
            armed.clear()
            ok, msg = fr.release(st, pid)
            self.save()
            self.say(msg.upper())
        self.push(TableView("RELEASE", [("ROSTER + RESERVE", self.ROSTER_COLS, lambda: self._roster_rows(st["user"], True))],
                            select, "A: RELEASE (CONFIRM)"))

    def _trade(self):
        st = self.st
        deal = {"give": [], "get": [], "team": None}
        others = [t["id"] for t in st["teams"] if t["id"] != st["user"]]

        def give(pid):
            if pid in deal["give"]:
                deal["give"].remove(pid)
            elif len(deal["give"]) < 2:
                deal["give"].append(pid)
            mine.marked = set(deal["give"])
            self.say("OFFERING: " + ", ".join(st["players"][p]["name"] for p in deal["give"]) + "   START: CHOOSE A TEAM")

        def choose_team():
            if not deal["give"]:
                self.say("PICK AT LEAST ONE PLAYER TO OFFER")
                return None
            tabs = [(fr.team(st, tid)["abbr"], self.ROSTER_COLS, (lambda t=tid: self._roster_rows(t, False, True))) for tid in others]

            def take(pid):
                deal["get"] = [pid]
                ok, msg = fr.propose_trade(st, deal["give"], deal["get"])
                if ok:
                    self.save()
                    self.pop()
                    self.pop()
                self.say(msg.upper())
            self.push(TableView("TRADE: PICK A PLAYER TO GET", tabs, take, "A: PROPOSE (VALUE COLUMN = WHAT CPU THINKS)"))
            return None
        mine = TableView("TRADE: YOUR PLAYERS", [("OFFER UP TO 2", self.ROSTER_COLS, lambda: self._roster_rows(st["user"], True, True))],
                         give, "A: MARK   START: NEXT", on_start=choose_team)
        self.push(mine)

    def _fa_view(self):
        st = self.st

        def rows():
            out = []
            for pid in sorted(st["free_agents"], key=lambda q: -fr.overall(st["players"][q]))[:60]:
                p = st["players"][pid]
                out.append([pid, p["pos"], "", p["name"], p["age"], fr.overall(p), "", f"ASK ${fr.salary_ask(p):.2f}M", ""])
            return out

        def select(pid):
            ok, msg = fr.sign_free_agent(st, pid, years=2)
            self.save()
            self.say(msg.upper())
        self.push(TableView("FREE AGENTS", [("AVAILABLE", self.ROSTER_COLS, rows)], select,
                            "A: SIGN AT ASKING PRICE (2 YEARS)"))

    # ----- franchise: offseason --------------------------------------------------------------------------------------
    def _offseason(self):
        notes = fr.begin_offseason(self.st)
        self.save()
        self.push(MessageView("OFFSEASON: PLAYER CHANGES", notes[:20] or ["A quiet summer."], then=self._resign_view))

    def _resign_view(self):
        st = self.st
        keep = set()

        def rows():
            out = []
            for pid in fr.expiring(st, st["user"]):
                p = st["players"][pid]
                out.append([pid, p["pos"], p["number"], p["name"], p["age"], fr.overall(p),
                            "KEEP" if pid in keep else "", f"ASK ${fr.salary_ask(p):.2f}M", ""])
            return out
        view = TableView("RE-SIGN YOUR EXPIRING PLAYERS", [("EXPIRING", self.ROSTER_COLS, rows)], None,
                         "A: KEEP / LET GO   START: DONE")

        def toggle(pid):
            keep.symmetric_difference_update({pid})
            view.marked = set(keep)

        def done():
            fr.finish_resign(st, keep)
            self.save()
            self.pop()
            self._draft_view()
            return None
        view.on_select, view.on_start = toggle, done
        self.push(view)

    def _draft_view(self):
        st = self.st
        fr.draft_until_user(st)
        if st["phase"] != "draft":
            self.say("THE DRAFT IS OVER")
            self.save()
            return self._fa_view()

        def rows():
            out = []
            for pid in sorted(st["draft"]["pool"], key=lambda q: -st["players"][q]["scout"][1]):
                p = st["players"][pid]
                lo, hi = p["scout"]
                out.append([pid, p["pos"], "", p["name"], p["age"], fr.overall(p), f"POT {lo}-{hi}", "", ""])
            return out

        def pick(pid):
            fr.draft_pick(st, pid)
            self.say(f"YOU DRAFTED {st['players'][pid]['name'].upper()}")
            fr.draft_until_user(st)
            self.save()
            if st["phase"] != "draft":
                self.pop()
                self.push(MessageView("DRAFT COMPLETE", self._draft_summary(), then=self._fa_view))
            return None
        d = st["draft"]
        self.push(TableView(f"DRAFT - PICK {d['pick'] + 1}", [("PROSPECTS (SCOUTED POTENTIAL)", self.ROSTER_COLS, rows)],
                            pick, "A: DRAFT THIS PLAYER"))
        return None

    def _draft_summary(self):
        st = self.st
        return [f"#{n:2d} {_abbr(st, tid)}  {st['players'][pid]['name']} ({st['players'][pid]['pos']})"
                for n, tid, pid in st["draft"]["picks"][:22]]

    def _next_season(self):
        fr.finish_offseason(self.st)
        self.st.pop("_shown_awards", None)
        self.save()
        self.say(f"WELCOME TO THE {self.st['year']} SEASON")


def _ordinal(n):
    return f"{n}{'TH' if 10 <= n % 100 <= 20 else {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')}"


# ----- new league setup ----------------------------------------------------------------------------------------------
class NewLeague:
    """Pick your team and the league settings for a new season or franchise."""

    GAMES = [14, 28, 56, 84]
    SERIES = [1, 3, 5, 7]

    def __init__(self, fonts, mode, league, opts):
        self.f, self.mode, self.opts = fonts, mode, opts
        self.v = {"games": 1, "series": 2, "cap": True}
        self._use(league)
        self.rows = ["league", "team", "games", "playoff", "series", "cap", "START", "BACK"]
        self.i, self.t = 0, 0

    def _use(self, league):
        """Switch leagues: its teams, and playoff sizes that fit (16 of 32 by default, 4 of 8)."""
        self.league = league
        self.ids = [t["id"] for t in league["teams"]]
        home = self.opts.get("home")
        self.v["team"] = self.ids.index(home) if home in self.ids else 0
        self.PLAYOFF = [p for p in (4, 8, 16) if p <= len(self.ids) // 2] or [2]
        self.v["playoff"] = len(self.PLAYOFF) - 1 if len(self.ids) >= 32 else 0

    def handle(self, acts):
        row = self.rows[self.i]
        if "up" in acts:
            self.i = (self.i - 1) % len(self.rows)
        if "down" in acts:
            self.i = (self.i + 1) % len(self.rows)
        for d, key in ((-1, "left"), (1, "right")):
            if key in acts:
                if row == "league":
                    keys = list(lg.LEAGUES)
                    k = self.league.get("key", "fphl")
                    k = keys[(keys.index(k) + d) % len(keys)] if k in keys else keys[0]
                    self.opts["league"] = k
                    self._use(lg.load(which=k))
                    lg.fit_teams(self.opts, self.league)
                elif row == "team":
                    self.v["team"] = (self.v["team"] + d) % len(self.ids)
                elif row == "games":
                    self.v["games"] = (self.v["games"] + d) % len(self.GAMES)
                elif row == "playoff":
                    self.v["playoff"] = (self.v["playoff"] + d) % len(self.PLAYOFF)
                elif row == "series":
                    self.v["series"] = (self.v["series"] + d) % len(self.SERIES)
                elif row == "cap":
                    self.v["cap"] = not self.v["cap"]
        if acts & {"a", "c", "start"}:
            if row == "START" or "start" in acts:
                return "create"
            if row == "BACK":
                return "back"
        if "back" in acts or "b" in acts:
            return "back"
        return None

    def settings(self):
        return {"games_per_team": self.GAMES[self.v["games"]], "playoff_teams": self.PLAYOFF[self.v["playoff"]],
                "series_len": self.SERIES[self.v["series"]], "cap_on": self.v["cap"]}

    def team_id(self):
        return self.ids[self.v["team"]]

    def draw(self, s):
        self.t += 1
        _ice_backdrop(s, self.t)
        _text(s, self.f.big, f"NEW {self.mode.upper()}", (W // 2, 50), TEXT, center=True)
        tm = self.league["teams"][self.v["team"]]
        labels = {"league": ("LEAGUE", lg.LEAGUES.get(self.league.get("key", "fphl"), ("", "LEAGUE"))[1]),
                  "team": ("YOUR TEAM", f"{tm['city']} {tm['name']}"),
                  "games": ("GAMES PER TEAM", str(self.GAMES[self.v["games"]])),
                  "playoff": ("PLAYOFF TEAMS", str(self.PLAYOFF[self.v["playoff"]])),
                  "series": ("SERIES LENGTH", f"BEST OF {self.SERIES[self.v['series']]}"),
                  "cap": ("SALARY CAP", "ON" if self.v["cap"] else "OFF")}
        y = 140
        for k, row in enumerate(self.rows):
            sel = k == self.i
            if row in ("START", "BACK"):
                _text(s, self.f.mid, row, (W // 2, y + 20), HI if sel else TEXT, center=True)
                y += 46
                continue
            if row == "cap" and self.mode == "season":
                y += 0
            name, val = labels[row]
            if sel:
                pygame.draw.rect(s, (40, 50, 86), (110, y - 4, W - 220, 36), border_radius=6)
            _text(s, self.f.sm, name, (130, y + 4), HI if sel else DIM, shadow=False)
            _text(s, self.f.mid, f"<  {val}  >" if sel else val, (W // 2 + 120, y + 14), TEXT, center=True, shadow=False)
            y += 50
        pygame.draw.rect(s, tuple(tm["colors"]["home"]), (110, 100, W - 220, 8), border_radius=3)
        s.blit(logos.logo(tm, 64), (W - 100, 30))
        _ = BG
