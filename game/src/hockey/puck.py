"""The puck: a 3D body (specs/puck-spec.md). Gravity and no drag in the air, constant friction
on the ice, restitution off the ice, boards, posts and the outside of the nets.

A goal is the whole puck crossing the goal line between the posts, under the bar, moving in
through the mouth. Once in, it stays in the net until the next reset.
"""
import math
from dataclasses import dataclass


@dataclass
class Puck:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    carrier: object = None
    last_touch: object = None
    in_net: int = 0                   # +1 / -1 once it is in the top / bottom net
    dead: bool = False                # out of play (over the glass)
    shot: int = 0                     # net (+1/-1) a live shot is heading for, 0 = not a shot
    shot_resolved: bool = False       # the goalie has already had his chance at this shot
    frozen: bool = False              # covered by a goalie (whistle)
    pass_to: object = None            # intended receiver of a pass in flight
    shooter: object = None            # who took the latest shot
    windup: float = 0.0               # 0..1: how telegraphed the shot was (slap wind-up length)

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def release(self, vx, vy, vz):
        self.carrier = None
        self.vx, self.vy, self.vz = vx, vy, vz

    def step(self, t, rink):
        """Advance one tick. Returns a list of event tuples."""
        events = []
        if self.carrier is not None:
            c = self.carrier
            self.x, self.y = c.blade(t.stick.carry_dist)
            hit = rink.board_contact(self.x, self.y, t.puck.radius)
            if hit is not None:                      # blade against the boards: the puck stays on the ice
                self.x += hit[0] * hit[2]
                self.y += hit[1] * hit[2]
            self.z = self.vz = 0.0
            self.vx, self.vy = c.vx, c.vy
            return events
        if self.dead:
            return events
        p = t.puck
        dt = 1.0 / t.sim.fps
        px, py = self.x, self.y
        if self.z > 0.0 or self.vz > 0.0:
            self.vz -= p.gravity * dt
        else:
            sp = self.speed
            if sp > 0:
                k = max(0.0, sp - p.ice_friction * dt) / sp
                self.vx *= k
                self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        if self.z <= 0.0:
            self.z = 0.0
            if self.vz < 0:
                self.vz = -self.vz * p.ice_bounce
                if self.vz < p.settle_vz:
                    self.vz = 0.0
        if self.in_net:
            self._hold_in_net(rink)
            return events
        events += self._goal_line(px, py, t, rink)
        if self.in_net:
            return events
        events += self._posts_and_frames(t, rink)
        events += self._boards(t, rink)
        return events

    # ----- collisions -------------------------------------------------------------------
    def _boards(self, t, rink):
        p = t.puck
        hit = rink.board_contact(self.x, self.y, p.radius)
        if hit is None:
            return []
        nx, ny, depth, kind = hit
        if self.z > rink.glass:
            self.dead = True
            return [("out_of_play", self.x, self.y)]
        self.x += nx * depth
        self.y += ny * depth
        vn = self.vx * nx + self.vy * ny
        if vn >= 0:
            return []
        e = {"side": p.board_e_side, "end": p.board_e_end, "corner": p.board_e_corner}[kind]
        tx, ty = self.vx - vn * nx, self.vy - vn * ny
        self.vx = tx * p.board_tangent - e * vn * nx
        self.vy = ty * p.board_tangent - e * vn * ny
        return [("boards", kind, abs(vn))]

    def _goal_line(self, px, py, t, rink):
        r = t.puck.radius
        for sign, g in rink.nets():
            # crossing the goal line toward the end boards, through the mouth
            # The center crossing the plane stands in for "the whole puck over the line": at
            # 60 Hz a shot moves 1-2 ft a tick, more than the puck's 3 in radius.
            before = (py - g) * sign < 0
            after = (self.y - g) * sign >= 0
            if before and after and abs(self.x) < rink.net_hw - r and self.z < rink.net_h:
                self.in_net = sign
                return [("goal", sign)]
        return []

    def _hold_in_net(self, rink):
        x0, x1, y0, y1 = rink.net_box(self.in_net)
        self.x = min(max(self.x, x0 + 0.2), x1 - 0.2)
        self.y = min(max(self.y, y0 + 0.2), y1 - 0.2)
        self.vx *= 0.8
        self.vy *= 0.8

    def _posts_and_frames(self, t, rink):
        p = t.puck
        ev = []
        if self.z >= rink.net_h:
            return ev
        for sign, g in rink.nets():
            for post_x in (-rink.net_hw, rink.net_hw):
                dx, dy = self.x - post_x, self.y - g
                d = math.hypot(dx, dy)
                lim = 0.2 + p.radius
                if 1e-6 < d < lim:
                    nx, ny = dx / d, dy / d
                    self.x, self.y = post_x + nx * lim, g + ny * lim
                    vn = self.vx * nx + self.vy * ny
                    if vn < 0:
                        self.vx -= (1 + p.post_e) * vn * nx
                        self.vy -= (1 + p.post_e) * vn * ny
                        ev.append(("post", sign))
            # the outside of the net (sides and back are solid; the mouth is handled above)
            x0, x1, y0, y1 = rink.net_box(sign)
            # Only behind the goal-line plane: a puck in front of the mouth is open ice, and one
            # coming through the mouth was already counted as a goal above.
            behind = (self.y - g) * sign > 0
            if behind and x0 - p.radius < self.x < x1 + p.radius and y0 - p.radius < self.y < y1 + p.radius:
                faces = [(self.x - (x0 - p.radius), -1, 0), ((x1 + p.radius) - self.x, 1, 0)]
                back = y1 if sign > 0 else y0
                faces.append((abs(self.y - back), 0, sign))
                _, nx, ny = min(faces)
                if nx:
                    self.x = (x0 - p.radius) if nx < 0 else (x1 + p.radius)
                else:
                    self.y = back + sign * p.radius
                vn = self.vx * nx + self.vy * ny
                if vn < 0:
                    self.vx -= 1.3 * vn * nx
                    self.vy -= 1.3 * vn * ny
                ev.append(("net_frame", sign))
        return ev
