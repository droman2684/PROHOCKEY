"""M2 (2-on-2: passing, one-timers, checks, pursuit) and M3 (5-on-5 game flow) tests."""
import math

import pytest

from hockey.game import FACEOFF, FINAL, GOAL, INTERMISSION, LIVE, WHISTLE, Game
from hockey.tuning import Tuning

T = Tuning.load()


def live_game(n=2, human=0, seed=1, period=300):
    """A game past the opening faceoff, with the puck loose at center and the draw decided."""
    g = Game(T, seed=seed, n=n, human=human, period_seconds=period)
    while g.phase == FACEOFF:
        g.step()
    g.faceoff_open = False
    return g


def give(g, sk):
    p = g.puck
    p.carrier, p.last_touch, p.shot, p.pass_to = sk, sk, 0, None
    p.vx = p.vy = p.vz = p.z = 0.0
    p.x, p.y = sk.blade(T.stick.carry_dist)
    if g.human is not None and sk.team == g.human:
        g.controlled = sk


def place(sk, x, y, facing=None, v=(0.0, 0.0)):
    sk.x, sk.y = x, y
    sk.vx, sk.vy = v
    if facing is not None:
        sk.facing = facing


# ----- M2: passing ------------------------------------------------------------------------------
def test_pass_target_is_in_the_stick_cone():
    g = live_game()
    f, d = g.teams[0].skaters
    place(f, 0, 0, facing=math.pi / 2)
    place(d, 20, 10)                          # up and to the right
    assert g.pass_target(f, (1.0, 0.0)) is d   # stick right: he's in the cone
    assert g.pass_target(f, (-1.0, 0.0)) is None


def test_pass_reaches_the_teammate_and_control_follows():
    g = live_game()
    f, d = g.teams[0].skaters
    for o in g.teams[1].skaters:
        place(o, -35, -60)
    place(f, 0, -10, facing=math.pi / 2)
    place(d, 25, 5)
    give(g, f)
    g.step((1.0, 0.0), {"b"}, {"b"})
    assert g.controlled is d
    for _ in range(40):
        g.step(None)
        if g.puck.carrier is d:
            break
    assert g.puck.carrier is d


def test_one_timer_shoots_on_arrival():
    g = live_game()
    f, d = g.teams[0].skaters
    for o in g.teams[1].skaters:
        place(o, -35, -60)
    place(f, -20, 50, facing=0.0)
    place(d, 6, 62, facing=math.pi / 2)
    give(g, f)
    g.step((1.0, 0.0), {"b"}, {"b"})
    assert g.controlled is d
    g.step(None, {"c"}, {"c"})                # C while the pass is on its way
    kinds = []
    for _ in range(40):
        g.step(None)
        kinds += [e for e in g.events if e[0] == "release"]
        if kinds:
            break
    assert kinds and kinds[0][1] == "one-timer" and kinds[0][2] == pytest.approx(T.stick.one_timer_speed, rel=0.15)   # x shot-power rating


# ----- M2: contact -----------------------------------------------------------------------------------
def test_body_check_flattens_and_frees_the_puck():
    g = live_game(human=0)
    me, mate = g.teams[0].skaters
    car = g.teams[1].skaters[0]
    place(mate, -35, -70)
    place(g.teams[1].skaters[1], 35, 70)
    place(car, 0, 0, v=(0.0, -5.0))
    give(g, car)
    place(me, 0, 4.0, v=(0.0, -30.0))
    g.controlled = me
    g.step(None, {"c"}, {"c"})
    assert car.down_ticks > 0
    assert g.puck.carrier is not car
    assert any(e[0] == "check" and e[1] == "down" for e in g.events)


def test_whiffed_check_costs_balance():
    g = live_game(human=0)
    me = g.teams[0].skaters[0]
    for o in g.teams[1].skaters:
        place(o, 30, 60)
    place(me, 0, 0, v=(0.0, 20.0))
    g.controlled = me
    g.step(None, {"c"}, {"c"})
    assert me.recover_ticks > 0 and any(e[0] == "check_miss" for e in g.events)


def test_knocked_down_skater_slides_then_gets_up():
    g = live_game(human=None)
    sk = g.teams[0].skaters[0]
    sk.down_ticks, sk.vx, sk.vy = 10, 20.0, 0.0
    for _ in range(10):
        sk.drive((1.0, 0.0), T, g.rink)
    assert sk.speed < 20.0 * 0.9 ** 9 + 0.5 and sk.down_ticks == 0 and sk.recover_ticks > 0


def test_poke_check_can_strip_the_puck():
    stripped = False
    for seed in range(30):
        g = live_game(human=0, seed=seed)
        me = g.teams[0].skaters[0]
        car = g.teams[1].skaters[0]
        place(car, 0, 0, facing=math.pi / 2)
        give(g, car)
        place(me, 0, 4.5, facing=-math.pi / 2)
        g.controlled = me
        g.step(None, {"a"}, {"a"})
        if g.puck.carrier is not car:
            stripped = True
            break
    assert stripped


# ----- M2: AI ----------------------------------------------------------------------------------------
def test_cpu_defender_pursues_the_carrier():
    g = live_game(human=None)
    car = g.teams[0].skaters[0]
    place(g.teams[0].skaters[1], -35, -80)
    place(car, 0, -40, facing=math.pi / 2)
    give(g, car)
    chaser = g.teams[1].skaters[0]
    place(chaser, 25, 40)
    place(g.teams[1].skaters[1], -30, 75)
    d0 = math.hypot(chaser.x - car.x, chaser.y - car.y)
    for _ in range(45):
        g.step()
        if g.puck.carrier is not car:
            break
    assert math.hypot(chaser.x - car.x, chaser.y - car.y) < d0 - 20


def test_b_on_defense_switches_to_the_skater_nearest_the_puck():
    g = live_game(human=0)
    a, b = g.teams[0].skaters
    place(a, -30, -60)
    place(b, 5, 5)
    car = g.teams[1].skaters[0]
    place(car, 0, 10)
    give(g, car)
    g.controlled = a
    g.step(None, {"b"}, {"b"})
    assert g.controlled is b


def test_skaters_do_not_overlap_or_leave_the_rink():
    g = live_game(n=5, human=None, period=60)
    for _ in range(3000):
        g.step()
        if g.phase == FINAL:
            break
        sks = g.skaters()
        for s in sks:
            assert g.rink.inside(s.x, s.y, T.skating.radius - 0.05)
        if g.phase == LIVE:
            for i in range(len(sks)):
                for j in range(i + 1, len(sks)):
                    d = math.hypot(sks[i].x - sks[j].x, sks[i].y - sks[j].y)
                    assert d > 2 * T.contact.body_radius - 0.6


# ----- M3: faceoffs ----------------------------------------------------------------------------------------
def to_drop(g):
    while g.phase == FACEOFF:
        g.step()


def test_quick_human_swipe_wins_the_draw():
    g = Game(T, seed=4, n=5, human=0)
    to_drop(g)
    g.step(None, {"c"}, {"c"})                 # 1 tick after the drop: earlier than any CPU swipe
    won = [e for e in g.events if e[0] == "faceoff_won"]
    assert won and won[0][1] == 0


def test_no_swipe_loses_the_draw():
    g = Game(T, seed=4, n=5, human=0)
    to_drop(g)
    won = []
    for _ in range(T.faceoff.cpu_swipe_max + 2):
        g.step()
        won += [e for e in g.events if e[0] == "faceoff_won"]
    assert won and won[0][1] == 1


def test_nobody_plays_the_puck_before_the_draw():
    g = Game(T, seed=2, n=5, human=0)
    to_drop(g)
    g.step()
    assert g.puck.carrier is None and getattr(g, "faceoff_open", False)


# ----- M3: clock, periods, stoppages ----------------------------------------------------------------------
def test_clock_runs_2_5x_real_time_only_when_live():
    g = Game(T, seed=1, n=5, human=None)
    c0 = g.clock
    to_drop(g)
    assert g.clock == c0                        # stopped during the faceoff lineup
    for _ in range(60):
        g.step()
        if g.phase != LIVE:
            break
    assert c0 - g.clock == pytest.approx(T.game.clock_rate, rel=0.02)


def test_three_periods_then_final_and_ends_swap():
    g = Game(T, seed=5, n=5, human=None, period_seconds=20, rules={"overtime": "none"})
    attack0 = g.teams[0].attack
    seen = []
    for _ in range(60 * 60 * 5):
        g.step()
        if g.phase == INTERMISSION and (not seen or seen[-1] != g.period):
            seen.append(g.period)
        if g.phase == FINAL:
            break
    assert g.phase == FINAL and g.period == 3 and seen == [1, 2]
    assert g.teams[0].attack == attack0 * 1     # swapped twice (1 -> 2 -> 3)


def test_goal_scores_and_restarts_at_center():
    g = live_game(n=5, human=None)
    p = g.puck
    p.carrier = None
    p.x, p.y, p.vx, p.vy, p.shot = 0.0, g.teams[0].attack * 80.0, 0.0, g.teams[0].attack * 60.0, g.teams[0].attack
    p.shot_resolved = True                      # the goalie already had his chance
    g.teams[1].goalie.x = 20.0                  # pulled out of the way
    for _ in range(30):
        g.step()
        if g.phase == GOAL:
            break
    assert g.phase == GOAL and g.teams[0].score == 1 and g.teams[0].shots == 1
    for _ in range(T.game.goal_ticks + 2):
        g.step()
    assert g.phase == FACEOFF and g.faceoff_dot == (0.0, 0.0)


def test_goalie_cover_whistles_to_the_end_zone_dot():
    g = live_game(n=5, human=None)
    gl = g.teams[1].goalie
    p = g.puck
    p.carrier, p.shot = None, 0
    p.x, p.y, p.vx, p.vy = gl.x + 0.5, gl.y, 0.0, 0.0
    g.step()
    assert g.phase == WHISTLE
    for _ in range(T.game.whistle_ticks + 2):
        g.step()
    assert g.phase == FACEOFF and abs(g.faceoff_dot[0]) == 22.0 and abs(g.faceoff_dot[1]) == 69.0


def test_dead_loose_puck_gets_whistled():
    g = live_game(n=2, human=0)
    for s in g.skaters():
        place(s, -30, -80 if s.team == 0 else 80)
    p = g.puck
    p.carrier, p.x, p.y, p.vx, p.vy = None, 30.0, 0.0, 0.0, 0.0
    for _ in range(T.game.stall_ticks + 5):
        g.step(None)
        for s in g.skaters():                   # keep everyone away
            place(s, -30, -80 if s.team == 0 else 80)
        if g.phase == WHISTLE:
            break
    assert g.phase == WHISTLE


# ----- M3: whole games ---------------------------------------------------------------------------------------
def run_cpu_game(seed, n=5, period=60):
    g = Game(T, seed=seed, n=n, human=None, period_seconds=period)
    for _ in range(60 * 60 * 10):
        g.step()
        p = g.puck
        assert all(math.isfinite(v) for v in (p.x, p.y, p.z, p.vx, p.vy))
        if not (p.in_net or p.dead):
            assert g.rink.inside(p.x, p.y, 0.0)
        if g.phase == FINAL:
            return g
    pytest.fail(f"seed {seed} never finished")


@pytest.mark.parametrize("seed", range(8))
def test_cpu_games_finish_with_hockey_scores(seed):
    g = run_cpu_game(seed)
    goals = sum(tm.score for tm in g.teams)
    shots = sum(tm.shots for tm in g.teams)
    assert 0 <= goals <= 12 and 6 <= shots <= 60
    assert all(tm.shots >= tm.score for tm in g.teams)


def test_two_on_two_with_an_idle_human_finishes():
    g = Game(T, seed=3, n=2, human=0, period_seconds=40)
    for _ in range(60 * 60 * 6):
        g.step(None)
        if g.phase == FINAL:
            break
    assert g.phase == FINAL


def test_same_seed_same_game():
    a, b = run_cpu_game(11, n=5, period=40), run_cpu_game(11, n=5, period=40)
    assert [(tm.score, tm.shots) for tm in a.teams] == [(tm.score, tm.shots) for tm in b.teams]
    assert a.frame == b.frame
