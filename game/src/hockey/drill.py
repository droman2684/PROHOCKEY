"""M1 'Skate and Shoot': one skater with the puck attacking the top net, one goalie.

Phases: LIVE -> GOAL (banner) or WHISTLE (goalie freeze / puck over the glass) -> reset.
Controls (classic 3-button): A = speed burst, B = pass (into space, for now), C = shoot
(tap = wrist shot, hold = wind up a slap shot, release to fire; stick left/right aims).
"""
import math
import random

from hockey.goalie import Goalie
from hockey.puck import Puck
from hockey.rink import Rink
from hockey.skater import Skater, norm

LIVE, GOAL, WHISTLE = "LIVE", "GOAL", "WHISTLE"


class SkateShootDrill:
    attack = 1                                     # the skater attacks the top net

    def __init__(self, t, seed=1):
        self.t = t
        self.rng = random.Random(seed)
        self.rink = Rink(t)
        self.skater = Skater(team=0, number=9)
        self.goalie = Goalie(sign=1, rating=t.goalie.rating)
        self.puck = Puck()
        self.frame = 0
        self.stats = {"attempts": 0, "shots": 0, "goals": 0, "saves": 0}
        self.events = []                           # this tick's events (render/sound read them)
        self.message = ""
        self.message_ticks = 0
        self.charge = None                         # ticks C has been held while carrying, or None
        self.last_shot = None                      # (kind, speed) of the latest shot, for the HUD
        self.reset()

    # ----- interface the renderer / interpolator use ----------------------------------------
    def actors(self):
        return [(self.goalie, 1), (self.skater, 0)]

    @property
    def ball(self):
        return self.puck

    # ----- flow ------------------------------------------------------------------------------
    def reset(self):
        t = self.t
        s = self.skater
        s.x, s.y, s.vx, s.vy = 0.0, t.drill.start_y, 0.0, 0.0
        s.facing, s.winding, s.regrab = math.pi / 2, False, 0
        self.puck = Puck(last_touch=s)
        self.puck.carrier = s
        self.puck.x, self.puck.y = s.blade(t.stick.carry_dist)
        self.goalie.place(self.rink, t.goalie.depth)
        self.goalie.pose = "ready"
        self.phase, self.timer, self.charge, self.message = LIVE, 0, None, ""

    def _end(self, phase, ticks, message):
        self.phase, self.timer, self.message = phase, ticks, message
        self.charge = None
        self.skater.winding = False

    def step(self, stick=None, held=frozenset(), pressed=frozenset()):
        """One 1/60 s tick. stick: unit vector or None; held/pressed: sets of 'a','b','c'."""
        self.frame += 1
        self.events = []
        if self.message_ticks:
            self.message_ticks -= 1
            if not self.message_ticks and self.phase == LIVE:
                self.message = ""
        t, s, p = self.t, self.skater, self.puck
        if self.phase != LIVE:
            s.drive(None, t, self.rink)
            self.goalie.step(p, t, self.rink)
            p.step(t, self.rink)
            self.timer -= 1
            if self.timer <= 0:
                self.reset()
            return
        if "a" in pressed:
            s.start_burst(t)
        carrying = p.carrier is s
        if carrying and "b" in pressed and self.charge is None:
            self._release("pass", t.stick.pass_speed, t.stick.pass_lift, 1.5, stick, aim_net=False)
        elif carrying and "c" in pressed and self.charge is None:
            self.charge = 0
        if self.charge is not None:
            if p.carrier is not s:
                self.charge, s.winding = None, False
            elif "c" in held:
                self.charge += 1
                if self.charge >= t.stick.slap_min_charge:
                    s.winding = True
            else:
                self._shoot(stick)
        s.drive(stick, t, self.rink)
        for sign, _ in self.rink.nets():
            s.push_out_of_box(self.rink.net_box(sign), t.skating.radius)
        self._pickup()
        self.goalie.step(p, t, self.rink)
        evs = p.step(t, self.rink)
        ev = self.goalie.try_save(p, t, self.rng)
        if ev:
            evs.append(ev)
        for e in evs:
            self._on_event(e)
        self.events.extend(evs)

    # ----- actions ---------------------------------------------------------------------------
    def _pickup(self):
        t, s, p = self.t, self.skater, self.puck
        if p.carrier is not None or p.in_net or p.frozen or p.dead or s.regrab or p.z > 1.0:
            return
        bx, by = s.blade(t.stick.carry_dist)
        if math.hypot(p.x - bx, p.y - by) > t.stick.pickup_reach:
            return
        if math.hypot(p.vx - s.vx, p.vy - s.vy) > t.stick.pickup_max_rel_speed:
            return
        p.carrier, p.last_touch, p.shot = s, s, 0
        self.events.append(("pickup",))

    def _shoot(self, stick):
        st = self.t.stick
        c = self.charge
        if c < st.slap_min_charge:
            lift = self.rng.uniform(st.wrist_lift_min, st.wrist_lift_max)
            self._release("wrist", st.wrist_speed, lift, st.wrist_spread_deg, stick)
        else:
            k = min(1.0, (c - st.slap_min_charge) / max(1, st.slap_full_charge - st.slap_min_charge))
            speed = st.slap_speed_min + (st.slap_speed_max - st.slap_speed_min) * k
            lift = self.rng.uniform(st.slap_lift_min, st.slap_lift_max)
            self._release("slap", speed, lift, st.slap_spread_deg, stick)
        self.charge = None
        self.skater.winding = False

    def _release(self, kind, speed, lift, spread_deg, stick, aim_net=True):
        t, s, p = self.t, self.skater, self.puck
        sign = self.attack
        ang = s.facing
        on_net = False
        if aim_net:
            aim_x = (stick[0] * t.stick.aim_max) if stick and abs(stick[0]) > 0.1 else self.rng.uniform(-1.2, 1.2)
            gx, gy = aim_x, sign * self.rink.goal_line
            want = math.atan2(gy - p.y, gx - p.x)
            # Shots go at the net unless the skater faces well away from it (no behind-the-back shots).
            if abs((want - s.facing + math.pi) % (2 * math.pi) - math.pi) < math.radians(100):
                ang, on_net = want, True
        ang += math.radians(self.rng.uniform(-spread_deg, spread_deg))
        ux, uy = math.cos(ang), math.sin(ang)
        # Aimed shots go where they're aimed (the shooter allows for his own drift); passes and
        # off-net shots carry some of the skater's motion.
        carry = 0.0 if on_net else 0.3
        p.release(ux * speed + s.vx * carry, uy * speed + s.vy * carry, lift)
        p.last_touch = s
        p.shot = sign if on_net else 0
        p.shot_resolved = False
        s.regrab = t.stick.regrab_ticks
        if kind != "pass":
            self.stats["attempts"] += 1
        self.last_shot = (kind, round(speed))
        self.events.append(("release", kind, speed))

    def _on_event(self, e):
        t = self.t
        if e[0] == "goal":
            self.stats["goals"] += 1
            if self.puck.shot:
                self.stats["shots"] += 1
            self._end(GOAL, t.drill.banner_ticks, "GOAL!")
        elif e[0] in ("save", "freeze"):
            self.stats["saves"] += 1
            self.stats["shots"] += 1
            if e[0] == "freeze":
                self._end(WHISTLE, t.goalie.freeze_ticks, "SAVE - COVERED")
            else:
                self.message, self.message_ticks = "SAVE!", 60
        elif e[0] == "out_of_play":
            self._end(WHISTLE, t.drill.whistle_ticks, "OUT OF PLAY")


def stick_from_dpad(dx, dy):
    """D-pad (screen axes, +y down) to a rink stick vector (+y = up-screen = toward the top net)."""
    if not dx and not dy:
        return None
    return norm(dx, -dy)
