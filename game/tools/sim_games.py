"""Balance probe: run CPU-vs-CPU games headless and report scoring, shots and stoppages.
Usage: python game/tools/sim_games.py [games] [--n 5] [--period 300] [--seed0 0]
"""
import argparse
import collections
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hockey.game import FINAL, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402


def play(t, seed, n, period):
    g = Game(t, seed=seed, n=n, human=None, period_seconds=period)
    ev = collections.Counter()
    ticks = 0
    while g.phase != FINAL and ticks < 60 * 60 * 60:
        g.step()
        ticks += 1
        for e in g.events:
            ev[e[0] if e[0] != "release" else "rel_" + e[1]] += 1
            if e[0] == "check":
                ev["check_" + e[1]] += 1
    return g, ev, ticks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("games", type=int, nargs="?", default=20)
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--period", type=int, default=300)
    ap.add_argument("--seed0", type=int, default=0)
    a = ap.parse_args()
    t = Tuning.load()
    t0 = time.time()
    goals, shots, tot = [], [], collections.Counter()
    for s in range(a.seed0, a.seed0 + a.games):
        g, ev, ticks = play(t, s, a.n, a.period)
        assert g.phase == FINAL, f"seed {s} never finished"
        goals.append(sum(tm.score for tm in g.teams))
        shots.append(sum(tm.shots for tm in g.teams))
        tot.update(ev)
    n = a.games
    print(f"{n} games {a.n}-on-{a.n}, {a.period}s periods, {time.time() - t0:.1f}s")
    print(f"goals/game {statistics.mean(goals):.2f} (min {min(goals)} max {max(goals)})  "
          f"shots/game {statistics.mean(shots):.1f}  shooting% {sum(goals) / max(1, sum(shots)):.3f}")
    for k in sorted(tot):
        print(f"  {k:16s} {tot[k] / n:7.1f} per game")


if __name__ == "__main__":
    main()
