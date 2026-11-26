"""RC #48 smooth frames: a fixed-step clock and render interpolation. Pure logic, no pygame.

Why (research/madden95/findings.md): Madden '95 updates its players only 20-30 times a second
but looks fluid because motion is sub-pixel and scaled by real elapsed time. We already step
at 60 Hz, but a late frame used to run 2-3 steps at once and show only the last one: a visible
jump. Now the simulation keeps a fixed 1/60 s step on a real-time accumulator, and each frame
draws the scene `alpha` of the way from the previous step's state to the current one.
"""


class FrameClock:
    """Turns real elapsed time into whole simulation steps plus a blend fraction."""

    def __init__(self, fps=60, max_steps=3):
        self.dt = 1.0 / fps
        self.max_steps = max_steps
        self.acc = None                     # None = the clock is stopped (menus, pause)

    def reset(self):
        self.acc = None

    def advance(self, elapsed):
        """Add `elapsed` seconds of real time. Returns how many steps to run now. The first
        call after a reset runs exactly one step (the scene was frozen until now)."""
        if self.acc is None:
            self.acc = self.dt
        else:
            # Drop time we can't catch up on (a long hitch): play slows rather than lurching.
            self.acc = min(self.acc + max(0.0, elapsed), self.max_steps * self.dt)
        steps = int(self.acc / self.dt + 1e-9)
        self.acc -= steps * self.dt
        return steps

    @property
    def alpha(self):
        """How far past the last step the display is, 0..1."""
        if self.acc is None:
            return 1.0
        return min(1.0, max(0.0, self.acc / self.dt))


def _things(scenes):
    """Every object with a drawn position in these scenes: players, the ball, the sim camera."""
    out = []
    for v in scenes:
        if v is None:
            continue
        try:
            actors = v.actors()
        except Exception:               # a scene between plays may not have its sides yet
            actors = ()
        out.extend(p for p, _ in actors)
        ball = getattr(v, "ball", None)
        if ball is not None and hasattr(ball, "x"):
            out.append(ball)
        cam = getattr(v, "camera", None)
        if cam is not None:
            out.append(cam)
    return out


_FIELDS = ("x", "y", "z", "focus", "t")


def _state(obj):
    """The numbers to blend: plain attributes only. A ball in flight has x / y / z as
    properties of its clock t, so blending t moves it along its arc."""
    d = getattr(obj, "__dict__", {})
    return {k: d[k] for k in _FIELDS if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool)}


def _where(obj):
    x, y = getattr(obj, "x", None), getattr(obj, "y", None)
    return (x, y) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else None


class Interpolator:
    """Remembers where everything was before the last step; draws in between."""

    def __init__(self, snap_px=48.0):
        # A move bigger than this in one step is a teleport (a new down lines up, a respot):
        # drawn at once, never slid across the field.
        self.snap_px = snap_px
        self.prev = {}
        self._saved = []

    def capture(self, scenes):
        """Call just before a simulation step."""
        self.prev = {id(o): (o, _state(o), _where(o)) for o in _things(scenes)}

    def clear(self):
        self.prev = {}

    def apply(self, scenes, alpha):
        """Move everything to its drawn position. Must be followed by restore().
        Also adds any scene's draw_offsets() (RC #51: a tackle's slide, drawn only)."""
        self._saved = []
        moved = {}
        if alpha < 1.0 and self.prev:
            for o in _things(scenes):
                got = self.prev.get(id(o))
                if got is None or got[0] is not o:
                    continue
                before, now = got[1], _state(o)
                p0, p1 = got[2], _where(o)
                if p0 and p1 and (abs(p1[0] - p0[0]) > self.snap_px or abs(p1[1] - p0[1]) > self.snap_px):
                    continue
                if any(abs(now[k] - before[k]) > self.snap_px for k in ("x", "y", "focus") if k in now and k in before):
                    continue                    # the camera recentring on a new down
                drawn = {k: b + (now[k] - b) * alpha for k, b in before.items() if k in now}
                if drawn:
                    moved[id(o)] = (o, now, drawn)
        for v in scenes:
            offsets = getattr(v, "draw_offsets", None)
            if v is None or offsets is None:
                continue
            table = offsets() if callable(offsets) else {}
            if not table:
                continue
            for p, _ in v.actors():
                off = table.get(id(p))
                if not off:
                    continue
                if id(p) not in moved:
                    now = _state(p)
                    moved[id(p)] = (p, now, {"x": now.get("x", p.x), "y": now.get("y", p.y)})
                d = moved[id(p)][2]
                d["x"] = d.get("x", p.x) + off[0]
                d["y"] = d.get("y", p.y) + off[1]
        for o, now, drawn in moved.values():
            self._saved.append((o, now))
            for k, val in drawn.items():
                setattr(o, k, val)

    def restore(self):
        """Put the simulation's real values back (after drawing)."""
        for o, now in self._saved:
            for k, val in now.items():
                setattr(o, k, val)
        self._saved = []
