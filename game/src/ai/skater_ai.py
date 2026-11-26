"""What a CPU skater does this tick: decide(game, skater) -> (stick, actions).

States (explicit, per CLAUDE.md's offensive/defensive AI breakdown):
  CARRY     has the puck: drive to the slot, weave off the nearest defender, shoot in range,
            pass when pressured and a teammate is open with a clear lane.
  SUPPORT   teammate has it: fill a lane relative to the puck (wingers wide, D at the points).
  PURSUE    other team has it, I'm the nearest: chase on an intercept angle, check / poke in range.
  MARK      other team has it: cover an opponent, staying goal-side of him.
  CHASE     loose puck and I'm my team's nearest: go get it.
  POSITION  loose puck, not nearest: hold a formation spot around the puck.
Actions: "pass", "wrist", "slap:N" (wind-up ticks), "check", "poke", "burst".
NHL '94's AI isn't decoded yet (R6.3); these are our behaviors.
"""
import math

from ai.pursuit import intercept, steer

SUPPORT_SPOTS = {     # (x offset from puck x weighting, v ahead of the puck) in attack-frame feet
    "C": (0.25, 8.0, 0.0), "F": (0.0, 14.0, 15.0),
    "LW": (0.0, 12.0, -20.0), "RW": (0.0, 12.0, 20.0), "W": (0.0, 12.0, 20.0),
    "LD": (0.0, -22.0, -16.0), "RD": (0.0, -22.0, 16.0), "D": (0.3, -20.0, 0.0),
}


def _roles(g, team):
    """Per tick and team: who pursues/chases (the nearest), and man-marking assignments."""
    key = ("roles", team.idx)
    if key in g._cache:
        return g._cache[key]
    p = g.puck
    mine = [s for s in team.skaters if not s.down_ticks and not g.is_human(s)]
    target = p.carrier if p.carrier is not None else p
    chaser = None
    if mine:
        human = g.ctrl.get(team.idx) if team.idx in g.humans() else None
        # The human usually chases on his own; a CPU teammate still goes if he's clearly closer.
        cands = sorted(mine, key=lambda s: math.hypot(s.x - target.x, s.y - target.y))
        chaser = cands[0]
        if human is not None and not human.down_ticks:
            hd = math.hypot(human.x - target.x, human.y - target.y)
            if hd < math.hypot(chaser.x - target.x, chaser.y - target.y) + 6:
                chaser = None
    marks = {}
    if p.carrier is not None and p.carrier.team != team.idx:
        opps = [o for o in g.opp_of(team.skaters[0]).skaters if o is not p.carrier]
        free = [s for s in mine if s is not chaser]
        pairs = sorted(((math.hypot(s.x - o.x, s.y - o.y), i, j) for i, s in enumerate(free) for j, o in enumerate(opps)))
        used_s, used_o = set(), set()
        for _, i, j in pairs:
            if i in used_s or j in used_o:
                continue
            used_s.add(i)
            used_o.add(j)
            marks[id(free[i])] = opps[j]
    g._cache[key] = (chaser, marks)
    return chaser, marks


def decide(g, sk):
    t, p = g.t, g.puck
    team = g.team_of(sk)
    a = team.attack
    acts = []
    if p.carrier is sk:
        return _carry(g, sk, team, acts)
    # Gassed and the play is in the far half: head for the bench gate for a change on the fly.
    if (getattr(sk, "energy", 1.0) < t.fatigue.fly_change_at and g.rules.get("line_changes") and g.n >= 3
            and p.y * a > 10 and not (p.carrier is None and _roles(g, team)[0] is sk)):
        return steer(sk, t.rink.bench_x, -a * t.rink.bench_y, 1.0), acts
    chaser, marks = _roles(g, team)
    if p.carrier is not None and p.carrier.team == sk.team:
        return _support(g, sk, a), acts
    if p.carrier is not None:
        car = p.carrier
        if sk is chaser:
            tx, ty = intercept(sk, car.x, car.y, car.vx, car.vy, t.skating.top_speed)
            stick = steer(sk, tx, ty, arrive=0.5)
            d = math.hypot(car.x - sk.x, car.y - sk.y)
            m = g.ai_mult(sk)
            if d < t.contact.check_range and not sk.check_cool and g.rng.random() < t.ai.check_chance * m:
                acts.append("check")
            elif d < t.contact.poke_range + 1.5 and not sk.poke_cool and g.rng.random() < t.ai.poke_chance_tick * m:
                acts.append("poke")
            return stick, acts
        opp = marks.get(id(sk))
        own_net_y = -a * t.rink.goal_line
        if opp is not None:
            # goal-side of the man: between him and our net
            dx, dy = 0.0 - opp.x, own_net_y - opp.y
            d = math.hypot(dx, dy) or 1.0
            return steer(sk, opp.x + dx / d * 5.0, opp.y + dy / d * 5.0, t.ai.arrive_dist), acts
        return steer(sk, 0.0, own_net_y + a * 18.0, t.ai.arrive_dist), acts
    # loose puck
    if p.in_net or p.frozen or p.dead:
        return None, acts
    if sk is chaser:
        tx, ty = intercept(sk, p.x, p.y, p.vx, p.vy, t.skating.top_speed, lead=1.0)
        return steer(sk, tx, ty, arrive=0.3), acts
    return _support(g, sk, a, loose=True), acts


def _support(g, sk, a, loose=False):
    """Fill a lane relative to the puck, in the attack frame (v grows toward the net we attack)."""
    p = g.puck
    t = g.t
    wx, ahead, x_off = SUPPORT_SPOTS.get(sk.pos, (0.0, 10.0, 0.0))
    v_p = p.y * a
    if loose:
        ahead *= 0.5
    v = v_p + ahead
    if sk.pos in ("LD", "RD", "D"):
        v = min(v, 30.0) if v_p > 25 else v         # D hold the blue line in the attack zone
    v = max(-82.0, min(78.0, v))
    if g.rules.get("offsides") and v_p < t.rink.blue_line:
        v = min(v, t.rink.blue_line - 5.0)           # stay onside (with room to glide) until the puck is in
    x = p.x * wx + x_off
    x = max(-36.0, min(36.0, x))
    return steer(sk, x, v * a, t.ai.arrive_dist)


def _carry(g, sk, team, acts):
    t, p, rng = g.t, g.puck, g.rng
    a = team.attack
    net_y = a * t.rink.goal_line
    opps = [o for o in g.opp_of(sk).skaters if not o.down_ticks]
    near = min(opps, key=lambda o: math.hypot(o.x - sk.x, o.y - sk.y)) if opps else None
    nd = math.hypot(near.x - sk.x, near.y - sk.y) if near else 99.0
    pressured = nd < t.ai.pressure_dist
    dist_net = math.hypot(sk.x, net_y - sk.y)
    in_front = (net_y - sk.y) * a > 6.0
    if sk.tags.get("wind") is not None:
        return None, acts
    # shoot
    if dist_net < t.ai.shoot_range and in_front and abs(sk.x) < 28:
        chance = t.ai.shoot_chance * (3.0 if pressured else 1.0) * (1.6 if dist_net < 25 else 1.0) * g.ai_mult(sk)
        if rng.random() < chance:
            if not pressured and dist_net > 20 and rng.random() < t.ai.slap_chance:
                acts.append(f"slap:{rng.randint(14, 38)}")
            else:
                acts.append("wrist")
            return None, acts
    # pass
    if pressured or (dist_net > 70 and rng.random() < 0.01):
        if rng.random() < t.ai.pass_chance * (2.0 if pressured else 1.0) * g.ai_mult(sk):
            tgt = _open_teammate(g, sk, a)
            if tgt is not None:
                sk.tags["pass_target"] = tgt
                acts.append("pass")
                return None, acts
    # skate: toward the slot, veer off the nearest defender
    gx, gy = 0.0, net_y - a * 22.0
    if (sk.y - net_y) * a > -4.0:                     # behind/at the goal line: come out front
        gx, gy = math.copysign(10.0, sk.x or 1.0), net_y - a * 18.0
    dx, dy = gx - sk.x, gy - sk.y
    d = math.hypot(dx, dy) or 1.0
    ux, uy = dx / d, dy / d
    if near is not None and nd < 15.0:
        ox, oy = sk.x - near.x, sk.y - near.y
        od = math.hypot(ox, oy) or 1.0
        w = t.ai.carrier_weave * (15.0 - nd) / 15.0
        ux, uy = ux + ox / od * w, uy + oy / od * w
        m = math.hypot(ux, uy) or 1.0
        ux, uy = ux / m, uy / m
    if not pressured and dist_net > 60 and rng.random() < 0.01:
        acts.append("burst")
    return (ux, uy), acts


def _open_teammate(g, sk, a):
    t = g.t
    best, best_v = None, -1e9
    opps = [o for o in g.opp_of(sk).skaters if not o.down_ticks]
    for tm in g.team_of(sk).skaters:
        if tm is sk or tm.down_ticks:
            continue
        d = math.hypot(tm.x - sk.x, tm.y - sk.y)
        if d < 8 or d > 70:
            continue
        if opps and min(math.hypot(o.x - tm.x, o.y - tm.y) for o in opps) < t.ai.pass_open_dist:
            continue
        if any(_dist_to_segment(o.x, o.y, sk.x, sk.y, tm.x, tm.y) < t.ai.lane_clear for o in opps):
            continue
        value = tm.y * a - 0.1 * d                       # prefer teammates further up ice
        if value > best_v:
            best, best_v = tm, value
    return best


def _dist_to_segment(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    L2 = vx * vx + vy * vy
    if L2 == 0:
        return math.hypot(px - ax, py - ay)
    u = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / L2))
    return math.hypot(px - (ax + u * vx), py - (ay + u * vy))
