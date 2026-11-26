"""Calibrate the season quick-sim against the real engine (the baseball project's paired-probe idea).

Plays the same matchups both ways and compares per-team goals, shots, shooting %, OT rate and
how much the better team wins. Usage: python game/tools/season_probe.py [engine_games] [--period 300]
"""
import argparse
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hockey import franchise as fr  # noqa: E402
from hockey.game import FINAL, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("games", type=int, nargs="?", default=16)
    ap.add_argument("--period", type=int, default=300)
    ap.add_argument("--quick", type=int, default=2000, help="quick-sim games")
    a = ap.parse_args()
    t = Tuning.load()
    st = fr.new_state("season", "hbr", {"period_seconds": a.period})
    ids = [x["id"] for x in st["teams"]]
    rng = random.Random(5)
    pairs = [tuple(rng.sample(ids, 2)) for _ in range(a.games)]
    t0 = time.time()
    eg, es, eot = [], [], 0
    for i, (h, aw) in enumerate(pairs):
        g = Game(t, seed=100 + i, n=5, human=None, period_seconds=a.period,
                 teams=(fr.game_team(st, h), fr.game_team(st, aw)))
        while g.phase != FINAL:
            g.step()
        for tm in g.teams:
            eg.append(tm.score - tm.so_goals)
            es.append(tm.shots)
        eot += 1 if g.overtime else 0
    te = time.time() - t0
    qg, qs, qot = [], [], 0
    for i in range(a.quick):
        h, aw = pairs[i % len(pairs)]
        res, _ = fr.quick_game(st, h, aw, rng)
        so = 1 if res["ot"] == "SO" else 0
        winner_h = res["hs"] > res["as"]
        qg += [res["hs"] - (so if winner_h else 0), res["as"] - (so if not winner_h else 0)]
        qs += res["shots"]
        qot += 1 if res["ot"] else 0
    print(f"engine {a.games} games ({te:.0f}s)   quick {a.quick} games")
    print(f"goals/team  engine {statistics.mean(eg):.2f}   quick {statistics.mean(qg):.2f}")
    print(f"shots/team  engine {statistics.mean(es):.1f}   quick {statistics.mean(qs):.1f}")
    print(f"shooting%   engine {sum(eg) / sum(es):.3f}   quick {sum(qg) / sum(qs):.3f}")
    print(f"OT/SO rate  engine {eot / a.games:.2f}   quick {qot / a.quick:.2f}")


if __name__ == "__main__":
    main()
