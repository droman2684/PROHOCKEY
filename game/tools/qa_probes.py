"""M9 QA probes.

  exploit     A lone shooter against a settled goalie from a grid of spots: wrist shots aimed
              at a post, full slap shots, and cross-ice one-timers. Flags any spot/shot that
              scores too often (an "unstoppable" move like the classic 16-bit hockey exploits).
  difficulty  The user's team played by the AI (so skill is equal) under easy/normal/hard:
              the CPU's rating boost and the goalie bonus should move the goal differential.
Usage: python game/tools/qa_probes.py exploit|difficulty [--trials N]
"""
import argparse
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hockey.game import FACEOFF, FINAL, GOAL, LIVE, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402

FLAG = 0.40


def _isolate(g, keep):
    for s in g.skaters():
        if not any(s is k for k in keep):
            s.x, s.y, s.vx, s.vy = -36.0, -g.teams[0].attack * 80.0, 0.0, 0.0
            s.regrab = 5


def _setup(t, seed):
    g = Game(t, seed=seed, n=5, human=0, period_seconds=1200, rules={"offsides": False, "icing": False, "penalties": False})
    while g.phase == FACEOFF:
        g.step()
    g.faceoff_open = False
    return g


def trial(t, seed, x, y, kind):
    g = _setup(t, seed)
    a = g.teams[0].attack
    me, mate = g.teams[0].skaters[0], g.teams[0].skaters[1]
    me.x, me.y, me.vx, me.vy = x, a * y, 0.0, 0.0
    me.facing = math.atan2(a * g.rink.goal_line - me.y, -me.x)
    g.controlled = me
    p = g.puck
    if kind == "one-timer":
        mate.x, mate.y, mate.vx, mate.vy = -x if abs(x) > 4 else 20.0, a * (y - 6), 0.0, 0.0
        mate.facing = math.atan2(me.y - mate.y, me.x - mate.x)
        p.carrier, p.last_touch = mate, mate
    else:
        p.carrier, p.last_touch = me, me
    p.x, p.y = (mate if kind == "one-timer" else me).blade(t.stick.carry_dist)
    aim = (1.0, a) if x <= 0 else (-1.0, a)              # far post
    for _ in range(25):                                   # let the goalie set
        _isolate(g, [me, mate])
        g.step(None)
    if kind == "one-timer":
        g.pass_puck(mate, None, target=me)
        g.controlled = me
        g.step(None, {"c"}, {"c"})
    elif kind == "wrist":
        g.step(aim, {"c"}, {"c"})
        g.step(aim)
    else:
        g.step(aim, {"c"}, {"c"})
        for _ in range(t.stick.slap_full_charge + 2):
            g.step(aim, {"c"})
        g.step(aim)
    for _ in range(120):
        _isolate(g, [me, mate])
        g.step(None)
        if g.phase == GOAL:
            return 1
        if g.phase != LIVE or (p.carrier is None and p.speed < 3 and p.shot == 0):
            return 0
    return 0


def exploit(trials):
    t = Tuning.load()
    worst = []
    for kind in ("wrist", "slap", "one-timer"):
        print(f"{kind:9s}", end=" ")
        for y in (55, 65, 75, 82):
            for x in (-28, -14, 0, 14, 28):
                rate = sum(trial(t, 1000 + k, x, y, kind) for k in range(trials)) / trials
                worst.append((rate, kind, x, y))
                print(f"{rate:.2f}", end=" ")
        print()
    worst.sort(reverse=True)
    print("highest:", [(f"{r:.2f}", k, x, y) for r, k, x, y in worst[:5]])
    flagged = [w for w in worst if w[0] > FLAG]
    print("FLAGGED (>%.0f%%):" % (FLAG * 100), flagged or "none")
    return flagged


def difficulty(games):
    t = Tuning.load()
    for diff in ("easy", "normal", "hard"):
        d = []
        for s in range(games):
            g = Game(t, seed=500 + s, n=5, human=0, period_seconds=300, difficulty=diff)
            while g.phase != FINAL:
                h, g.human = g.human, None
                g.step()
                g.human = h
            d.append(g.teams[0].score - g.teams[1].score)
        print(f"{diff:6s} user-team goal differential {statistics.mean(d):+.2f} over {games} games")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("probe", choices=["exploit", "difficulty"])
    ap.add_argument("--trials", type=int, default=20)
    a = ap.parse_args()
    if a.probe == "exploit":
        sys.exit(1 if exploit(a.trials) else 0)
    difficulty(a.trials)
