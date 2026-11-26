"""M1 simulation tests: the NHL '94-measured feel, the rink rules, shooting and the goalie."""
import json
import math
import random

import pytest

from hockey.drill import GOAL, LIVE, SkateShootDrill, stick_from_dpad
from hockey.puck import Puck
from hockey.rink import Rink
from hockey.skater import Skater
from hockey.tuning import PATH, Tuning

T = Tuning.load()
UP = (0.0, 1.0)


def run(s, stick, n, rink):
    for _ in range(n):
        s.drive(stick, T, rink)


# ----- tuning ----------------------------------------------------------------------------------
def test_every_tuning_number_has_a_why():
    data = json.loads(PATH.read_text(encoding="utf-8"))
    for sec, vals in data.items():
        why = vals.get("why", {})
        for k in vals:
            if k != "why":
                assert k in why and why[k].strip(), f"{sec}.{k} has no why"


# ----- skating (specs/skating-spec.md) ------------------------------------------------------------
def test_top_speed_is_capped_at_measured_41_5():
    rink, s = Rink(T), Skater(y=-90)
    run(s, UP, 200, rink)
    assert s.speed == pytest.approx(T.skating.top_speed, rel=0.01)


def test_reaches_95_percent_in_about_a_second():
    rink, s = Rink(T), Skater(y=-90)
    n = 0
    while s.speed < 0.95 * T.skating.top_speed:
        s.drive(UP, T, rink)
        n += 1
    assert 50 <= n <= 80          # NHL '94: ~60-75 frames


def test_glide_decays_0985_per_tick():
    rink, s = Rink(T), Skater(y=-80)
    run(s, UP, 120, rink)
    v0 = s.speed
    run(s, None, 30, rink)
    assert s.speed == pytest.approx(v0 * 0.985 ** 30, rel=0.02)


def test_glide_carries_about_two_seconds():
    rink, s = Rink(T), Skater(y=-90)
    run(s, UP, 100, rink)
    n = 0
    while s.speed > 0.1 * T.skating.top_speed:
        s.drive(None, T, rink)
        n += 1
    assert 120 <= n <= 170


def test_reversing_the_stick_brakes_hard():
    rink, s = Rink(T), Skater(y=-90)
    run(s, UP, 120, rink)
    v0 = s.speed
    run(s, (0.0, -1.0), 24, rink)
    assert s.speed < 0.35 * v0 or s.vy < 0    # NHL '94 shed ~70% in 24 frames


def test_turns_carve_not_snap():
    rink, s = Rink(T), Skater(y=-60)
    run(s, UP, 90, rink)
    s.drive((1.0, 0.0), T, rink)
    assert s.vy > 0.8 * T.skating.top_speed   # one tick later: still mostly going up
    run(s, (1.0, 0.0), 40, rink)
    assert s.vx > abs(s.vy)                   # but it does come round


@pytest.mark.parametrize("stick", [(1, 0), (-1, 0), (0, 1), (0, -1), (0.7071, 0.7071), (-0.7071, -0.7071)])
def test_skater_never_leaves_the_rink(stick):
    rink, s = Rink(T), Skater()
    for _ in range(900):
        s.drive(stick, T, rink)
        assert rink.inside(s.x, s.y, T.skating.radius - 0.01)


# ----- puck (specs/puck-spec.md) ----------------------------------------------------------------------
def test_air_has_gravity_and_no_drag():
    rink = Rink(T)
    p = Puck(y=-50, vy=40.0, vz=12.0, z=0.01)
    vy0 = p.vy
    p.step(T, rink)
    vz1 = p.vz
    for _ in range(10):
        p.step(T, rink)
    assert p.vy == pytest.approx(vy0)
    assert vz1 - p.vz == pytest.approx(10 * T.puck.gravity / 60, rel=0.01)


def test_ice_friction_is_constant():
    rink = Rink(T)
    for v in (10.0, 60.0):
        p = Puck(x=0, y=-60, vx=0, vy=v)
        p.step(T, rink)
        assert v - p.vy == pytest.approx(T.puck.ice_friction / 60, rel=0.01)


def test_puck_never_escapes():
    rink, rng = Rink(T), random.Random(4)
    for _ in range(40):
        a = rng.uniform(0, 2 * math.pi)
        p = Puck(x=rng.uniform(-30, 30), y=rng.uniform(-60, 60),
                 vx=math.cos(a) * 100, vy=math.sin(a) * 100, vz=rng.uniform(0, 5))
        for _ in range(600):
            p.step(T, rink)
            if p.dead or p.in_net:
                break
            assert rink.inside(p.x, p.y, 0.0)


def test_puck_into_mouth_is_a_goal():
    rink = Rink(T)
    p = Puck(x=0.5, y=80, vy=50)
    evs = sum((p.step(T, rink) for _ in range(30)), [])
    assert ("goal", 1) in evs and p.in_net == 1


def test_puck_from_behind_the_net_is_not_a_goal():
    rink = Rink(T)
    p = Puck(x=0.0, y=97, vy=-40)
    evs = sum((p.step(T, rink) for _ in range(40)), [])
    assert not any(e[0] == "goal" for e in evs)
    assert p.y > rink.goal_line


def test_wide_shot_is_not_a_goal():
    rink = Rink(T)
    p = Puck(x=4.5, y=80, vy=60)
    evs = sum((p.step(T, rink) for _ in range(30)), [])
    assert not any(e[0] == "goal" for e in evs)


def test_high_shot_over_the_bar_is_not_a_goal():
    rink = Rink(T)
    p = Puck(x=0, y=85, vy=60, z=5.0)
    evs = sum((p.step(T, rink) for _ in range(10)), [])
    assert not any(e[0] == "goal" for e in evs)


# ----- drill: shooting, goalie, determinism ------------------------------------------------------------
def skate_and_shoot(d, hold, aim=0.0, approach=70):
    """Skate up ice, then shoot holding C for `hold` ticks. Returns the release events."""
    for _ in range(approach):
        d.step(UP)
    stick = (aim, 1.0) if aim else UP
    d.step(stick, held={"c"}, pressed={"c"})
    for _ in range(hold - 1):
        d.step(stick, held={"c"})
    d.step(stick)
    return [e for e in d.events if e[0] == "release"]


def test_tap_c_is_a_wrist_shot():
    d = SkateShootDrill(T, seed=3)
    rel = skate_and_shoot(d, 2)
    assert rel and rel[0][1] == "wrist" and rel[0][2] == pytest.approx(T.stick.wrist_speed)


def test_full_hold_is_a_full_slap_shot():
    d = SkateShootDrill(T, seed=3)
    rel = skate_and_shoot(d, T.stick.slap_full_charge + 5)
    assert rel and rel[0][1] == "slap" and rel[0][2] == pytest.approx(T.stick.slap_speed_max)


def test_winding_up_coasts():
    d = SkateShootDrill(T, seed=3)
    for _ in range(70):
        d.step(UP)
    v0 = d.skater.speed
    d.step(UP, held={"c"}, pressed={"c"})
    for _ in range(20):
        d.step(UP, held={"c"})
    assert d.skater.winding and d.skater.speed < v0


def outcome(seed, hold, aim):
    d = SkateShootDrill(T, seed=seed)
    skate_and_shoot(d, hold, aim)
    for _ in range(200):
        if d.phase != LIVE:
            break
        d.step(None)
    return d.stats


def test_goalie_saves_most_but_not_all():
    g = s = 0
    for seed in range(120):
        st = outcome(seed, [2, 20, 45][seed % 3], [-1.0, 0.0, 1.0, 0.5][seed % 4])
        g += st["goals"]
        s += st["saves"]
    total = g + s
    assert total >= 80
    assert 0.55 <= s / total <= 0.92, (g, s)


def test_same_seed_same_game():
    a, b = outcome(7, 30, -1.0), outcome(7, 30, -1.0)
    assert a == b


def test_goal_banner_then_reset():
    for seed in range(60):
        d = SkateShootDrill(T, seed=seed)
        skate_and_shoot(d, 45, 1.0)
        for _ in range(120):
            d.step(None)
            if d.phase == GOAL:
                break
        if d.phase == GOAL:
            for _ in range(T.drill.banner_ticks + 2):
                d.step(None)
            assert d.phase == LIVE and d.puck.carrier is d.skater
            return
    pytest.fail("no goal in 60 tries")


def test_stick_from_dpad_up_is_toward_top_net():
    assert stick_from_dpad(0, -1) == pytest.approx((0.0, 1.0))
    assert stick_from_dpad(0, 0) is None
