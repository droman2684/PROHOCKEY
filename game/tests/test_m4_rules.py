"""M4 tests: lines and fatigue, offsides, icing, penalties and power plays, OT and shootout,
ratings, difficulty and stats."""
import math

import pytest

from hockey import league as lg
from hockey.game import FACEOFF, FINAL, GOAL, LIVE, SHOOTOUT, WHISTLE, Game
from hockey.tuning import Tuning

T = Tuning.load()


def live(human=None, seed=1, **kw):
    g = Game(T, seed=seed, n=5, human=human, **kw)
    while g.phase == FACEOFF:
        g.step()
    g.faceoff_open = False
    return g


def give(g, sk):
    p = g.puck
    p.carrier, p.last_touch, p.shot, p.pass_to = sk, sk, 0, None
    p.vx = p.vy = p.vz = p.z = 0.0
    p.x, p.y = sk.blade(T.stick.carry_dist)


def park(g, team, y):
    for i, s in enumerate(g.teams[team].skaters):
        s.x, s.y, s.vx, s.vy = -30 + 12 * i, y, 0.0, 0.0


# ----- league and ratings ------------------------------------------------------------------------------
def test_league_has_eight_original_teams_with_full_rosters():
    league = lg.load()
    assert len(league["teams"]) == 8
    for t in league["teams"]:
        pos = [p["pos"] for p in t["players"]]
        assert pos.count("G") == 2 and pos.count("C") == 4 and pos.count("LD") == 3
        assert len({p["number"] for p in t["players"]}) == len(t["players"])


def test_faster_rating_means_faster_skater():
    assert lg.speed_mult({"speed": 95}) > lg.speed_mult({"speed": 60})


def test_better_shooter_shoots_harder_and_straighter():
    hi = {"shot_power": 95, "shot_accuracy": 95}
    lo = {"shot_power": 50, "shot_accuracy": 50}
    assert lg.shot_power(hi) > lg.shot_power(lo)
    assert lg.shot_spread(hi) < lg.shot_spread(lo)


def test_hard_difficulty_boosts_the_cpu():
    easy = Game(T, seed=1, human=0, difficulty="easy")
    hard = Game(T, seed=1, human=0, difficulty="hard")
    e = sum(s.r["speed"] for s in easy.teams[1].roster)
    h = sum(s.r["speed"] for s in hard.teams[1].roster)
    assert h > e
    # your own team is never changed
    assert [s.r for s in easy.teams[0].roster] == [s.r for s in hard.teams[0].roster]


# ----- lines and fatigue --------------------------------------------------------------------------------
def test_skating_drains_energy_and_the_bench_restores_it():
    g = live()
    on = g.teams[0].skaters[0]
    off = [s for s in g.teams[0].roster if s not in g.teams[0].skaters][0]
    off.energy = 0.5
    on.vx = T.skating.top_speed
    e0 = on.energy
    for _ in range(60):
        g._fatigue()
    assert on.energy < e0 and off.energy > 0.5


def test_tired_line_changes_at_the_next_faceoff():
    g = live()
    tm = g.teams[0]
    first = list(tm.skaters)
    for s in first:
        s.energy = 0.3
    g.setup_faceoff((0.0, 0.0))
    assert not set(map(id, tm.skaters)) & set(map(id, first))


def test_fatigue_slows_a_skater():
    g = live()
    s = g.teams[0].skaters[0]
    s.energy = 1.0
    g._fatigue()
    fresh = s.speed_rating
    s.energy = 0.0
    g._fatigue()
    assert s.speed_rating < fresh * 0.9


# ----- offsides -------------------------------------------------------------------------------------------
def test_offside_when_a_teammate_is_in_the_zone_first():
    g = live()
    tm = g.teams[0]
    a = tm.attack
    park(g, 1, -a * 60)
    car, early = tm.skaters[0], tm.skaters[1]
    car.x, car.y, car.vx, car.vy, car.facing = 0, a * 22.0, 0, a * 35.0, a * math.pi / 2
    early.x, early.y = 10, a * 40.0
    give(g, car)
    for _ in range(20):
        g.step()
        if g.phase != LIVE:
            break
    assert g.phase == WHISTLE and g.message == "OFFSIDE"


def test_onside_entry_is_not_called():
    g = live()
    tm = g.teams[0]
    a = tm.attack
    park(g, 1, -a * 60)
    for s in tm.skaters:
        s.x, s.y = s.x, a * 5.0
    car = tm.skaters[0]
    car.x, car.y, car.vx, car.vy, car.facing = 0, a * 22.0, 0, a * 35.0, a * math.pi / 2
    give(g, car)
    for _ in range(20):
        g.step()
    assert not any(e[0] == "offside" for e in g.events) and g.message != "OFFSIDE"


# ----- icing -------------------------------------------------------------------------------------------------
def ice_it(g, team):
    tm = g.teams[team]
    a = tm.attack
    for s in g.skaters():
        s.x, s.y, s.vx, s.vy = -35.0, 0.0, 0.0, 0.0
    car = tm.skaters[0]
    car.x, car.y, car.facing = 20.0, -a * 30.0, a * math.pi / 2
    give(g, car)
    g.pass_puck(car, (0.25, a * 1.0))          # a long pass into nobody, past the far goal line
    g.puck.vx, g.puck.vy = 18.0, a * 90.0
    for _ in range(200):
        g.step()
        if g.phase != LIVE:
            break


def test_icing_is_called():
    g = live()
    ice_it(g, 0)
    assert g.phase == WHISTLE and g.message == "ICING"
    assert g.next_spot[1] == -g.teams[0].attack * 69.0     # back in their own end


def test_shorthanded_team_may_ice_it():
    g = live()
    g._assess(g.teams[0].skaters[1], "HOOKING")
    g.phase = LIVE
    ice_it(g, 0)
    assert g.message != "ICING"


# ----- penalties and power plays -------------------------------------------------------------------------------
def test_penalty_puts_a_skater_in_the_box_and_plays_5_on_4():
    g = live()
    off = g.teams[1].skaters[2]
    g._assess(off, "TRIPPING")
    assert len(g.teams[1].skaters) == 4 and off not in g.teams[1].skaters
    assert g.teams[1].boxed and off.stats["pim"] == 2
    g.setup_faceoff(g.next_spot)
    assert len(g.teams[1].skaters) == 4 and len(g.teams[0].skaters) == 5


def test_penalty_expires_with_the_game_clock():
    g = live()
    g._assess(g.teams[1].skaters[2], "TRIPPING")
    g.teams[1].boxed[0][1] = 0.01
    g.phase = LIVE
    g._tick_clock()
    assert not g.teams[1].boxed and len(g.teams[1].skaters) == 5


def test_power_play_goal_ends_the_minor():
    g = live()
    g._assess(g.teams[1].skaters[2], "TRIPPING")
    g.phase = LIVE
    sc = g.teams[0]
    g.touches.append(sc.skaters[0])
    g.puck.last_touch = sc.skaters[0]
    g._on_event(("goal", sc.attack))
    assert not g.teams[1].boxed and g.goals_log[-1][-1] == "PP"


def test_delayed_penalty_whistles_when_the_offenders_touch_it():
    g = live(seed=3)
    carrier = g.teams[0].skaters[0]
    give(g, carrier)
    g.pending_penalty = (g.teams[1].skaters[1], "HOOKING")
    p = g.puck
    p.carrier = None
    for s in g.skaters():
        s.x, s.y = -35.0, -80.0
    thief = g.teams[1].skaters[0]
    thief.x, thief.y, thief.regrab, thief.down_ticks = p.x, p.y - 2.6, 0, 0
    thief.facing = math.pi / 2
    thief.vx = thief.vy = 0.0
    p.vx = p.vy = 0.0
    g._pickups()
    assert g.phase == WHISTLE and g.teams[1].boxed


def test_penalties_happen_but_not_too_often():
    total = 0
    for seed in range(4):
        g = Game(T, seed=seed, n=5, human=None, period_seconds=120)
        while g.phase != FINAL:
            g.step()
        total += g.teams[0].penalties + g.teams[1].penalties
    assert 0 < total <= 4 * 8


# ----- overtime and shootout -----------------------------------------------------------------------------------
def test_tied_regulation_goes_to_overtime_then_sudden_death():
    g = live(period_seconds=10)
    g.period = 3
    g.teams[0].score = g.teams[1].score = 2
    g.clock = 0.0
    g._end_period()
    assert g.overtime and g.message == "END OF REGULATION"
    g._next_period()
    assert g.period_name() == "OT"
    while g.phase == FACEOFF:
        g.step()
    g.faceoff_open = False
    g.touches.append(g.teams[0].skaters[0])
    g.puck.last_touch = g.teams[0].skaters[0]
    g._on_event(("goal", g.teams[0].attack))
    for _ in range(T.game.goal_ticks + 2):
        g.step()
    assert g.phase == FINAL and g.teams[0].score == 3


def test_shootout_decides_a_winner():
    g = live(period_seconds=10)
    g.period, g.overtime = 4, True
    g.teams[0].score = g.teams[1].score = 1
    g.clock = 0.0
    g._end_period()
    assert g.phase == SHOOTOUT
    for _ in range(60 * 60 * 3):
        g.step()
        if g.phase == FINAL:
            break
    assert g.phase == FINAL
    assert abs(g.teams[0].score - g.teams[1].score) == 1
    assert g.goals_log[-1][-1] == "SO"


def test_ties_can_stand_when_overtime_is_off():
    g = live(period_seconds=10, rules={"overtime": "none"})
    g.period = 3
    g.teams[0].score = g.teams[1].score = 2
    g._end_period()
    assert g.phase == FINAL


# ----- stats --------------------------------------------------------------------------------------------------
def test_goal_credits_scorer_and_assists():
    g = live()
    a, b, c = g.teams[0].skaters[:3]
    for s in (c, b, a):
        g.touches.append(s)
    g.puck.last_touch = a
    g._on_event(("goal", g.teams[0].attack))
    assert a.stats["g"] == 1 and b.stats["a"] == 1 and c.stats["a"] == 1
    entry = g.goals_log[-1]
    assert entry[3] == a.info["name"] and len(entry[4]) == 2


def test_full_games_keep_consistent_stats():
    for seed in range(3):
        g = Game(T, seed=seed, n=5, human=None, period_seconds=90)
        while g.phase != FINAL:
            g.step()
        for tm in g.teams:
            goals = sum(s.stats["g"] for s in tm.roster)
            assert goals <= tm.score
            assert g.teams[1 - tm.idx].goalie.stats["ga"] == tm.score - tm.so_goals
            assert tm.shots >= tm.score - tm.so_goals
