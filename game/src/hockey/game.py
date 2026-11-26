"""A full hockey game: N skaters + a goalie per side (2-on-2 for M2, 5-on-5 for M3/M4).

Phases: FACEOFF -> LIVE -> GOAL / WHISTLE -> FACEOFF ...; the clock runs only while LIVE;
at 0:00 -> INTERMISSION (teams swap ends) or, after regulation, FINAL / OVERTIME / SHOOTOUT.

M4 adds: rosters and lines from data/league.json, fatigue and line changes (at stoppages and on
the fly), offsides, icing, minor penalties with power plays, sudden-death OT and a shootout,
ratings wired into the sim, difficulty levels, and per-player stats.

Control (classic 3-button) for each human's skater:
  offense: A burst, B pass (control follows the pass), C shoot (tap wrist / hold slap);
           C while a pass is on its way to you = one-timer.
  defense: A poke check, B switch to the skater nearest the puck, C body check.
Everyone else is driven by ai/skater_ai.py. Pure logic: no pygame. Deterministic per seed+inputs.
"""
import math
import random
from collections import deque

from ai import skater_ai
from hockey import league as lg
from hockey.goalie import Goalie
from hockey.puck import Puck
from hockey.rink import Rink
from hockey.skater import Skater

FACEOFF, LIVE, GOAL, WHISTLE, INTERMISSION, FINAL = "FACEOFF", "LIVE", "GOAL", "WHISTLE", "INTERMISSION", "FINAL"
SHOOTOUT = "SHOOTOUT"
POSITIONS = {5: ["C", "LW", "RW", "LD", "RD"], 4: ["C", "W", "LD", "RD"], 3: ["C", "LD", "RD"], 2: ["F", "D"], 1: ["F"]}
DOTS = [(0.0, 0.0)] + [(sx, sy) for sx in (-22.0, 22.0) for sy in (69.0, -69.0, 20.0, -20.0)]
ORDINAL = {1: "1ST", 2: "2ND", 3: "3RD"}
DEFAULT_TEAMS = ("hbr", "nth")


def blank_stats():
    return {"g": 0, "a": 0, "sog": 0, "hits": 0, "pim": 0, "pm": 0, "toi": 0}


class Team:
    def __init__(self, idx, data, attack, cpu_delta=0):
        self.idx, self.data = idx, data
        self.name = f"{data['city']} {data['name']}"
        self.abbr = data["abbr"]
        c = data["colors"]
        self.color, self.trim, self.accent = tuple(c["home"]), tuple(c["trim"]), tuple(c["accent"])
        self.attack = attack                     # +1 attacks the top net, -1 the bottom
        self.score = self.shots = 0
        self.so_goals = 0
        self.period_goals = {}
        self.skaters, self.goalie = [], None     # skaters = the ones on the ice now
        self.roster = []                         # every dressed skater (Skater objects)
        self.fwd_lines, self.d_pairs = [], []
        self.fline = self.dpair = 0
        self.boxed = []                          # [skater, seconds left, kind]
        self.penalties = 0
        self.cpu_delta = cpu_delta


class Game:
    def __init__(self, t, seed=1, n=5, human=0, period_seconds=None, teams=None, difficulty="normal",
                 rules=None, human2=None, league=None, assists=None):
        self.t = t
        self.rng = random.Random(seed)
        self.rink = Rink(t)
        self.n = n
        self.human = human                       # P1's team index, or None (CPU vs CPU)
        self.human2 = human2                     # P2's team index (versus), or None
        self.difficulty = t.difficulty[difficulty]
        self.difficulty_name = difficulty
        self.rules = dict({k: v for k, v in t.rules.items()}, **(rules or {}))
        self.assists = dict({"auto_switch": t.ai.human_auto_switch, "aim_assist": False}, **(assists or {}))
        league = league or lg.load()
        ids = teams or DEFAULT_TEAMS
        datas = [lg.team_by_id(league, i) if isinstance(i, str) else i for i in ids]
        humans = {human, human2} - {None}
        self.teams = []
        for idx, (data, attack) in enumerate(zip(datas, (1, -1))):
            delta = 0 if idx in humans or not humans else self.difficulty["cpu_ratings"]
            tm = Team(idx, data, attack, delta)
            self._build_roster(tm)
            self.teams.append(tm)
        self.puck = Puck()
        self.period = 1
        self.period_len = period_seconds if period_seconds is not None else t.game.period_seconds
        self.clock = float(self.period_len)
        self.overtime = False
        self.frame = 0
        self.events, self.message, self.message_ticks = [], "", 0
        self.ctrl = {}                           # team index -> controlled skater (humans only)
        self.charges = {}                        # team index -> slap-shot charge ticks
        self.last_shot = None
        self.loose_ticks = 0
        self.next_spot = (0.0, 0.0)
        self.pending_penalty = None              # (offender, kind) while a delayed call is up
        self.icing_team = None
        self.touches = deque(maxlen=8)
        self.goals_log = []                      # (period, clock text, team abbr, scorer, assists, kind)
        self.penalty_log = []
        self.shootout = None
        self._cache = {}
        self.setup_faceoff((0.0, 0.0))

    # ----- rosters, lines, ratings -------------------------------------------------------------------
    def _build_roster(self, tm):
        players = tm.data["players"]
        goalies = [p for p in players if p["pos"] == "G"]
        sk = [p for p in players if p["pos"] != "G"]
        objs = []
        for p in sk:
            r = lg.adjust(p["ratings"], tm.cpu_delta) if tm.cpu_delta else dict(p["ratings"])
            s = Skater(team=tm.idx, number=p["number"], pos=p["pos"])
            s.info, s.r = p, r
            s.speed_rating = lg.speed_mult(r)
            s.strength = lg.strength(r)
            s.energy = 1.0
            s.stats = blank_stats()
            objs.append(s)
        tm.roster = objs
        fw = {pos: [s for s in objs if s.pos == pos] for pos in ("C", "LW", "RW", "LD", "RD")}
        tm.fwd_lines = [[fw["C"][i], fw["LW"][i], fw["RW"][i]] for i in range(min(len(fw["C"]), len(fw["LW"]), len(fw["RW"])))]
        tm.d_pairs = [[fw["LD"][i], fw["RD"][i]] for i in range(min(len(fw["LD"]), len(fw["RD"])))]
        g = goalies[0]
        gr = lg.adjust(g["ratings"], tm.cpu_delta) if tm.cpu_delta else g["ratings"]
        rating = lg.goalie_rating(gr)
        humans = {self.human, self.human2} - {None}
        if tm.idx in humans and len(humans) == 1:
            rating += self.difficulty["human_goalie"]
        elif humans and tm.idx not in humans:
            rating += self.difficulty.get("cpu_goalie", 0.0)
        tm.goalie = Goalie(sign=-tm.attack, team=tm.idx, number=g["number"], rating=rating)
        tm.goalie.info = g
        tm.goalie.stats = {"sa": 0, "ga": 0, "toi": 0}
        self._dress(tm)

    def _dress(self, tm):
        """Put the current line on the ice, minus anyone in the box (shorthanded)."""
        f = tm.fwd_lines[tm.fline % len(tm.fwd_lines)]
        d = tm.d_pairs[tm.dpair % len(tm.d_pairs)]
        boxed = {id(b[0]) for b in tm.boxed}
        if self.n == 5:
            cand = [f[0], f[1], f[2], d[0], d[1]]
        elif self.n == 2:
            cand = [f[0], d[0]]
            cand[0].pos, cand[1].pos = "F", "D"
        else:
            cand = (f + d)[: self.n]
        cand = [self._sub_if_boxed(tm, s, boxed) for s in cand]
        skaters = [s for s in cand if s is not None]
        before = {id(s) for s in tm.skaters}
        for s in skaters:
            if id(s) not in before:
                # newly on the ice (a line change, or back from the box): enter at the bench gate,
                # never wherever he was left (the penalty box is outside the boards)
                s.x, s.y = self._clamp_in(self.t.rink.bench_x + 3, -tm.attack * self.t.rink.bench_y)
                s.vx = s.vy = 0.0
        short = len([b for b in tm.boxed])
        while short > 0 and len(skaters) > max(1, self.n - 2):
            # shorthanded: a winger (or the last forward) sits
            out = next((s for s in skaters if s.pos in ("RW", "LW", "W")), skaters[0])
            skaters.remove(out)
            short -= 1
        tm.skaters = skaters

    def _sub_if_boxed(self, tm, s, boxed):
        if id(s) not in boxed:
            return s
        for other in tm.roster:
            if other.pos == s.pos and id(other) not in boxed and other not in tm.skaters and other is not s:
                return other
        return None

    def _line_change(self, tm, at_stoppage=True):
        if not self.rules["line_changes"] or self.n < 3:
            return
        fz = self.t.fatigue
        cur_f = tm.fwd_lines[tm.fline % len(tm.fwd_lines)]
        cur_d = tm.d_pairs[tm.dpair % len(tm.d_pairs)]
        if sum(s.energy for s in cur_f) / 3 < fz.change_at:
            tm.fline = max(range(len(tm.fwd_lines)), key=lambda i: sum(s.energy for s in tm.fwd_lines[i]))
        if sum(s.energy for s in cur_d) / 2 < fz.change_at:
            tm.dpair = max(range(len(tm.d_pairs)), key=lambda i: sum(s.energy for s in tm.d_pairs[i]))
        self._dress(tm)

    def _fly_changes(self):
        """On-the-fly change: a gassed skater near his bench, with the puck in the far half."""
        if not self.rules["line_changes"] or self.n < 3:
            return
        fz, rk = self.t.fatigue, self.t.rink
        p = self.puck
        for tm in self.teams:
            if p.y * tm.attack < 10:
                continue
            gx, gy = rk.bench_x, -tm.attack * rk.bench_y
            for s in list(tm.skaters):
                if s.energy > fz.fly_change_at or p.carrier is s or self._is_human_skater(s):
                    continue
                if math.hypot(s.x - gx, s.y - gy) > fz.fly_change_dist:
                    continue
                fresh = [o for o in tm.roster if o.pos == s.pos and o not in tm.skaters
                         and o.energy > 0.8 and not any(b[0] is o for b in tm.boxed)]
                if not fresh:
                    continue
                new = max(fresh, key=lambda o: o.energy)
                new.x, new.y = self._clamp_in(gx + 3, gy)
                new.vx, new.vy, new.facing = s.vx * 0.5, s.vy * 0.5, s.facing
                new.down_ticks = new.recover_ticks = 0
                new.winding = new.one_timer = False
                tm.skaters[tm.skaters.index(s)] = new
                self.events.append(("change", tm.idx))

    def _fatigue(self):
        if self.n < 3:
            return                                        # 2-on-2 plays without lines or fatigue
        fz = self.t.fatigue
        on = {id(s) for tm in self.teams for s in tm.skaters}
        for tm in self.teams:
            for s in tm.roster:
                if id(s) in on:
                    k = s.speed / max(1.0, self.t.skating.top_speed)
                    drain = fz.drain * (fz.drain_idle + (1 - fz.drain_idle) * k) * lg.endurance(s.r)
                    s.energy = max(0.0, s.energy - drain)
                    s.stats["toi"] += 1
                else:
                    s.energy = min(1.0, s.energy + fz.recover)
                fresh = fz.speed_floor + (1 - fz.speed_floor) * s.energy
                s.speed_rating = lg.speed_mult(s.r) * fresh

    # ----- interface for render / interpolator / tests ---------------------------------------------
    def actors(self):
        out = []
        for tm in self.teams:
            out.append((tm.goalie, tm.idx))
            out.extend((s, tm.idx) for s in tm.skaters)
        return out

    @property
    def ball(self):
        return self.puck

    @property
    def controlled(self):
        return self.ctrl.get(self.human) if self.human is not None else None

    @controlled.setter
    def controlled(self, sk):
        if self.human is not None:
            self.ctrl[self.human] = sk

    @property
    def charge(self):
        return self.charges.get(self.human) if self.human is not None else None

    @charge.setter
    def charge(self, v):
        if self.human is not None:
            self.charges[self.human] = v

    def humans(self):
        return [h for h in (self.human, self.human2) if h is not None]

    def skaters(self):
        return self.teams[0].skaters + self.teams[1].skaters

    def team_of(self, sk):
        return self.teams[sk.team]

    def opp_of(self, sk):
        return self.teams[1 - sk.team]

    def _is_human_skater(self, sk):
        return any(self.ctrl.get(h) is sk for h in self.humans())

    def is_human(self, sk):
        return self._is_human_skater(sk)

    def period_name(self):
        if self.phase == SHOOTOUT or self.shootout:
            return "SO"
        if self.overtime:
            return "OT"
        return ORDINAL.get(self.period, f"{self.period}TH")

    def clock_text(self):
        c = max(0, int(math.ceil(self.clock)))
        return f"{c // 60}:{c % 60:02d}"

    def strength_text(self, tm):
        """'5 ON 4' style when someone is in the box."""
        a, b = len(self.teams[0].skaters), len(self.teams[1].skaters)
        return f"{a} ON {b}" if a != b else ""

    def name_of(self, sk):
        info = getattr(sk, "info", None)
        return info["name"] if info else f"#{sk.number}"

    # ----- faceoffs ------------------------------------------------------------------------------------
    def setup_faceoff(self, dot):
        fx, fy = dot
        self.phase, self.timer = FACEOFF, self.t.game.faceoff_ticks
        self.faceoff_dot = dot
        self.faceoff_open = False
        self.puck = Puck(x=fx, y=fy)
        self.charges = {}
        self.loose_ticks = 0
        self.icing_team = None
        self.swipe = {}
        for tm in self.teams:
            self._line_change(tm)
            spots = self._faceoff_spots(fx, fy, tm)
            for sk, (x, y) in zip(tm.skaters, spots):
                x, y = self._clamp_in(x, y)
                sk.x, sk.y, sk.vx, sk.vy = x, y, 0.0, 0.0
                sk.facing = math.atan2(fy - y, fx - x) if (x, y) != (fx, fy) else tm.attack * math.pi / 2
                sk.down_ticks = sk.recover_ticks = sk.regrab = 0
                sk.winding, sk.one_timer = False, False
                sk.tags.pop("wind", None)
            tm.goalie.sign = -tm.attack
            tm.goalie.place(self.rink, self.t.goalie.depth)
            tm.goalie.pose = "ready"
        for h in self.humans():
            self.ctrl[h] = self.teams[h].skaters[0]

    def _faceoff_spots(self, fx, fy, tm):
        """Lineup: center at the dot, wingers wide, D back toward their own net."""
        own = -tm.attack
        spots = {"C": (fx, fy + own * 2.6), "F": (fx, fy + own * 2.6),
                 "LW": (fx - 15, fy + own * 3), "RW": (fx + 15, fy + own * 3), "W": (fx + 15, fy + own * 3),
                 "LD": (fx - 10, fy + own * 20), "RD": (fx + 10, fy + own * 20), "D": (fx, fy + own * 20)}
        out, used = [], set()
        for s in tm.skaters:
            key = s.pos if s.pos not in used else ("LD" if s.pos == "RD" else "RD" if s.pos == "LD" else "LW")
            used.add(key)
            out.append(spots.get(key, (fx, fy + own * 10)))
        # the first skater takes the draw: make sure it's the center (or the forward)
        return out

    def _clamp_in(self, x, y, margin=4.0):
        for _ in range(4):
            hit = self.rink.board_contact(x, y, margin)
            if hit is None:
                break
            x, y = x + hit[0] * hit[2], y + hit[1] * hit[2]
        return x, y

    def nearest_dot(self, x, y):
        return min(DOTS, key=lambda d: math.hypot(d[0] - x, d[1] - y))

    def _drop(self):
        self.phase = LIVE
        self.drop_frame = self.frame
        lo, hi = self.difficulty["swipe"] if self.humans() else (self.t.faceoff.cpu_swipe_min, self.t.faceoff.cpu_swipe_max)
        for tm in self.teams:
            if tm.idx in self.humans():
                self.swipe[tm.idx] = None             # set when the human presses B/C
            else:
                self.swipe[tm.idx] = self.frame + self.rng.randint(lo, hi)
        self.faceoff_open = True
        self.events.append(("drop",))

    def _resolve_faceoff(self):
        fo = self.t.faceoff
        times = {k: v for k, v in self.swipe.items() if v is not None and v <= self.frame}
        late = self.frame - self.drop_frame > fo.human_window
        if not times and not late:
            return
        if not times:
            winner = self.rng.choice([0, 1])
        else:
            best = min(times.values())
            first = [k for k, v in times.items() if v == best]
            winner = first[0] if len(first) == 1 else self.rng.choice(first)
        self.faceoff_open = False
        tm = self.teams[winner]
        if not tm.skaters:
            return
        center = tm.skaters[0]
        self.puck.release(self.rng.uniform(-8, 8), -tm.attack * fo.win_speed, 0.0)
        self.puck.last_touch = center
        tm.fo_won = getattr(tm, "fo_won", 0) + 1
        for sk in self.teams[1 - winner].skaters[:1]:
            sk.regrab = 10
        self.events.append(("faceoff_won", winner))

    # ----- main step --------------------------------------------------------------------------------
    def step(self, stick=None, held=frozenset(), pressed=frozenset(), p2=None):
        """One tick. (stick, held, pressed) are P1's; p2 = (stick, held, pressed) for P2."""
        self.frame += 1
        self.events = []
        self._cache = {}
        inputs = {}
        if self.human is not None:
            inputs[self.human] = (stick, held, pressed)
        if self.human2 is not None:
            inputs[self.human2] = p2 or (None, frozenset(), frozenset())
        if self.message_ticks:
            self.message_ticks -= 1
            if not self.message_ticks and self.phase == LIVE:
                self.message = ""
        if self.phase == FINAL:
            return
        if self.phase == SHOOTOUT:
            self._shootout_step(inputs)
            return
        if self.phase == FACEOFF:
            self.timer -= 1
            if self.timer <= 0:
                self._drop()
            return
        if self.phase in (GOAL, WHISTLE, INTERMISSION):
            for sk in self.skaters():
                sk.winding = False
                sk.drive(None, self.t, self.rink)
            for tm in self.teams:
                tm.goalie.step(self.puck, self.t, self.rink)
            self.puck.step(self.t, self.rink)
            self.timer -= 1
            if self.timer <= 0:
                self._after_stoppage()
            return
        self._live(inputs)

    def _after_stoppage(self):
        if self.phase == INTERMISSION:
            self._next_period()
            return
        if self.clock <= 0:
            self._end_period()
            return
        self.message = ""
        self.setup_faceoff(self.next_spot)

    def _next_period(self):
        self.period += 1
        # OT is never longer than a regulation period (a 2-minute-period game gets 2 minutes)
        self.clock = float(min(self.t.game.ot_seconds, self.period_len) if self.overtime else self.period_len)
        for tm in self.teams:
            tm.attack = -tm.attack
            for s in tm.roster:
                s.energy = min(1.0, s.energy + 0.5)      # rested over the intermission
        self.message = ""
        self.setup_faceoff((0.0, 0.0))

    def _end_period(self):
        self.charges = {}
        a, b = self.teams
        regulation_over = self.period >= self.t.game.periods
        tied = a.score == b.score
        mode = self.rules["overtime"]
        if regulation_over and self.overtime:
            if tied and mode == "shootout":
                self._start_shootout()
                return
            self._final()
            return
        if regulation_over and tied and mode in ("ot", "shootout"):
            self.overtime = True
            self.phase, self.timer = INTERMISSION, self.t.game.intermission_ticks
            self.message = "END OF REGULATION"
            self.events.append(("period_end", self.period))
            return
        if regulation_over:
            self._final()
            return
        self.phase, self.timer = INTERMISSION, self.t.game.intermission_ticks
        self.message = f"END OF {self.period_name()}"
        self.events.append(("period_end", self.period))

    def _final(self):
        self.phase, self.timer = FINAL, 0
        self.message = "FINAL"
        self.events.append(("final",))

    def _stop(self, phase, ticks, spot, message):
        self.phase, self.timer, self.next_spot = phase, ticks, spot
        self.message, self.message_ticks = message, 0
        self.charges = {}
        self.icing_team = None
        for sk in self.skaters():
            sk.winding, sk.one_timer = False, False
            sk.tags.pop("wind", None)
        if self.pending_penalty and phase != GOAL:
            off, kind = self.pending_penalty
            self.pending_penalty = None
            self._assess(off, kind)

    def _live(self, inputs):
        t, p = self.t, self.puck
        if self.faceoff_open:
            for h, (_s, _held, pr) in inputs.items():
                if self.swipe.get(h) is None and pr & {"b", "c"}:
                    self.swipe[h] = self.frame
                    inputs[h] = (_s, _held, frozenset())
            self._resolve_faceoff()
        sticks = {}
        mine = {id(self.ctrl[h]): h for h in self.humans() if self.ctrl.get(h) is not None}
        for sk in self.skaters():
            h = mine.get(id(sk))
            if h is not None:
                st, held, pr = inputs.get(h, (None, frozenset(), frozenset()))
                sticks[id(sk)] = self._human(sk, h, st, held, pr)
            elif self._is_human_skater(sk):
                sticks[id(sk)] = inputs.get(self.human, (None,))[0]   # just switched to this skater
            else:
                sticks[id(sk)] = self._cpu(sk)
        for sk in self.skaters():
            sk.drive(sticks.get(id(sk)), t, self.rink)
        self._collide()
        for tm in self.teams:
            tm.goalie.step(p, t, self.rink)
        prev_y = p.y
        self._pickups()
        evs = p.step(t, self.rink)
        for tm in self.teams:
            ev = tm.goalie.try_save(p, t, self.rng)
            if ev:
                evs.append(ev + (tm.goalie.sign,))
        self._goalie_cover(evs)
        for e in evs:
            self._on_event(e)
            if self.phase != LIVE:
                break
        self.events.extend(evs)
        if self.phase == LIVE:
            self._offside_check(prev_y)
        if self.phase == LIVE:
            self._icing_check()
        if self.phase == LIVE:
            self._stall_check()
        if self.phase == LIVE:
            self._fatigue()
            self._fly_changes()
            self._tick_clock()

    def _tick_clock(self):
        t = self.t
        dt = t.game.clock_rate / t.sim.fps
        self.clock -= dt
        for tm in self.teams:
            for b in list(tm.boxed):
                b[1] -= dt
                if b[1] <= 0:
                    self._release_from_box(tm, b)
        if self.clock <= 0:
            self.clock = 0.0
            self.events.append(("horn",))
            if self.pending_penalty:
                off, kind = self.pending_penalty
                self.pending_penalty = None
                self._assess(off, kind)
            self._end_period()

    # ----- human --------------------------------------------------------------------------------------------
    def _human(self, sk, h, stick, held, pressed):
        t, p = self.t, self.puck
        if sk.down_ticks:
            if "b" in pressed:
                self._switch(h)
            return None
        carrying = p.carrier is sk
        if "a" in pressed:
            if carrying or p.carrier is None or p.carrier.team == sk.team:
                sk.start_burst(t)
            else:
                self.poke(sk)
        charge = self.charges.get(h)
        if carrying:
            if "b" in pressed and charge is None:
                target = self.pass_puck(sk, stick)
                if target is not None:
                    self.ctrl[h] = target
                    target.one_timer = False            # the human decides (C before it arrives)
                return stick
            if "c" in pressed and charge is None:
                self.charges[h] = charge = 0
        elif p.carrier is None or p.carrier.team != sk.team:
            if "c" in pressed:
                if p.pass_to is sk and p.carrier is None:
                    sk.one_timer = True
                else:
                    self.check(sk)
            if "b" in pressed:
                self._switch(h)
        if charge is not None:
            if p.carrier is not sk:
                self.charges[h] = None
                sk.winding = False
            elif "c" in held:
                self.charges[h] = charge + 1
                if charge + 1 >= t.stick.slap_min_charge:
                    sk.winding = True
            else:
                self.shoot(sk, charge, stick)
                self.charges[h] = None
        return stick

    def _switch(self, h=None):
        h = self.human if h is None else h
        team = self.teams[h].skaters
        cands = sorted((math.hypot(s.x - self.puck.x, s.y - self.puck.y), i, s) for i, s in enumerate(team) if not s.down_ticks)
        if not cands:
            return
        pick = cands[0][2]
        if pick is self.ctrl.get(h) and len(cands) > 1:
            pick = cands[1][2]
        self.ctrl[h] = pick
        self.events.append(("switch", h))

    def _switch_nearest(self, h):
        team = [s for s in self.teams[h].skaters if not s.down_ticks]
        if team:
            self.ctrl[h] = min(team, key=lambda s: math.hypot(s.x - self.puck.x, s.y - self.puck.y))

    # ----- CPU ------------------------------------------------------------------------------------------------
    def _cpu(self, sk):
        if sk.down_ticks:
            return None
        stick, acts = skater_ai.decide(self, sk)
        t = self.t
        wind = sk.tags.get("wind")
        if wind is not None:
            if self.puck.carrier is not sk:
                sk.tags.pop("wind", None)
                sk.winding = False
            else:
                sk.tags["wind"] = wind - 1
                sk.winding = wind - 1 >= t.stick.slap_min_charge
                if wind - 1 <= 0:
                    charge = sk.tags.pop("charge_total", t.stick.slap_full_charge)
                    sk.winding = False
                    sk.tags.pop("wind", None)
                    self.shoot(sk, charge, None)
                return stick
        for act in acts:
            if act == "burst":
                sk.start_burst(t)
            elif act == "pass" and self.puck.carrier is sk:
                self.pass_puck(sk, None, target=sk.tags.pop("pass_target", None))
            elif act == "wrist" and self.puck.carrier is sk:
                self.shoot(sk, 2, None)
            elif act.startswith("slap") and self.puck.carrier is sk:
                n = int(act.split(":")[1])
                sk.tags["wind"] = n
                sk.tags["charge_total"] = n
            elif act == "check":
                self.check(sk)
            elif act == "poke":
                self.poke(sk)
        return stick

    def ai_mult(self, sk):
        """Difficulty multiplier on a CPU skater's decision chances."""
        if not self.humans() or sk.team in self.humans():
            return 1.0
        return self.difficulty["ai_mult"]

    # ----- actions ----------------------------------------------------------------------------------------------
    def pass_target(self, sk, aim):
        st = self.t.stick
        ax, ay = aim
        best, best_score = None, 1e9
        for tm in self.team_of(sk).skaters:
            if tm is sk or tm.down_ticks:
                continue
            dx, dy = tm.x - sk.x, tm.y - sk.y
            d = math.hypot(dx, dy)
            if d < 4.0:
                continue
            cosang = (dx * ax + dy * ay) / d
            ang = math.degrees(math.acos(max(-1.0, min(1.0, cosang))))
            if ang > st.pass_cone_deg:
                continue
            score = ang * 1.0 + d * 0.25
            if score < best_score:
                best, best_score = tm, score
        return best

    def pass_puck(self, sk, stick, target=None):
        st, p = self.t.stick, self.puck
        aim = stick if stick else (math.cos(sk.facing), math.sin(sk.facing))
        if target is None:
            target = self.pass_target(sk, aim)
        if target is not None:
            d = math.hypot(target.x - sk.x, target.y - sk.y)
            fly = d / st.pass_speed
            tx = target.x + target.vx * fly * st.pass_lead * 1.6
            ty = target.y + target.vy * fly * st.pass_lead * 1.6
            ang = math.atan2(ty - p.y, tx - p.x)
        else:
            ang = math.atan2(aim[1], aim[0])
        r = getattr(sk, "r", None)
        if r:
            ang += math.radians(self.rng.uniform(-1, 1) * lg.pass_spread_deg(r))
        p.release(math.cos(ang) * st.pass_speed + sk.vx * 0.3, math.sin(ang) * st.pass_speed + sk.vy * 0.3,
                  st.pass_lift)
        p.last_touch, p.shot, p.shot_resolved = sk, 0, False
        p.pass_to = target
        self._mark_icing(sk)
        sk.regrab = st.regrab_ticks
        sk.tags["anim"] = ("pass", 10)
        if target is not None and not self._is_human_skater(target):
            target.one_timer = self._cpu_wants_one_timer(target)
        self.events.append(("release", "pass", st.pass_speed))
        return target

    def _cpu_wants_one_timer(self, sk):
        a = self.team_of(sk).attack
        d = math.hypot(sk.x, a * self.rink.goal_line - sk.y)
        in_front = (a * self.rink.goal_line - sk.y) * a > 8
        return d < self.t.ai.shoot_range and in_front and abs(sk.x) < 25 and self.rng.random() < self.t.ai.one_timer_chance

    def shoot(self, sk, charge, stick, one_timer=False):
        st, p = self.t.stick, self.puck
        r = getattr(sk, "r", None)
        power = lg.shot_power(r) if r else 1.0
        spread_k = lg.shot_spread(r) if r else 1.0
        if one_timer:
            kind, speed = "one-timer", st.one_timer_speed
            lift, spread = self.rng.uniform(0.0, st.one_timer_lift_max), st.one_timer_spread_deg
        elif charge < st.slap_min_charge:
            kind, speed = "wrist", st.wrist_speed
            lift, spread = self.rng.uniform(st.wrist_lift_min, st.wrist_lift_max), st.wrist_spread_deg
        else:
            k = min(1.0, (charge - st.slap_min_charge) / max(1, st.slap_full_charge - st.slap_min_charge))
            kind, speed = "slap", st.slap_speed_min + (st.slap_speed_max - st.slap_speed_min) * k
            lift, spread = self.rng.uniform(st.slap_lift_min, st.slap_lift_max), st.slap_spread_deg
        speed *= power
        spread *= spread_k
        sign = self.team_of(sk).attack
        if stick and abs(stick[0]) > 0.1:
            aim_x = stick[0] * st.aim_max
        else:
            if not self._is_human_skater(sk):
                aim_x = self.rng.uniform(-st.aim_max, st.aim_max)
            elif self.assists["aim_assist"]:
                # assist: the far side from where the goalie stands
                gl = self.teams[1 - sk.team].goalie
                aim_x = -math.copysign(st.aim_max * 0.9, gl.x or self.rng.choice((-1, 1)))
            else:
                aim_x = self.rng.uniform(-1.2, 1.2)
        gx, gy = aim_x, sign * self.rink.goal_line
        want = math.atan2(gy - p.y, gx - p.x)
        face = sk.facing if not one_timer else want
        on_net = abs((want - face + math.pi) % (2 * math.pi) - math.pi) < math.radians(100)
        ang = (want if on_net else sk.facing) + math.radians(self.rng.uniform(-spread, spread))
        carry = 0.0 if on_net else 0.3
        p.release(math.cos(ang) * speed + sk.vx * carry, math.sin(ang) * speed + sk.vy * carry, lift)
        p.last_touch, p.pass_to = sk, None
        p.shot = sign if on_net else 0
        p.shot_resolved = False
        p.shooter = sk
        p.windup = 0.0 if one_timer or charge < st.slap_min_charge else min(1.0, charge / st.slap_full_charge)
        self._mark_icing(sk)
        sk.regrab = st.regrab_ticks
        sk.winding = sk.one_timer = False
        self.last_shot = (kind, round(speed), sk.team)
        sk.tags["anim"] = ("wrist" if kind == "wrist" else "slap", 14)     # cosmetic: which shot to draw
        self.events.append(("release", kind, speed))

    def check(self, sk):
        c = self.t.contact
        if sk.check_cool or sk.recover_ticks:
            return
        sk.check_cool = c.check_cooldown
        opps = [o for o in self.opp_of(sk).skaters if not o.down_ticks]
        if not opps:
            return
        tgt = min(opps, key=lambda o: math.hypot(o.x - sk.x, o.y - sk.y) - (3.0 if o is self.puck.carrier else 0.0))
        dx, dy = tgt.x - sk.x, tgt.y - sk.y
        d = math.hypot(dx, dy)
        if d > c.check_range:
            sk.vx *= c.check_lunge
            sk.vy *= c.check_lunge
            sk.recover_ticks = c.miss_recover
            self.events.append(("check_miss",))
            return
        nx, ny = dx / d, dy / d
        sk.tags["anim"] = ("check", 14)
        sp = max(sk.speed * c.check_lunge, 12.0)
        cvx, cvy = nx * sp, ny * sp
        closing = (cvx - tgt.vx) * nx + (cvy - tgt.vy) * ny
        impact = closing * sk.strength / tgt.strength
        had = self.puck.carrier is tgt
        if impact >= c.check_down_impact:
            tgt.down_ticks = c.down_ticks
            tgt.vx, tgt.vy = cvx * c.victim_keep + tgt.vx * 0.2, cvy * c.victim_keep + tgt.vy * 0.2
            sk.vx, sk.vy = cvx * c.checker_keep, cvy * c.checker_keep
            loose = had
            self.events.append(("check", "down", impact))
        else:
            tgt.vx += nx * closing * 0.4
            tgt.vy += ny * closing * 0.4
            loose = had and self.rng.random() < 0.3
            self.events.append(("check", "bump", impact))
        if hasattr(sk, "stats"):
            sk.stats["hits"] += 1
        if loose:
            self._knock_loose(tgt)
        # penalties: hitting a man without the puck, or from behind
        pen = self.t.penalty
        behind = (math.cos(tgt.facing) * nx + math.sin(tgt.facing) * ny) > pen.behind_dot
        if not had and self._recent_toucher(tgt) is False:
            self._maybe_call(sk, "INTERFERENCE", pen.interference_chance)
        elif behind and impact >= c.check_down_impact:
            self._maybe_call(sk, "BOARDING", pen.boarding_chance)

    def _recent_toucher(self, sk):
        """Did he have the puck in the last couple of touches (fair game to hit)?"""
        return any(s is sk for s in list(self.touches)[-2:])

    def poke(self, sk):
        c, p, pen = self.t.contact, self.puck, self.t.penalty
        if sk.poke_cool:
            return
        sk.poke_cool = c.poke_cooldown
        car = p.carrier
        self.events.append(("poke",))
        if car is None or car.team == sk.team:
            return
        bx, by = sk.blade(self.t.stick.carry_dist)
        d = math.hypot(p.x - bx, p.y - by)
        if d > c.poke_range:
            if d < pen.hook_dist:
                self._maybe_call(sk, "HOOKING", pen.hook_chance)
            return
        chance = c.poke_chance
        if getattr(sk, "r", None):
            chance *= lg.poke_skill(sk.r)
        if getattr(car, "r", None):
            chance *= lg.puck_protect(car.r)
        if self.rng.random() < chance:
            self._knock_loose(car)
            p.last_touch = sk
            self.events.append(("poke_success",))
        else:
            self._maybe_call(sk, "TRIPPING", pen.trip_chance)

    def _knock_loose(self, car):
        p = self.puck
        ang = self.rng.uniform(0, 2 * math.pi)
        p.release(car.vx * 0.6 + math.cos(ang) * 10, car.vy * 0.6 + math.sin(ang) * 10, 0.0)
        p.pass_to, p.shot = None, 0
        car.regrab = 20
        for h in self.humans():
            if self.ctrl.get(h) is car:
                self.charges[h] = None
        car.winding = False
        car.tags.pop("wind", None)

    # ----- penalties -----------------------------------------------------------------------------------------------
    def _maybe_call(self, offender, kind, chance):
        if not self.rules["penalties"] or self.pending_penalty or self.phase != LIVE:
            return
        if not self._is_human_skater(offender):
            chance *= self.t.penalty.cpu_discipline
        if self.rng.random() >= chance:
            return
        tm = self.team_of(offender)
        if len(tm.boxed) >= self.max_boxed():
            return
        car = self.puck.carrier
        if car is not None and car.team != offender.team:
            # delayed penalty: play on until the offending team touches the puck
            self.pending_penalty = (offender, kind)
            self.message, self.message_ticks = f"DELAYED PENALTY {tm.abbr}", 90
            self.events.append(("delayed_penalty", kind))
        else:
            spot = (math.copysign(22.0, self.puck.x or 1.0), -tm.attack * 69.0)
            self._stop(WHISTLE, self.t.game.whistle_ticks, spot, "")
            self._assess(offender, kind)

    def _assess(self, offender, kind):
        tm = self.team_of(offender)
        if len(tm.boxed) >= self.max_boxed():
            return
        tm.boxed.append([offender, float(self.t.penalty.minor_seconds), kind])
        tm.penalties += 1
        offender.stats["pim"] += 2
        self.penalty_log.append((self.period_name(), self.clock_text(), tm.abbr, self.name_of(offender), kind))
        if offender in tm.skaters:
            tm.skaters.remove(offender)
        offender.x, offender.y = self.t.rink.box_x + 3, -tm.attack * 6.0
        offender.vx = offender.vy = 0.0
        self.next_spot = (math.copysign(22.0, self.puck.x or 1.0), -tm.attack * 69.0)
        self.message, self.message_ticks = f"{kind}  {self.name_of(offender).upper()}  ({tm.abbr})", 0
        self.events.append(("penalty", tm.idx, kind))
        for h in self.humans():
            if self.ctrl.get(h) is offender:
                self.ctrl[h] = None
        self._dress(tm)
        for h in self.humans():
            if self.ctrl.get(h) is None and self.teams[h].skaters:
                self.ctrl[h] = self.teams[h].skaters[0]

    def max_boxed(self):
        """5-on-3 at most; in small games a team always keeps at least one skater."""
        return min(self.t.penalty.max_boxed, self.n - max(1, self.n - 2))

    def _release_from_box(self, tm, b):
        tm.boxed.remove(b)
        s = b[0]
        self.events.append(("penalty_over", tm.idx))
        if len(tm.skaters) < self.n and s not in tm.skaters:
            s.x, s.y = self._clamp_in(self.t.rink.box_x - 3, -tm.attack * 6.0)
            s.vx, s.vy = -10.0, 0.0
            s.down_ticks = s.recover_ticks = 0
            tm.skaters.append(s)

    def _pp_goal(self, scorer):
        """A power-play goal ends the earliest minor on the shorthanded side."""
        opp = self.teams[1 - scorer.idx]
        if len(scorer.skaters) > len(opp.skaters) and opp.boxed:
            b = min(opp.boxed, key=lambda x: x[1])
            opp.boxed.remove(b)
            self.events.append(("penalty_over", opp.idx))
            return True
        return False

    # ----- offsides / icing --------------------------------------------------------------------------------------
    def _offside_check(self, prev_y):
        if not self.rules["offsides"] or self.faceoff_open:
            return
        p = self.puck
        bl = self.rink.blue_line
        for tm in self.teams:
            a = tm.attack
            if prev_y * a < bl <= p.y * a:                 # the puck just entered tm's attacking zone
                lt = p.carrier or p.last_touch
                if lt is None or lt.team != tm.idx:
                    continue                               # only offside if they brought it in themselves
                for s in tm.skaters:
                    if s is p.carrier:
                        continue
                    if s.y * a > bl + 1.5:
                        self.events.append(("offside", tm.idx))
                        self._stop(WHISTLE, self.t.game.whistle_ticks,
                                   (math.copysign(22.0, p.x or 1.0), a * 20.0), "OFFSIDE")
                        return

    def _mark_icing(self, sk):
        tm = self.team_of(sk)
        opp = self.teams[1 - tm.idx]
        if (self.rules["icing"] and sk.y * tm.attack < 0
                and len(tm.skaters) >= len(opp.skaters)):     # shorthanded teams may ice it
            self.icing_team = tm.idx
        else:
            self.icing_team = None

    def _icing_check(self):
        if self.icing_team is None:
            return
        p = self.puck
        tm = self.teams[self.icing_team]
        if p.carrier is not None or p.in_net:
            self.icing_team = None
            return
        if p.y * tm.attack > self.rink.goal_line + 0.5 and abs(p.x) > self.rink.net_hw:
            self.events.append(("icing", tm.idx))
            self._stop(WHISTLE, self.t.game.whistle_ticks,
                       (math.copysign(22.0, p.x or 1.0), -tm.attack * 69.0), "ICING")

    # ----- physics glue --------------------------------------------------------------------------------------------
    def _collide(self):
        r = self.t.contact.body_radius
        sks = self.skaters()
        for i in range(len(sks)):
            a = sks[i]
            for j in range(i + 1, len(sks)):
                b = sks[j]
                dx, dy = b.x - a.x, b.y - a.y
                d = math.hypot(dx, dy)
                if d >= 2 * r or d < 1e-6:
                    continue
                nx, ny = dx / d, dy / d
                push = (2 * r - d) / 2
                a.x -= nx * push
                a.y -= ny * push
                b.x += nx * push
                b.y += ny * push
                rel = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny
                if rel < 0:
                    a.vx += nx * rel / 2
                    a.vy += ny * rel / 2
                    b.vx -= nx * rel / 2
                    b.vy -= ny * rel / 2
            for sign, _ in self.rink.nets():
                a.push_out_of_box(self.rink.net_box(sign), r)
            for tm in self.teams:
                g = tm.goalie
                dx, dy = a.x - g.x, a.y - g.y
                d = math.hypot(dx, dy)
                lim = r + 1.4
                if 1e-6 < d < lim:
                    a.x, a.y = g.x + dx / d * lim, g.y + dy / d * lim
                    vn = a.vx * dx / d + a.vy * dy / d
                    if vn < 0:
                        a.vx -= vn * dx / d
                        a.vy -= vn * dy / d
        for s in sks:                                   # pushes must never shove anyone through the boards
            s._boards(self.t, self.rink)

    def _pickups(self):
        t, p = self.t, self.puck
        if p.carrier is not None or p.in_net or p.frozen or p.dead or p.z > 1.0:
            return
        if self.faceoff_open:
            return
        best, bd = None, 1e9
        for sk in self.skaters():
            if sk.down_ticks or sk.regrab:
                continue
            bx, by = sk.blade(t.stick.carry_dist)
            d = math.hypot(p.x - bx, p.y - by)
            if d > t.stick.pickup_reach:
                continue
            if p.shot and sk.team == (0 if p.shot == self.teams[0].attack else 1):
                continue
            if p.shot:
                p.vx, p.vy = -p.vx * 0.3 + self.rng.uniform(-8, 8), -p.vy * 0.3 + self.rng.uniform(-8, 8)
                p.shot = 0
                p.last_touch = sk
                self.icing_team = None
                self.events.append(("block",))
                return
            lim = t.stick.teammate_pickup_rel_speed if p.pass_to is sk else t.stick.pickup_max_rel_speed
            if math.hypot(p.vx - sk.vx, p.vy - sk.vy) > lim:
                continue
            if d < bd:
                best, bd = sk, d
        if best is None:
            return
        self.icing_team = None
        if best.one_timer and p.pass_to is best:
            p.x, p.y = best.blade(t.stick.carry_dist)
            self.shoot(best, 0, None, one_timer=True)
            return
        prev = p.last_touch
        p.carrier, p.last_touch, p.shot, p.pass_to = best, best, 0, None
        best.one_timer = False
        self.touches.append(best)
        self.loose_ticks = 0
        self.events.append(("pickup", best.team))
        if self.pending_penalty and best.team == self.pending_penalty[0].team:
            tm = self.team_of(self.pending_penalty[0])
            self._stop(WHISTLE, t.game.whistle_ticks, (math.copysign(22.0, p.x or 1.0), -tm.attack * 69.0), "")
            return
        for h in self.humans():
            if best.team == h:
                self.ctrl[h] = best
            elif self.assists["auto_switch"] and (prev is None or prev.team == h or prev is not best):
                self._switch_nearest(h)

    def _goalie_cover(self, evs):
        p = self.puck
        if p.carrier or p.in_net or p.frozen or p.dead or p.z > 1.0 or p.speed > self.t.game.goalie_cover_speed:
            return
        for tm in self.teams:
            g = tm.goalie
            if math.hypot(p.x - g.x, p.y - g.y) < self.t.goalie.body_radius + 0.6:
                p.vx = p.vy = p.vz = 0.0
                p.frozen = True
                g.pose, g.pose_ticks = "cover", self.t.game.whistle_ticks
                evs.append(("freeze", 0.0, g.sign))
                return

    def _stall_check(self):
        p = self.puck
        if p.carrier is None and p.speed < 2.0:
            self.loose_ticks += 1
            if self.loose_ticks > self.t.game.stall_ticks:
                self.events.append(("stall",))
                self._stop(WHISTLE, self.t.game.whistle_ticks, self.nearest_dot(p.x, p.y), "WHISTLE")
        else:
            self.loose_ticks = 0

    def _on_event(self, e):
        g = self.t.game
        kind = e[0]
        if kind == "goal":
            sign = e[1]
            scorer = self.teams[0] if self.teams[0].attack == sign else self.teams[1]
            other = self.teams[1 - scorer.idx]
            scorer.score += 1
            scorer.shots += 1
            other.goalie.stats["sa"] += 1
            other.goalie.stats["ga"] += 1
            self._credit_goal(scorer)
            if self.pending_penalty and self.pending_penalty[0].team != scorer.idx:
                self.pending_penalty = None                   # the delayed minor is wiped out by the goal
            self._stop(GOAL, g.goal_ticks, (0.0, 0.0), "GOAL!")
            self.message_team = scorer.idx
            if self.overtime:
                self.timer = g.goal_ticks
                self.clock = 0.0                                  # sudden death: this ends it
        elif kind in ("save", "freeze"):
            sign = e[-1]
            shooter = self.teams[0] if self.teams[0].attack == sign else self.teams[1]
            if kind == "save" or e[1] > 0:
                shooter.shots += 1
                self.teams[1 - shooter.idx].goalie.stats["sa"] += 1
                sh = getattr(self.puck, "shooter", None)
                if sh is not None and hasattr(sh, "stats") and sh.team == shooter.idx:
                    sh.stats["sog"] += 1
            self.icing_team = None
            if kind == "freeze":
                px = self.puck.x
                self._stop(WHISTLE, g.whistle_ticks, (math.copysign(22.0, px or 1.0), sign * 69.0), "SAVE")
            else:
                self.message, self.message_ticks = "SAVE!", 50
        elif kind == "out_of_play":
            self._stop(WHISTLE, g.whistle_ticks, self.nearest_dot(e[1], e[2]), "OUT OF PLAY")

    def _credit_goal(self, scorer):
        p = self.puck
        shooter = getattr(p, "shooter", None)
        last = p.last_touch
        who = last if last is not None and last.team == scorer.idx else shooter if shooter is not None and shooter.team == scorer.idx else None
        assists = []
        for s in reversed(list(self.touches)):
            if s.team != scorer.idx:
                break
            if s is not who and s not in assists:
                assists.append(s)
            if len(assists) == 2:
                break
        pp = self._pp_goal(scorer)
        if who is not None:
            who.stats["g"] += 1
            who.stats["sog"] += 1
        for s in assists:
            s.stats["a"] += 1
        if not pp:
            for s in scorer.skaters:
                s.stats["pm"] += 1
            for s in self.teams[1 - scorer.idx].skaters:
                s.stats["pm"] -= 1
        kind = "PP" if pp else ""
        self.goals_log.append((self.period_name(), self.clock_text(), scorer.abbr,
                               self.name_of(who) if who else "OWN GOAL", [self.name_of(s) for s in assists], kind))
        self.touches.clear()

    # ----- shootout --------------------------------------------------------------------------------------------------
    def _start_shootout(self):
        order = {}
        for tm in self.teams:
            order[tm.idx] = sorted(tm.roster, key=lambda s: -(s.r["shot_accuracy"] + s.r["puck_control"]))
        self.shootout = {"order": order, "round": 0, "turn": 0, "results": {0: [], 1: []}, "state": "setup",
                         "timer": self.t.game.shootout_banner_ticks}
        self.phase = SHOOTOUT
        self.message = "SHOOTOUT"
        self.events.append(("shootout",))
        self._shootout_setup()

    def _shootout_setup(self):
        so = self.shootout
        tm = self.teams[so["turn"]]
        opp = self.teams[1 - so["turn"]]
        shooter = so["order"][tm.idx][so["round"] % len(so["order"][tm.idx])]
        for t_ in self.teams:
            t_.skaters = []
        tm.skaters = [shooter]
        shooter.x, shooter.y, shooter.vx, shooter.vy = 0.0, 0.0, 0.0, 0.0
        shooter.facing = tm.attack * math.pi / 2
        shooter.down_ticks = shooter.recover_ticks = shooter.regrab = 0
        shooter.winding = shooter.one_timer = False
        shooter.tags.pop("wind", None)
        self.puck = Puck(x=0.0, y=tm.attack * 0.5)
        self.puck.carrier = shooter
        self.puck.last_touch = shooter
        opp.goalie.sign = -opp.attack
        opp.goalie.place(self.rink, self.t.goalie.depth)
        tm.goalie.x, tm.goalie.y = 0.0, -tm.attack * self.rink.goal_line
        so["shooter"] = shooter
        so["state"], so["timer"] = "setup", self.t.game.shootout_banner_ticks
        self.message = f"SHOOTOUT  {tm.abbr}: {self.name_of(shooter).upper()}"
        for h in self.humans():
            self.ctrl[h] = shooter if h == tm.idx else None
        self.charges = {}

    def _shootout_step(self, inputs):
        so = self.shootout
        t, p = self.t, self.puck
        so["timer"] -= 1
        if so["state"] == "setup":
            if so["timer"] <= 0:
                so["state"], so["timer"] = "live", t.game.shootout_ticks
                self.message = ""
            return
        if so["state"] == "result":
            for sk in self.skaters():
                sk.drive(None, t, self.rink)
            p.step(t, self.rink)
            if so["timer"] <= 0:
                self._shootout_next()
            return
        shooter = so["shooter"]
        tm = self.team_of(shooter)
        opp = self.teams[1 - tm.idx]
        h = tm.idx if tm.idx in self.humans() else None
        if h is not None:
            st, held, pr = inputs.get(h, (None, frozenset(), frozenset()))
            stick = self._human(shooter, h, st, held, pr)
        else:
            stick = self._cpu(shooter)
        shooter.drive(stick, t, self.rink)
        opp.goalie.step(p, t, self.rink)
        evs = p.step(t, self.rink)
        ev = opp.goalie.try_save(p, t, self.rng)
        if ev:
            evs.append(ev)
        self._goalie_cover(evs)
        result = None
        for e in evs:
            if e[0] == "goal":
                result = True
            elif e[0] in ("save", "freeze", "out_of_play"):
                result = False
        if result is None:
            behind = p.y * tm.attack < -2 and p.carrier is None
            if so["timer"] <= 0 or behind or (p.carrier is None and p.speed < 1.0 and p.shot == 0 and p.last_touch is shooter
                                              and shooter.regrab == 0 and so["timer"] < t.game.shootout_ticks - 60):
                result = False
        self.events.extend(evs)
        if result is not None:
            so["results"][tm.idx].append(result)
            so["state"], so["timer"] = "result", t.game.shootout_banner_ticks
            self.message = "SCORES!" if result else "NO GOAL"
            self.events.append(("shootout_result", tm.idx, result))

    def _shootout_next(self):
        so = self.shootout
        R = self.t.game.shootout_rounds
        res = so["results"]
        if so["turn"] == 0:
            so["turn"] = 1
        else:
            so["turn"] = 0
            so["round"] += 1
        a, b = sum(res[0]), sum(res[1])
        na, nb = len(res[0]), len(res[1])
        decided = False
        if na <= R and nb <= R:
            left_a, left_b = R - na, R - nb
            if a > b + left_b or b > a + left_a:
                decided = True
        if na == nb and na >= R and a != b:
            decided = True
        if na == nb and na >= self.t.game.shootout_max_rounds and a == b:
            self.message = "SHOOTOUT ENDS TIED"          # safety valve: nobody can score forever
            self._final()
            return
        if decided:
            win = 0 if a > b else 1
            self.teams[win].score += 1
            self.teams[win].so_goals = 1
            self.goals_log.append(("SO", "", self.teams[win].abbr, "SHOOTOUT WINNER", [], "SO"))
            self._final()
            return
        self._shootout_setup()
