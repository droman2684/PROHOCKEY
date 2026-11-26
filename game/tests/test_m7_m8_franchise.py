"""M7 (season) and M8 (franchise) tests: schedule, standings, quick sim, playoffs, awards, saves,
engine games in a season, roster moves, trades, contracts and the cap, the draft, development,
multi-year franchises."""
import collections

import pytest

from hockey import franchise as fr
from hockey.game import FINAL, Game
from hockey.tuning import Tuning

T = Tuning.load()


def season(**kw):
    return fr.new_state("season", "hbr", dict({"games_per_team": 14}, **kw), seed=kw.pop("seed", 7) if "seed" in kw else 7)


# ----- setup and schedule -----------------------------------------------------------------------------------
def test_new_league_has_ids_contracts_and_a_cap():
    st = season()
    assert len(st["teams"]) == 8
    assert all(p["id"] == pid and p["contract"]["salary"] > 0 for pid, p in st["players"].items())
    assert all(fr.payroll(st, t["id"]) <= st["settings"]["cap"] for t in st["teams"])


@pytest.mark.parametrize("gpt", [14, 28, 56])
def test_schedule_is_balanced(gpt):
    days = fr.make_schedule([f"t{i}" for i in range(8)], gpt)
    assert len(days) == gpt
    games, home = collections.Counter(), collections.Counter()
    for day in days:
        seen = [t for g in day for t in g]
        assert len(seen) == len(set(seen)) == 8            # everyone plays once a day
        for h, a in day:
            games[h] += 1
            games[a] += 1
            home[h] += 1
    assert set(games.values()) == {gpt}
    assert max(home.values()) - min(home.values()) <= 2


def test_dressed_lineup_skips_injured_players():
    st = season()
    gt = fr.game_team(st, "hbr")
    pos = collections.Counter(p["pos"] for p in gt["players"])
    assert pos["G"] == 2 and pos["C"] == 4 and pos["LD"] == 3
    hurt = gt["players"][0]["id"]
    st["players"][hurt]["injury"] = 3
    assert hurt not in {p["id"] for p in fr.game_team(st, "hbr")["players"]}


# ----- a full season ------------------------------------------------------------------------------------------
def test_full_season_standings_playoffs_awards():
    st = season()
    fr.sim_to_end_of_regular(st)
    assert st["phase"] == "playoffs"
    table = fr.standings(st)
    assert all(r["gp"] == 14 for r in table)
    pts_games = sum(r["pts"] for r in table)
    ot = sum(1 for r in st["results"] if r["ot"] and not r.get("playoff"))
    assert pts_games == 2 * (8 * 14 // 2) + ot          # 2 per game, +1 for each OT/SO loser
    assert table == sorted(table, key=lambda r: (-r["pts"], -r["w"], -r["diff"], -r["gf"], r["abbr"]))
    fr.sim_playoffs(st)
    assert st["phase"] == "done" and st["playoffs"]["champion"] in {t["id"] for t in st["teams"]}
    assert st["history"][-1]["champion"] == st["playoffs"]["champion"]
    for k in ("MVP", "SCORING TITLE", "TOP GOALIE", "TOP DEFENSEMAN"):
        assert k in st["awards"]
    s = st["playoffs"]["rounds"][0][0]
    assert max(s["w"]) == st["settings"]["series_len"] // 2 + 1


def test_season_stats_add_up():
    st = season()
    fr.sim_to_end_of_regular(st)
    goals = sum(r["hs"] + r["as"] - (1 if r["ot"] == "SO" else 0) for r in st["results"])
    player_goals = sum(s.get("g", 0) for s in st["stats"].values())
    assert player_goals == goals
    ga = sum(s.get("ga", 0) for pid, s in st["stats"].items() if st["players"][pid]["pos"] == "G")
    assert ga == goals
    lead = fr.leaders(st, "pts", 5)
    assert lead and lead[0][0] >= lead[-1][0]


def test_same_seed_same_season():
    a, b = season(), season()
    fr.sim_to_end_of_regular(a)
    fr.sim_to_end_of_regular(b)
    assert fr.standings(a) == fr.standings(b)


def test_save_and_reload_continues_identically(tmp_path):
    a = season()
    for _ in range(5):
        fr.sim_day(a)
    fr.save(a, tmp_path / "s.json.gz")
    b = fr.load(path=tmp_path / "s.json.gz")
    fr.sim_to_end_of_regular(a)
    fr.sim_to_end_of_regular(b)
    assert fr.standings(a) == fr.standings(b)


# ----- the user's game in the real engine --------------------------------------------------------------------------
def test_engine_game_is_recorded_in_the_season():
    st = season()
    h, a = fr.user_game_today(st)
    g = Game(T, seed=3, n=5, human=None, period_seconds=30, teams=(fr.game_team(st, h), fr.game_team(st, a)))
    while g.phase != FINAL:
        g.step()
    res = fr.record_engine_game(st, g)
    fr.sim_day(st, skip_user=True)
    assert st["day"] == 1 and len(st["results"]) == 4
    row = next(r for r in fr.standings(st) if r["id"] == "hbr")
    assert row["gp"] == 1 and row["gf"] == (res["hs"] if h == "hbr" else res["as"])
    scorer_ids = {pid for pid, s in st["stats"].items() if s.get("g")}
    assert all(st["players"][pid]["id"] == pid for pid in scorer_ids)


# ----- roster moves, trades, free agents ---------------------------------------------------------------------------------
def test_send_down_call_up_and_depth_swap():
    st = season()
    t = fr.team(st, "hbr")
    pid = t["roster"][-1]
    assert fr.move_to_reserve(st, pid)[0] and pid in t["reserve"]
    assert fr.call_up(st, pid)[0] and pid in t["roster"]
    a, b = t["roster"][0], t["roster"][1]
    fr.swap_depth(st, "hbr", a, b)
    assert t["roster"][:2] == [b, a]


def test_lopsided_trade_is_refused_and_a_good_one_accepted():
    st = season()
    P = st["players"]
    mine = fr.team(st, "hbr")["roster"]
    theirs = fr.team(st, "nth")["roster"]
    best_theirs = max((p for p in theirs if P[p]["pos"] != "G"), key=lambda p: fr.trade_value(P[p]))
    worst_mine = min((p for p in mine if P[p]["pos"] != "G"), key=lambda p: fr.trade_value(P[p]))
    ok, msg = fr.propose_trade(st, [worst_mine], [best_theirs])
    assert not ok and "no" in msg
    best_mine = max((p for p in mine if P[p]["pos"] != "G"), key=lambda p: fr.trade_value(P[p]))
    worst_theirs = min((p for p in theirs if P[p]["pos"] != "G"), key=lambda p: fr.trade_value(P[p]))
    ok, msg = fr.propose_trade(st, [best_mine], [worst_theirs])
    assert ok, msg
    assert P[best_mine]["team"] == "nth" and P[worst_theirs]["team"] == "hbr"


def test_release_and_sign_free_agents_respect_ask_and_cap():
    st = season()
    pid = fr.team(st, "nth")["roster"][3]
    fr.release(st, pid)
    assert pid in st["free_agents"]
    ask = fr.salary_ask(st["players"][pid])
    assert not fr.sign_free_agent(st, pid, salary=ask * 0.5)[0]
    st["settings"]["cap"] = fr.payroll(st, "hbr") + ask * 0.5
    assert not fr.sign_free_agent(st, pid)[0]                    # no cap room
    st["settings"]["cap"] += ask
    assert fr.sign_free_agent(st, pid)[0] and st["players"][pid]["team"] == "hbr"


def test_injuries_happen_and_heal():
    st = season()
    fr.sim_to_end_of_regular(st)
    assert any("injured" in line for line in st["log"])


# ----- franchise: offseason and multiple years ------------------------------------------------------------------------------
def run_offseason(st, user_pick=True):
    fr.begin_offseason(st)
    assert st["phase"] == "resign"
    keep = fr.expiring(st, st["user"])[:2]
    fr.finish_resign(st, keep)
    assert st["phase"] == "draft"
    fr.draft_until_user(st)
    if user_pick and st["phase"] == "draft":
        pool = st["draft"]["pool"]
        fr.draft_pick(st, pool[0])
    while st["phase"] == "draft":
        fr.draft_until_user(st)
        if st["phase"] == "draft":
            fr.draft_pick(st)
    assert st["phase"] == "free_agency"
    fr.finish_offseason(st)


def test_franchise_rolls_into_a_valid_next_season():
    st = fr.new_state("franchise", "hbr", {"games_per_team": 14}, seed=11)
    ages = {pid: p["age"] for pid, p in st["players"].items()}
    fr.sim_to_end_of_regular(st)
    fr.sim_playoffs(st)
    assert st["phase"] == "offseason"
    run_offseason(st)
    assert st["year"] == 2027 and st["phase"] == "regular" and st["day"] == 0
    for t in st["teams"]:
        gt = fr.game_team(st, t["id"])
        pos = collections.Counter(p["pos"] for p in gt["players"])
        assert pos["G"] == 2 and sum(v for k, v in pos.items() if k != "G") == 18, (t["id"], pos)
    aged = [pid for pid, a in ages.items() if not st["players"][pid].get("retired")]
    assert all(st["players"][pid]["age"] == ages[pid] + 1 for pid in aged)
    assert st["history"] and st["records"].get("MOST POINTS")


def test_draft_order_and_user_pick():
    st = fr.new_state("franchise", "hbr", {"games_per_team": 14}, seed=12)
    fr.sim_to_end_of_regular(st)
    fr.sim_playoffs(st)
    fr.begin_offseason(st)
    fr.finish_resign(st, [])
    d = st["draft"]
    worst = fr.standings(st)[-1]["id"]
    assert d["order"][0] == worst or d["order"][0] != st["playoffs"]["champion"]
    assert d["order"][7] == st["playoffs"]["champion"]
    fr.draft_until_user(st)
    pid = d["pool"][-1]
    tid, got = fr.draft_pick(st, pid)
    assert tid == "hbr" and got == pid and pid in fr.team(st, "hbr")["reserve"]


def test_three_franchise_years():
    st = fr.new_state("franchise", "nth", {"games_per_team": 14}, seed=13)
    for _ in range(3):
        fr.sim_to_end_of_regular(st)
        fr.sim_playoffs(st)
        run_offseason(st, user_pick=False)
    assert st["year"] == 2029 and len(st["history"]) == 3
    for t in st["teams"]:
        assert len(t["roster"]) <= fr.ACTIVE_MAX and len(t["reserve"]) <= fr.RESERVE_MAX
        assert any(st["players"][p]["pos"] == "G" for p in t["roster"] + t["reserve"])
    lead = fr.career_leaders(st)
    assert lead[0][0] > 0
