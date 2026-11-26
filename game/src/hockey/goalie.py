"""Goalie v1 (M1). NHL '94's save model is still open (Q-H04), so this is OUR design, tuned by tests.

Positioning: stand `depth` ft out on the line from the net center to where the puck was
`reaction_ticks` ago (so a quick pass across beats him). Behind the goal line he hugs the near post.
Saves: a shot inside the body radius is always stopped. Inside the reach radius it's a roll:
rating * base, minus a speed penalty and a penalty for how far he has to reach.
A slow save is covered (whistle); otherwise the puck rebounds.
"""
import math
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Goalie:
    sign: int = 1                       # defends the top (+1) or bottom (-1) net
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    z: float = 0.0
    facing: float = -math.pi / 2
    team: int = 1
    number: int = 30
    rating: float = 0.8
    stride: float = 0.0
    saves: int = 0
    seen: deque = field(default_factory=deque)
    pose: str = "ready"                 # ready / save / cover (render hint)
    save_kind: str = "butterfly"        # which save to draw: butterfly / glove / blocker / sprawl (cosmetic)
    pose_ticks: int = 0
    tags_prev_d: float = None           # last tick's puck distance (closest-approach test)

    def place(self, rink, depth):
        self.x, self.y = 0.0, self.sign * (rink.goal_line - depth)
        self.vx = self.vy = 0.0
        self.seen.clear()
        self.tags_prev_d = None

    def target(self, px, py, rink, depth):
        g = self.sign * rink.goal_line
        if (py - g) * self.sign > -0.5:                  # puck behind (or on) the goal line
            return math.copysign(rink.net_hw - 0.6, px or 1.0), g - self.sign * 0.8
        dx, dy = px, py - g
        d = math.hypot(dx, dy) or 1.0
        tx, ty = dx / d * depth, g + dy / d * depth
        return max(-rink.net_hw - 1.0, min(rink.net_hw + 1.0, tx)), ty

    def step(self, puck, t, rink):
        gt = t.goalie
        self.seen.append((puck.x, puck.y))
        while len(self.seen) > gt.reaction_ticks + 1:
            self.seen.popleft()
        px, py = self.seen[0]
        tx, ty = self.target(px, py, rink, gt.depth)
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        # accelerate toward the spot, arriving without overshoot
        want = min(gt.max_speed, d * 8.0)
        wx, wy = (dx / d * want, dy / d * want) if d > 1e-6 else (0.0, 0.0)
        ax, ay = wx - self.vx, wy - self.vy
        a = math.hypot(ax, ay)
        if a > gt.accel:
            ax, ay = ax / a * gt.accel, ay / a * gt.accel
        self.vx += ax
        self.vy += ay
        dt = 1.0 / t.sim.fps
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.stride += math.hypot(self.vx, self.vy) * dt
        self.facing = math.atan2(puck.y - self.y, puck.x - self.x)
        if self.pose_ticks:
            self.pose_ticks -= 1
            if not self.pose_ticks:
                self.pose = "ready"

    def _save_kind(self, dx, dy, z):
        """Cosmetic: the save that matches where the puck met him. His glove is on his left
        (facing the puck), the blocker on his right; low shots wide of him are a sprawl."""
        side = -math.sin(self.facing) * dx + math.cos(self.facing) * dy      # + = his left
        if z > 1.6:
            return "glove" if side > 0 else "blocker"
        return "sprawl" if abs(side) > 2.4 else "butterfly"

    def try_save(self, puck, t, rng):
        """Called each tick while a shot at this goalie's net is live. Returns an event or None."""
        gt = t.goalie
        if puck.carrier is not None or puck.in_net or puck.shot != self.sign or puck.shot_resolved:
            return None
        if puck.z > gt.save_height:
            return None
        d = math.hypot(puck.x - self.x, puck.y - self.y)
        prev = self.tags_prev_d
        self.tags_prev_d = d
        if d > gt.reach_radius:
            return None
        # Judge the shot at its closest approach: once it reaches the goalie's line or stops
        # getting closer. (Judging on first entering the reach circle would always be at the edge.)
        reached_plane = (puck.y - self.y) * self.sign >= 0
        if not reached_plane and (prev is None or d < prev):
            return None
        sp = puck.speed
        if d <= gt.body_radius:
            p = 1.0
        else:
            reach = (d - gt.body_radius) / (gt.reach_radius - gt.body_radius)
            p = (self.rating * gt.save_base
                 * (1.0 - gt.save_speed_penalty * min(1.0, sp / 100.0))
                 * (1.0 - gt.save_reach_penalty * reach))
            p += getattr(gt, "set_bonus", 0.0) * getattr(puck, "windup", 0.0)   # a telegraphed slap: he's set
        puck.shot_resolved = True
        if rng.random() >= p:
            return ("goalie_miss", sp)
        self.saves += 1
        if sp < gt.freeze_speed and puck.z < 2.0:
            puck.vx = puck.vy = puck.vz = 0.0
            puck.x, puck.y, puck.z = self.x, self.y - self.sign * 0.6, 0.0
            puck.frozen = True
            self.pose, self.pose_ticks = "cover", gt.freeze_ticks
            return ("freeze", sp)
        # rebound: back out toward the slot, scattered
        nx, ny = puck.x - self.x, puck.y - self.y
        if math.hypot(nx, ny) < 1e-6:
            nx, ny = 0.0, -self.sign
        ang = math.atan2(ny, nx)
        if math.sin(ang) * self.sign > -0.2:            # never kick it into his own net
            ang = -self.sign * math.pi / 2
        ang += math.radians(rng.uniform(-35, 35))
        out = sp * gt.rebound_e
        puck.vx, puck.vy = math.cos(ang) * out, math.sin(ang) * out
        puck.vz = rng.uniform(0.0, 6.0)
        puck.y = self.y - self.sign * (gt.body_radius + 0.3)
        puck.shot = 0
        self.save_kind = self._save_kind(nx, ny, puck.z)
        self.pose, self.pose_ticks = "save", 20
        return ("save", sp)
