"""M9 QA soak: many full CPU games with random teams, rules and formats, checked every tick.

Checks: every game reaches FINAL; puck and skaters stay finite and inside the rink; a team
never has zero skaters while live; stats stay consistent (goalie GA = opponent goals, shots >=
goals). Prints a summary and any failures with their seeds (re-run one with --seed0 N --games 1).
Usage: python game/tools/soak.py [--games 1000] [--period 60] [--seed0 0]
"""
import argparse
import math
import random
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hockey import league as lg  # noqa: E402
from hockey.game import FINAL, LIVE, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402


def one(t, league, seed, period):
    rng = random.Random(seed)
    ids = [x["id"] for x in league["teams"]]
    home, away = rng.sample(ids, 2)
    n = 2 if rng.random() < 0.15 else 5
    rules = {"offsides": rng.random() < 0.8, "icing": rng.random() < 0.8, "penalties": rng.random() < 0.85,
             "overtime": rng.choice(["shootout", "ot", "none"]), "line_changes": rng.random() < 0.85}
    g = Game(t, seed=seed, n=n, human=None, period_seconds=period, teams=(home, away), rules=rules,
             difficulty=rng.choice(["easy", "normal", "hard"]), league=league)
    cap = 60 * 60 * 40
    for _ in range(cap):
        g.step()
        p = g.puck
        if not all(math.isfinite(v) for v in (p.x, p.y, p.z, p.vx, p.vy, p.vz)):
            raise AssertionError("puck not finite")
        if not (p.in_net or p.dead) and not g.rink.inside(p.x, p.y, 0.0):
            raise AssertionError(f"puck outside the rink at {p.x:.1f},{p.y:.1f}")
        for s in g.skaters():
            if not g.rink.inside(s.x, s.y, 0.5):
                raise AssertionError(f"skater outside the rink at {s.x:.1f},{s.y:.1f}")
        if g.phase == LIVE and not g.faceoff_open and any(not tm.skaters for tm in g.teams):
            raise AssertionError("a team with no skaters during play")
        if g.phase == FINAL:
            break
    else:
        raise AssertionError("never finished")
    for tm in g.teams:
        opp = g.teams[1 - tm.idx]
        if opp.goalie.stats["ga"] != tm.score - tm.so_goals:
            raise AssertionError("goalie GA mismatch")
        if tm.shots < tm.score - tm.so_goals:
            raise AssertionError("fewer shots than goals")
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=1000)
    ap.add_argument("--period", type=int, default=60)
    ap.add_argument("--seed0", type=int, default=0)
    a = ap.parse_args()
    t, league = Tuning.load(), lg.load()
    t0 = time.time()
    fails, goals, shootouts, ots = [], 0, 0, 0
    for seed in range(a.seed0, a.seed0 + a.games):
        try:
            g = one(t, league, seed, a.period)
            goals += sum(tm.score for tm in g.teams)
            shootouts += 1 if g.shootout else 0
            ots += 1 if g.overtime else 0
        except Exception as e:                       # noqa: BLE001 - report every failure with its seed
            fails.append((seed, repr(e), traceback.format_exc(limit=3)))
        if (seed - a.seed0 + 1) % 100 == 0:
            print(f"{seed - a.seed0 + 1} games, {len(fails)} failures, {time.time() - t0:.0f}s", flush=True)
    n = a.games
    print(f"SOAK {n} games in {time.time() - t0:.0f}s: {len(fails)} failures; {goals / n:.2f} goals/game; "
          f"OT {ots}, shootouts {shootouts}")
    for seed, err, tb in fails[:10]:
        print(f"seed {seed}: {err}\n{tb}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
