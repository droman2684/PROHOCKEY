"""Skater movement: the momentum model measured from NHL '94 (specs/skating-spec.md).

Holding the stick pushes along it (thrust minus speed drag, capped at top speed), with extra
grip bleeding off the sideways component so turns carve rather than snap. Pushing against
the motion brakes. Letting go glides (x0.985 per tick). Shared by humans and AI.
"""
import math
from dataclasses import dataclass, field


def norm(x, y):
    m = math.hypot(x, y)
    return (x / m, y / m) if m > 1e-9 else (0.0, 0.0)


def angle_diff(a, b):
    """Signed smallest difference a - b in radians."""
    return (a - b + math.pi) % (2 * math.pi) - math.pi


@dataclass
class Skater:
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    facing: float = math.pi / 2          # radians; pi/2 = toward the top net
    team: int = 0
    number: int = 9
    speed_rating: float = 1.0            # scales top speed and thrust (ratings come in M4)
    burst_left: int = 0
    burst_cool: int = 0
    stride: float = 0.0                  # distance skated, drives the stride animation
    winding: bool = False                # slap-shot wind-up in progress
    regrab: int = 0
    z: float = 0.0                       # kept for the interpolator (skaters stay on the ice)
    strength: float = 1.0                # body-check weight (ratings come in M4)
    pos: str = "C"                       # position label: C, LW, RW, LD, RD (or F, D in 2-on-2)
    down_ticks: int = 0                  # knocked down by a check: no control, sliding
    recover_ticks: int = 0               # after a missed check / getting up: weak control
    check_cool: int = 0
    poke_cool: int = 0
    one_timer: bool = False              # C pressed while a pass is on its way to this skater
    tags: dict = field(default_factory=dict)

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy)

    def blade(self, reach):
        """Where the stick blade (and a carried puck) sits."""
        return self.x + math.cos(self.facing) * reach, self.y + math.sin(self.facing) * reach

    def start_burst(self, t):
        if self.burst_cool == 0 and self.burst_left == 0:
            self.burst_left = t.skating.burst_ticks
            self.burst_cool = t.skating.burst_cooldown + t.skating.burst_ticks

    def drive(self, stick, t, rink):
        """One tick. stick = unit vector (sx, sy) or None."""
        s = t.skating
        for k in ("check_cool", "poke_cool", "recover_ticks"):
            if getattr(self, k):
                setattr(self, k, getattr(self, k) - 1)
        anim = self.tags.get("anim")                    # cosmetic pose timer (render reads it)
        if anim:
            self.tags["anim"] = (anim[0], anim[1] - 1) if anim[1] > 1 else None
        if not self.recover_ticks and not self.down_ticks:
            self.tags.pop("was_down", None)
        if self.down_ticks:
            self.tags["was_down"] = True
            # Flattened: slide to a stop (Madden '95 tackle slide decays ~0.85/frame; ice is slicker).
            self.down_ticks -= 1
            if not self.down_ticks:
                self.recover_ticks = t.contact.getup_ticks
            stick = None
            self.winding = False
            self.vx *= t.contact.down_slide
            self.vy *= t.contact.down_slide
        burst = self.burst_left > 0
        top = s.top_speed * self.speed_rating * (s.burst_speed if burst else 1.0)
        thrust = s.accel_thrust * self.speed_rating * (s.burst_thrust if burst else 1.0)
        sp = self.speed
        self.tags["coast"] = stick is None              # cosmetic: no push, so he's drawn gliding
        if self.winding:
            # Winding up a slap shot: coast, no push.
            self.vx *= t.stick.windup_glide
            self.vy *= t.stick.windup_glide
        elif stick is not None:
            sx, sy = stick
            if self.recover_ticks:
                thrust *= 0.35
            along = self.vx * sx + self.vy * sy
            if sp > 1.0 and along < -0.3 * sp:
                # Stick against the motion: dig in and brake.
                dec = min(sp, s.brake_thrust + s.brake_drag * sp)
                ux, uy = self.vx / sp, self.vy / sp
                self.vx -= ux * dec
                self.vy -= uy * dec
            else:
                self.vx += sx * thrust - self.vx * s.accel_drag
                self.vy += sy * thrust - self.vy * s.accel_drag
                along = self.vx * sx + self.vy * sy
                px, py = self.vx - sx * along, self.vy - sy * along
                self.vx -= px * s.grip
                self.vy -= py * s.grip
            sp = self.speed
            if sp > top:
                self.vx *= top / sp
                self.vy *= top / sp
            target = math.atan2(sy, sx)
            d = angle_diff(target, self.facing)
            self.facing += max(-s.turn_rate, min(s.turn_rate, d))
        if self.down_ticks or self.winding:
            pass                                 # already slowed above
        elif stick is None:
            self.vx *= s.glide
            self.vy *= s.glide
            if self.speed < 0.05:
                self.vx = self.vy = 0.0
        dt = 1.0 / t.sim.fps
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.stride += self.speed * dt
        self._boards(t, rink)
        if self.burst_left:
            self.burst_left -= 1
        if self.burst_cool:
            self.burst_cool -= 1
        if self.regrab:
            self.regrab -= 1

    def _boards(self, t, rink):
        hit = rink.board_contact(self.x, self.y, t.skating.radius)
        if hit is None:
            return
        nx, ny, depth, _ = hit
        self.x += nx * depth
        self.y += ny * depth
        vn = self.vx * nx + self.vy * ny
        if vn < 0:                           # moving into the boards: stop, slight push back
            k = 1.0 + t.skating.board_bounce
            self.vx -= k * vn * nx
            self.vy -= k * vn * ny

    def push_out_of_box(self, box, rad):
        """Keep the skater out of a solid rectangle (a net frame)."""
        x0, x1, y0, y1 = box
        cx, cy = min(max(self.x, x0), x1), min(max(self.y, y0), y1)
        dx, dy = self.x - cx, self.y - cy
        d = math.hypot(dx, dy)
        if d >= rad:
            return
        if d < 1e-6:                          # center inside the box: leave by the nearest face
            opts = [(self.x - x0, -1, 0), (x1 - self.x, 1, 0), (self.y - y0, 0, -1), (y1 - self.y, 0, 1)]
            _, nx, ny = min(opts)
            dx, dy, d = nx, ny, 0.0
        else:
            dx, dy = dx / d, dy / d
        self.x += dx * (rad - d)
        self.y += dy * (rad - d)
        vn = self.vx * dx + self.vy * dy
        if vn < 0:
            self.vx -= vn * dx
            self.vy -= vn * dy
