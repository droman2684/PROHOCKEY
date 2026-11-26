"""Instant replay (M5): a rolling buffer of drawable snapshots, one per sim step, and a playback
view the arena draws exactly like the live game. Works the same on every render path (it
stores state, not pixels), which avoids the baseball game's GPU-replay gap."""
import copy
from collections import deque
from types import SimpleNamespace


class _TeamView:
    def __init__(self, tm, skaters, goalie):
        self.idx, self.abbr, self.color, self.trim, self.accent = tm.idx, tm.abbr, tm.color, tm.trim, tm.accent
        self.score, self.shots, self.boxed = tm.score, tm.shots, []
        self.skaters, self.goalie = skaters, goalie


class Snapshot:
    """Just enough of the game for Arena.draw."""

    def __init__(self, g):
        self.teams = []
        carrier = None
        for tm in g.teams:
            sks = []
            for s in tm.skaters:
                c = copy.copy(s)
                c.tags = dict(s.tags)
                sks.append(c)
                if g.puck.carrier is s:
                    carrier = c
            gl = copy.copy(tm.goalie)
            gl.seen = None
            self.teams.append(_TeamView(tm, sks, gl))
        self.puck = copy.copy(g.puck)
        self.puck.carrier = carrier
        self.camera = SimpleNamespace(y=g.camera.y, x=0.0)
        self.phase = "LIVE" if g.phase in ("GOAL",) else g.phase
        self.message_team = None

    def humans(self):
        return []


class Replay:
    def __init__(self, seconds=5.0, fps=60):
        self.buf = deque(maxlen=int(seconds * fps))
        self.playing = None
        self.pos = 0.0
        self.speed = 0.7

    def record(self, g):
        if g.phase in ("LIVE", "GOAL") and getattr(g, "camera", None) is not None:
            self.buf.append(Snapshot(g))

    def start(self, seconds=None):
        if not self.buf:
            return False
        frames = list(self.buf)
        if seconds:
            frames = frames[-int(seconds * 60):]
        self.playing, self.pos = frames, 0.0
        return True

    def frame(self):
        """The snapshot to draw now, or None when the replay is over."""
        if not self.playing:
            return None
        i = int(self.pos)
        if i >= len(self.playing):
            self.playing = None
            return None
        self.pos += self.speed
        return self.playing[i]

    def stop(self):
        self.playing = None
