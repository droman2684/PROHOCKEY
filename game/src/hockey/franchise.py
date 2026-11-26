"""Seasons and franchises (M7/M8). Pure logic: no pygame, deterministic for a seed, JSON saves.

One state dict drives both modes:
  mode "season"     one regular season + playoffs, then done.
  mode "franchise"  season -> playoffs -> offseason (awards, development/aging/retirement,
                    re-signing, draft, free agency) -> next season, for as many years as you like.

Games are either played in the real engine (the user's games; record_engine_game) or quick-
simulated with a stat model calibrated against the engine (quick_game; tools/season_probe.py).
"""
import collections
import copy
import gzip
import json
import math
import os
import random
from pathlib import Path

import paths

from hockey import league as lg

SAVES = paths.SAVES
SKATER_POS = ("C", "LW", "RW", "LD", "RD")
DRESS = {"C": 4, "LW": 4, "RW": 4, "LD": 3, "RD": 3, "G": 2}
LINE_TOI = [0.36, 0.30, 0.21, 0.13]       # forward lines' share of ice time (quick sim)
PAIR_TOI = [0.42, 0.34, 0.24]
ACTIVE_MAX, RESERVE_MAX = 24, 12

# Calibrated against the engine (tools/season_probe.py, 2026-11-26, 16 engine games vs 2000 quick):
# engine 2.88 goals / 23.8 shots / 12.1% per team per 5-minute-period game; first pass quick gave
# 2.97 / 22.7 / 13.1%, so shots +5% and shooting% -0.9 points.
QS_SHOTS = 24.0
QS_SHOOT_PCT = 0.122
QS_PEN = 1.65


# ----- ratings --------------------------------------------------------------------------------------------
def overall(p):
    r = p["ratings"]
    if p["pos"] == "G":
        return round(0.22 * (r["reflexes"] + r["positioning"] + r["glove"] + r["blocker"]) + 0.12 * r["rebound_control"])
    if p["pos"] in ("LD", "RD"):
        w = {"defense": .3, "checking": .2, "passing": .15, "speed": .15, "shot_power": .1, "puck_control": .05, "endurance": .05}
    else:
        w = {"speed": .2, "shot_power": .15, "shot_accuracy": .2, "passing": .15, "puck_control": .15,
             "checking": .05, "defense": .05, "endurance": .05}
    return round(sum(r[k] * v for k, v in w.items()))


def salary_ask(p):
    """$M a season, from overall (and a little youth premium)."""
    o = overall(p)
    base = 0.6 + max(0, o - 55) ** 1.6 * 0.03
    if p["age"] <= 23:
        base *= 1.1
    return round(min(11.0, base), 2)


def trade_value(p):
    o = overall(p)
    v = o
    if p["age"] < 25:
        v += (p["potential"] - o) * 0.35
    if p["age"] > 30:
        v -= (p["age"] - 30) * 1.6
    v -= max(0.0, p["contract"]["salary"] - salary_ask(p)) * 1.5      # overpaid players are worth less
    return v


# ----- creating a league -----------------------------------------------------------------------------------
def new_state(mode, user, settings=None, seed=2026, league=None, year=2026):
    rng = random.Random(seed)
    league = copy.deepcopy(league or lg.load())
    s = {"games_per_team": 28, "period_seconds": 300, "playoff_teams": 4, "series_len": 5, "difficulty": "normal",
         "cap_on": True, "cap": 0.0, "rules": {}}
    s.update(settings or {})
    st = {"version": 1, "mode": mode, "year": year, "user": user, "settings": s, "seed": seed, "rng": rng.random(),
          "teams": [], "players": {}, "free_agents": [], "history": [], "records": {}, "log": [], "next_pid": 1}
    for t in league["teams"]:
        team = {k: t[k] for k in ("id", "city", "name", "abbr", "colors")}
        team["roster"], team["reserve"] = [], []
        for p in t["players"]:
            pid = _new_pid(st)
            age = rng.randint(20, 34) if p["pos"] != "G" else rng.randint(22, 35)
            pl = {"id": pid, "name": p["name"], "pos": p["pos"], "number": p["number"], "age": age,
                  "ratings": dict(p["ratings"]), "injury": 0, "team": t["id"], "seasons": rng.randint(0, max(0, age - 20)),
                  "career": _blank_career(p["pos"])}
            o = overall(pl)
            pl["potential"] = min(99, o + (rng.randint(0, 14) if age < 25 else rng.randint(0, 3)))
            pl["contract"] = {"salary": salary_ask(pl), "years": rng.randint(1, 4)}
            st["players"][pid] = pl
            team["roster"].append(pid)
        st["teams"].append(team)
    if not s["cap"]:
        payrolls = [payroll(st, t["id"]) for t in st["teams"]]
        s["cap"] = round(max(payrolls) * 1.08, 1)
    _start_season(st)
    return st


def _new_pid(st):
    pid = f"p{st['next_pid']}"
    st["next_pid"] += 1
    return pid


def _blank_career(pos):
    return {"gp": 0, "g": 0, "a": 0, "pim": 0} if pos != "G" else {"gp": 0, "w": 0, "sa": 0, "ga": 0, "so": 0}


def _blank_stats(pos):
    if pos == "G":
        return {"gp": 0, "w": 0, "l": 0, "otl": 0, "sa": 0, "ga": 0, "so": 0}
    return {"gp": 0, "g": 0, "a": 0, "pm": 0, "sog": 0, "hits": 0, "pim": 0}


def team(st, tid):
    for t in st["teams"]:
        if t["id"] == tid:
            return t
    raise KeyError(tid)


def payroll(st, tid):
    t = team(st, tid)
    return round(sum(st["players"][p]["contract"]["salary"] for p in t["roster"]), 2)


def cap_room(st, tid):
    return round(st["settings"]["cap"] - payroll(st, tid), 2)


def _rng(st):
    """A per-call RNG that advances the saved seed, so a reloaded save continues identically."""
    r = random.Random(st["rng"])
    st["rng"] = r.random()
    return r


# ----- schedule -----------------------------------------------------------------------------------------------
def make_schedule(team_ids, games_per_team):
    """Round robin (circle method): each 'day' every team plays once. Home/away alternates by cycle."""
    ids = list(team_ids)
    n = len(ids)
    if n % 2:
        ids.append(None)
        n += 1
    rounds = []
    arr = ids[:]
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = arr[i], arr[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rounds.append(pairs)
        arr = [arr[0]] + [arr[-1]] + arr[1:-1]
    days = []
    cycle = 0
    while len(days) < games_per_team:
        for pairs in rounds:
            days.append([(b, a) if cycle % 2 else (a, b) for a, b in pairs])
            if len(days) >= games_per_team:
                break
        cycle += 1
    return days


def _start_season(st):
    s = st["settings"]
    st["schedule"] = make_schedule([t["id"] for t in st["teams"]], s["games_per_team"])
    st["day"] = 0
    st["results"] = []
    st["stats"] = {pid: _blank_stats(p["pos"]) for pid, p in st["players"].items() if p["team"]}
    st["playoffs"] = None
    st["phase"] = "regular"
    st["awards"] = None
    st["draft"] = None


# ----- standings ------------------------------------------------------------------------------------------------
def standings(st):
    rows = {t["id"]: {"id": t["id"], "abbr": t["abbr"], "gp": 0, "w": 0, "l": 0, "otl": 0, "pts": 0, "gf": 0, "ga": 0,
                      "streak": ""} for t in st["teams"]}
    for r in st["results"]:
        if r.get("playoff"):
            continue
        h, a = rows[r["home"]], rows[r["away"]]
        for me, them, gf, ga in ((h, a, r["hs"], r["as"]), (a, h, r["as"], r["hs"])):
            me["gp"] += 1
            me["gf"] += gf
            me["ga"] += ga
            if gf > ga:
                me["w"] += 1
                me["pts"] += 2
                me["streak"] = _streak(me["streak"], "W")
            elif r["ot"]:
                me["otl"] += 1
                me["pts"] += 1
                me["streak"] = _streak(me["streak"], "O")
            else:
                me["l"] += 1
                me["streak"] = _streak(me["streak"], "L")
    out = list(rows.values())
    for r in out:
        r["diff"] = r["gf"] - r["ga"]
    out.sort(key=lambda r: (-r["pts"], -r["w"], -r["diff"], -r["gf"], r["abbr"]))
    return out


def _streak(cur, c):
    if cur and cur[0] == c:
        return c + str(int(cur[1:]) + 1)
    return c + "1"


# ----- dressing a team for a game ----------------------------------------------------------------------------------
def game_team(st, tid):
    """The team dict the engine wants (data/league.json shape): the healthy players in depth order,
    4 C / 4 LW / 4 RW / 3 LD / 3 RD / 2 G, filled from other positions or the reserve if short."""
    t = team(st, tid)
    P = st["players"]
    pool = [P[p] for p in t["roster"] if not P[p]["injury"]]
    extra = [P[p] for p in t["reserve"] if not P[p]["injury"]]
    dressed, used = [], set()
    for pos, need in DRESS.items():
        got = [p for p in pool if p["pos"] == pos and p["id"] not in used][:need]
        if len(got) < need:
            alt = {"C": ("LW", "RW"), "LW": ("RW", "C"), "RW": ("LW", "C"), "LD": ("RD",), "RD": ("LD",), "G": ()}[pos]
            more = [p for p in pool + extra if p["id"] not in used and p not in got and (p["pos"] == pos or p["pos"] in alt)]
            got += more[: need - len(got)]
        for p in got:
            used.add(p["id"])
            q = {"id": p["id"], "name": p["name"], "pos": pos, "number": p["number"], "ratings": p["ratings"]}
            dressed.append(q)
    data = {k: t[k] for k in ("id", "city", "name", "abbr", "colors")}
    data["players"] = dressed
    return data


# ----- quick sim --------------------------------------------------------------------------------------------------
def _strengths(gt):
    fw = [p for p in gt["players"] if p["pos"] in ("C", "LW", "RW")]
    ds = [p for p in gt["players"] if p["pos"] in ("LD", "RD")]
    gs = [p for p in gt["players"] if p["pos"] == "G"]
    off = sum(_w_off(p) for p in fw[:9]) / max(1, len(fw[:9]))
    dfn = sum((p["ratings"]["defense"] + p["ratings"]["checking"]) / 2 for p in ds[:6]) / max(1, len(ds[:6]))
    gl = lg.goalie_rating(gs[0]["ratings"]) if gs else 0.7
    return off, dfn, gl


def _w_off(p):
    r = p["ratings"]
    return (r["shot_accuracy"] + r["shot_power"] + r["passing"] + r["puck_control"] + r["speed"]) / 5


def quick_game(st, home, away, rng, playoff=False):
    """A fast, rating-driven result plus per-player stat lines. Returns (result, lines)."""
    k = st["settings"]["period_seconds"] / 300.0
    gh, ga_ = game_team(st, home), game_team(st, away)
    sh, sa = _strengths(gh), _strengths(ga_)
    out = {}
    lines = {}
    for side, me, them, data in (("h", sh, sa, gh), ("a", sa, sh, ga_)):
        shots_mu = QS_SHOTS * k * (1 + 0.012 * (me[0] - them[1])) * (1.03 if side == "h" else 1.0)
        shots = max(0, int(round(rng.gauss(shots_mu, math.sqrt(shots_mu)))))
        pct = QS_SHOOT_PCT * (1 + 0.015 * (me[0] - 65)) * (1 - 1.6 * (them[2] - 0.8))
        pct = max(0.03, min(0.3, pct))
        goals = sum(1 for _ in range(shots) if rng.random() < pct)
        out[side] = {"shots": shots, "goals": goals}
    ot = ""
    if out["h"]["goals"] == out["a"]["goals"]:
        ph = 0.5 + 0.01 * ((sh[0] - sa[0]) - (sh[2] - sa[2]) * -50)
        winner = "h" if rng.random() < max(0.25, min(0.75, ph)) else "a"
        ot = "OT" if (playoff or rng.random() < 0.6) else "SO"
        if ot == "OT":
            out[winner]["goals"] += 1
            out[winner]["shots"] += 1
        else:
            out[winner]["so"] = True
    for side, data, opp in (("h", gh, "a"), ("a", ga_, "h")):
        lines[data["id"]] = _distribute(data, out[side]["goals"] - (0 if ot != "SO" else 0),
                                        out[side]["shots"], out[opp], rng, k)
    hs = out["h"]["goals"] + (1 if out["h"].get("so") else 0)
    as_ = out["a"]["goals"] + (1 if out["a"].get("so") else 0)
    res = {"home": home, "away": away, "hs": hs, "as": as_, "ot": ot, "shots": [out["h"]["shots"], out["a"]["shots"]],
           "playoff": playoff, "sim": True}
    gstats = {}
    for side, data, opp in (("h", gh, "a"), ("a", ga_, "h")):
        g = next(p for p in data["players"] if p["pos"] == "G")
        ga = out[opp]["goals"]
        gstats[g["id"]] = {"sa": out[opp]["shots"], "ga": ga}
    res["goalies"] = gstats
    return res, lines


def _distribute(data, goals, shots, opp, rng, k):
    fw = [p for p in data["players"] if p["pos"] in ("C", "LW", "RW")]
    ds = [p for p in data["players"] if p["pos"] in ("LD", "RD")]
    toi = {}
    for i, p in enumerate(fw):
        toi[p["id"]] = LINE_TOI[min(3, i // 3)]
    for i, p in enumerate(ds):
        toi[p["id"]] = PAIR_TOI[min(2, i // 2)] * 0.55
    sk = fw + ds
    shoot_w = [toi[p["id"]] * ((p["ratings"]["shot_accuracy"] + p["ratings"]["shot_power"]) / 2) ** 2 for p in sk]
    pass_w = [toi[p["id"]] * p["ratings"]["passing"] ** 2 for p in sk]
    lines = {p["id"]: {"g": 0, "a": 0, "sog": 0, "pim": 0, "hits": 0, "pm": 0} for p in sk}
    for _ in range(shots):
        lines[rng.choices(sk, shoot_w)[0]["id"]]["sog"] += 1
    for _ in range(goals):
        scorer = rng.choices(sk, shoot_w)[0]
        lines[scorer["id"]]["g"] += 1
        lines[scorer["id"]]["sog"] = max(lines[scorer["id"]]["sog"], lines[scorer["id"]]["g"])
        others = [p for p in sk if p is not scorer]
        ow = [pass_w[sk.index(p)] for p in others]
        for chance in (0.9, 0.65):
            if others and rng.random() < chance:
                a = rng.choices(others, ow)[0]
                lines[a["id"]]["a"] += 1
                i = others.index(a)
                others.pop(i)
                ow.pop(i)
    for _ in range(int(rng.gauss(QS_PEN * k, 1.0)) if QS_PEN * k > 0 else 0):
        lines[rng.choice(sk)["id"]]["pim"] += 2
    for p in sk:
        lines[p["id"]]["hits"] = max(0, int(rng.gauss(1.0 * k * (p["ratings"]["checking"] / 70), 1)))
    return lines


# ----- recording games -----------------------------------------------------------------------------------------------
def _record(st, res, lines, dressed_ids):
    st["results"].append(res)
    S = st["stats"]
    for pid in dressed_ids:
        p = st["players"][pid]
        if p["pos"] == "G":
            continue
        s = S.setdefault(pid, _blank_stats(p["pos"]))
        s["gp"] += 1
        for k, v in lines.get(pid, {}).items():
            s[k] = s.get(k, 0) + v
    hs, as_ = res["hs"], res["as"]
    for gid, g in res["goalies"].items():
        p = st["players"][gid]
        s = S.setdefault(gid, _blank_stats("G"))
        s["gp"] += 1
        s["sa"] += g["sa"]
        s["ga"] += g["ga"]
        mine = res["home"] if p["team"] == res["home"] else res["away"]
        won = (hs > as_) if mine == res["home"] else (as_ > hs)
        if won:
            s["w"] += 1
        elif res["ot"]:
            s["otl"] += 1
        else:
            s["l"] += 1
        if g["ga"] == 0 and won:
            s["so"] += 1
    _injuries(st, res, dressed_ids)


def _injuries(st, res, dressed):
    rng = _rng(st)
    for tid in (res["home"], res["away"]):
        if rng.random() < 0.12:
            cands = [pid for pid in dressed if st["players"][pid]["team"] == tid and st["players"][pid]["pos"] != "G"]
            if cands:
                pid = rng.choice(cands)
                st["players"][pid]["injury"] = rng.choice([1, 1, 2, 3, 4, 6, 10])
                st["log"].append(f"{st['year']}: {st['players'][pid]['name']} ({team(st, tid)['abbr']}) injured, {st['players'][pid]['injury']} games")


def _heal(st, tids):
    for tid in tids:
        t = team(st, tid)
        for pid in t["roster"] + t["reserve"]:
            p = st["players"][pid]
            if p["injury"]:
                p["injury"] -= 1


def sim_game(st, home, away, playoff=False):
    rng = _rng(st)
    _heal(st, (home, away))                     # heal first: the lineup we credit must be the one that played
    dressed = [p["id"] for p in game_team(st, home)["players"]] + [p["id"] for p in game_team(st, away)["players"]]
    res, lines = quick_game(st, home, away, rng, playoff)
    merged = {}
    for d in lines.values():
        merged.update(d)
    _record(st, res, merged, dressed)
    return res


def record_engine_game(st, g, playoff=False):
    """Record a finished engine Game (the user's game) into the season."""
    home, away = g.teams[0].data["id"], g.teams[1].data["id"]
    dressed = [s.info["id"] for tm in g.teams for s in tm.roster] + [tm.goalie.info["id"] for tm in g.teams]
    _heal(st, (home, away))
    lines = {}
    for tm in g.teams:
        for s in tm.roster:
            if s.stats["toi"]:
                lines[s.info["id"]] = {k: s.stats[k] for k in ("g", "a", "pm", "sog", "hits", "pim")}
    dressed = [pid for pid in dressed if pid in lines or st["players"][pid]["pos"] == "G"]
    ot = "SO" if g.shootout else "OT" if g.overtime and g.teams[0].score != g.teams[1].score else ""
    goalies = {}
    for tm in g.teams:
        goalies[tm.goalie.info["id"]] = {"sa": tm.goalie.stats["sa"], "ga": tm.goalie.stats["ga"]}
    res = {"home": home, "away": away, "hs": g.teams[0].score, "as": g.teams[1].score, "ot": ot,
           "shots": [g.teams[0].shots, g.teams[1].shots], "playoff": playoff, "sim": False, "goalies": goalies}
    _record(st, res, lines, [d for d in dressed if st["players"][d]["pos"] != "G"])
    return res


# ----- advancing the season ---------------------------------------------------------------------------------------------
def user_game_today(st):
    """(home, away) of the user's game on the current day, or None."""
    if st["phase"] == "regular" and st["day"] < len(st["schedule"]):
        for h, a in st["schedule"][st["day"]]:
            if st["user"] in (h, a):
                return h, a
    if st["phase"] == "playoffs":
        s = next((s for s in st["playoffs"]["series"] if st["user"] in (s["hi"], s["lo"]) and not s.get("winner")), None)
        if s:
            return _series_home(s), _series_away(s)
    return None


def sim_day(st, skip_user=False):
    """Quick-sim every game today (the user's too unless skip_user). Returns the results."""
    if st["phase"] == "playoffs":
        return sim_playoff_day(st, skip_user)
    if st["phase"] != "regular":
        return []
    out = []
    for h, a in st["schedule"][st["day"]]:
        if skip_user and st["user"] in (h, a):
            continue
        out.append(sim_game(st, h, a))
    st["day"] += 1
    if st["day"] >= len(st["schedule"]):
        start_playoffs(st)
    return out


def sim_to_end_of_regular(st):
    while st["phase"] == "regular":
        sim_day(st)


# ----- playoffs ------------------------------------------------------------------------------------------------------------
def start_playoffs(st):
    n = st["settings"]["playoff_teams"]
    seeds = [r["id"] for r in standings(st)][:n]
    st["playoffs"] = {"round": 1, "seeds": seeds, "series": _pair(seeds), "champion": None, "rounds": []}
    st["phase"] = "playoffs"


def _pair(seeds):
    out = []
    for i in range(len(seeds) // 2):
        out.append({"hi": seeds[i], "lo": seeds[-1 - i], "w": [0, 0], "winner": None, "games": 0})
    return out


def _series_home(s):
    # 2-2-1-1-1: higher seed at home in games 1, 2, 5, 7
    return s["hi"] if s["games"] in (0, 1, 4, 6) else s["lo"]


def _series_away(s):
    return s["lo"] if _series_home(s) == s["hi"] else s["hi"]


def record_series_game(st, s, res):
    winner = res["home"] if res["hs"] > res["as"] else res["away"]
    s["w"][0 if winner == s["hi"] else 1] += 1
    s["games"] += 1
    need = st["settings"]["series_len"] // 2 + 1
    if max(s["w"]) >= need:
        s["winner"] = s["hi"] if s["w"][0] >= need else s["lo"]


def sim_playoff_day(st, skip_user=False):
    po = st["playoffs"]
    out = []
    for s in po["series"]:
        if s["winner"] or (skip_user and st["user"] in (s["hi"], s["lo"])):
            continue
        res = sim_game(st, _series_home(s), _series_away(s), playoff=True)
        record_series_game(st, s, res)
        out.append(res)
    _advance_round(st)
    return out


def _advance_round(st):
    po = st["playoffs"]
    if not all(s["winner"] for s in po["series"]):
        return
    winners = [s["winner"] for s in po["series"]]
    po["rounds"].append(po["series"])
    if len(winners) == 1:
        po["champion"] = winners[0]
        _end_season(st)
        return
    order = [x for x in po["seeds"] if x in winners]       # re-seed
    po["series"] = _pair(order)
    po["round"] += 1


def sim_playoffs(st):
    while st["phase"] == "playoffs":
        sim_playoff_day(st)


# ----- leaders, awards, history --------------------------------------------------------------------------------------------
def leaders(st, key, n=10, pos=None, min_gp=1):
    P, S = st["players"], st["stats"]
    rows = []
    for pid, s in S.items():
        p = P.get(pid)
        if p is None or s.get("gp", 0) < min_gp:
            continue
        if pos == "G" and p["pos"] != "G" or pos == "S" and p["pos"] == "G" or pos == "D" and p["pos"] not in ("LD", "RD"):
            continue
        if key == "pts":
            v = s.get("g", 0) + s.get("a", 0)
        elif key == "svpct":
            v = (s["sa"] - s["ga"]) / s["sa"] if s.get("sa") else 0.0
        elif key == "gaa":
            v = -s["ga"] / max(1, s["gp"])
        else:
            v = s.get(key, 0)
        rows.append((v, p["name"], p["team"], pid))
    rows.sort(key=lambda r: (-r[0], r[1]))
    return rows[:n]


def compute_awards(st):
    gp = max(1, st["settings"]["games_per_team"])
    table = {r["id"]: r for r in standings(st)}
    best = {}
    pts = leaders(st, "pts", 50, pos="S")
    if pts:
        mvp = max(pts, key=lambda r: r[0] + table[r[2]]["pts"] * 0.15 if r[2] in table else r[0])
        best["MVP"] = mvp
        best["SCORING TITLE"] = pts[0]
    goals = leaders(st, "g", 1, pos="S")
    if goals:
        best["GOALS LEADER"] = goals[0]
    gl = leaders(st, "svpct", 1, pos="G", min_gp=max(1, gp // 3))
    if gl:
        best["TOP GOALIE"] = gl[0]
    d = leaders(st, "pts", 1, pos="D")
    if d:
        best["TOP DEFENSEMAN"] = d[0]
    rookies = [r for r in pts if st["players"][r[3]]["seasons"] == 0]
    if rookies:
        best["TOP ROOKIE"] = rookies[0]
    st["awards"] = {k: {"name": v[1], "team": v[2], "pid": v[3], "value": round(v[0], 3)} for k, v in best.items()}
    return st["awards"]


def _end_season(st):
    compute_awards(st)
    champ = st["playoffs"]["champion"]
    top = standings(st)[0]
    st["history"].append({"year": st["year"], "champion": champ, "best_record": top["id"],
                          "best_pts": top["pts"], "awards": st["awards"]})
    _update_records(st)
    st["phase"] = "done" if st["mode"] == "season" else "offseason"


def _update_records(st):
    rec = st["records"]
    for pid, s in st["stats"].items():
        p = st["players"][pid]
        car = p["career"]
        car["gp"] += s.get("gp", 0)
        if p["pos"] == "G":
            for k in ("w", "sa", "ga", "so"):
                car[k] += s.get(k, 0)
            continue
        for k in ("g", "a", "pim"):
            car[k] += s.get(k, 0)
        for k, label in (("g", "MOST GOALS"), ("a", "MOST ASSISTS")):
            v = s.get(k, 0)
            if v > rec.get(label, {}).get("value", -1):
                rec[label] = {"value": v, "name": p["name"], "year": st["year"]}
        v = s.get("g", 0) + s.get("a", 0)
        if v > rec.get("MOST POINTS", {}).get("value", -1):
            rec["MOST POINTS"] = {"value": v, "name": p["name"], "year": st["year"]}


def career_leaders(st, key="pts", n=10):
    rows = []
    for p in st["players"].values():
        c = p["career"]
        if p["pos"] == "G":
            continue
        v = c["g"] + c["a"] if key == "pts" else c.get(key, 0)
        rows.append((v, p["name"], p["team"]))
    rows.sort(key=lambda r: -r[0])
    return rows[:n]


# ----- roster moves (franchise) --------------------------------------------------------------------------------------------
def move_to_reserve(st, pid):
    p = st["players"][pid]
    t = team(st, p["team"])
    if pid in t["roster"] and len(t["reserve"]) < RESERVE_MAX:
        t["roster"].remove(pid)
        t["reserve"].append(pid)
        return True, f"{p['name']} sent down"
    return False, "can't send him down"


def call_up(st, pid):
    p = st["players"][pid]
    t = team(st, p["team"])
    if pid in t["reserve"] and len(t["roster"]) < ACTIVE_MAX:
        t["reserve"].remove(pid)
        t["roster"].append(pid)
        return True, f"{p['name']} called up"
    return False, "active roster is full"


def swap_depth(st, tid, pid_a, pid_b):
    """Swap two players' places in the depth order (lines)."""
    r = team(st, tid)["roster"]
    if pid_a in r and pid_b in r:
        i, j = r.index(pid_a), r.index(pid_b)
        r[i], r[j] = r[j], r[i]
        return True
    return False


def goalies_after(st, tid, losing):
    t = team(st, tid)
    return sum(1 for q in t["roster"] + t["reserve"] if st["players"][q]["pos"] == "G" and q not in losing)


def release(st, pid):
    p = st["players"][pid]
    t = team(st, p["team"])
    if p["pos"] == "G" and goalies_after(st, t["id"], {pid}) < 2:
        return False, "you need two goalies"
    for lst in (t["roster"], t["reserve"]):
        if pid in lst:
            lst.remove(pid)
    p["team"] = None
    st["free_agents"].append(pid)
    st["log"].append(f"{st['year']}: {t['abbr']} released {p['name']}")
    return True, f"{p['name']} released"


def propose_trade(st, give, get):
    """User trades player ids `give` (his) for `get` (theirs, one CPU team). The CPU takes the deal
    only if it gains value (5% margin) and both teams stay under the cap."""
    P = st["players"]
    if not give or not get:
        return False, "pick players on both sides"
    mine = {P[p]["team"] for p in give}
    theirs = {P[p]["team"] for p in get}
    if mine != {st["user"]} or len(theirs) != 1 or st["user"] in theirs:
        return False, "invalid trade"
    other = theirs.pop()
    if goalies_after(st, st["user"], set(give)) + sum(P[p]["pos"] == "G" for p in get) < 2 or             goalies_after(st, other, set(get)) + sum(P[p]["pos"] == "G" for p in give) < 2:
        return False, "both teams need two goalies"
    vg, vr = sum(trade_value(P[p]) for p in give), sum(trade_value(P[p]) for p in get)
    if vg < vr * 1.05:
        return False, f"{team(st, other)['abbr']} says no ({vg:.0f} for {vr:.0f})"
    if st["settings"]["cap_on"]:
        dsal = sum(P[p]["contract"]["salary"] for p in give) - sum(P[p]["contract"]["salary"] for p in get)
        if cap_room(st, other) - dsal < 0 or cap_room(st, st["user"]) + dsal < 0:
            return False, "the trade breaks the salary cap"
    _move(st, give, st["user"], other)
    _move(st, get, other, st["user"])
    st["log"].append(f"{st['year']}: TRADE {team(st, st['user'])['abbr']} gets "
                     f"{', '.join(P[p]['name'] for p in get)} from {team(st, other)['abbr']} for {', '.join(P[p]['name'] for p in give)}")
    return True, "trade accepted"


def _move(st, pids, src, dst):
    a, b = team(st, src), team(st, dst)
    for pid in pids:
        for lst in (a["roster"], a["reserve"]):
            if pid in lst:
                lst.remove(pid)
        (b["roster"] if len(b["roster"]) < ACTIVE_MAX else b["reserve"]).append(pid)
        st["players"][pid]["team"] = dst


def sign_free_agent(st, pid, tid=None, salary=None, years=2):
    tid = tid or st["user"]
    p = st["players"][pid]
    ask = salary_ask(p)
    salary = ask if salary is None else salary
    if salary < ask * 0.95:
        return False, f"{p['name']} wants ${ask:.2f}M"
    t = team(st, tid)
    if st["settings"]["cap_on"] and cap_room(st, tid) < salary:
        return False, "not enough cap room"
    if len(t["roster"]) >= ACTIVE_MAX and len(t["reserve"]) >= RESERVE_MAX:
        return False, "no roster spot"
    st["free_agents"].remove(pid)
    p["team"] = tid
    p["contract"] = {"salary": round(salary, 2), "years": years}
    (t["roster"] if len(t["roster"]) < ACTIVE_MAX else t["reserve"]).append(pid)
    st["stats"].setdefault(pid, _blank_stats(p["pos"]))
    st["log"].append(f"{st['year']}: {t['abbr']} signed {p['name']} (${salary:.2f}M x {years})")
    return True, f"signed {p['name']}"


# ----- offseason (franchise) ------------------------------------------------------------------------------------------------
def offseason_develop(st):
    """Development, aging and retirement. Returns a list of notable changes."""
    rng = _rng(st)
    notes = []
    for pid, p in list(st["players"].items()):
        before = overall(p)
        age = p["age"]
        for k in p["ratings"]:
            v = p["ratings"][k]
            if age < 24:
                d = rng.randint(0, 5) * max(0, p["potential"] - before) / 20
            elif age < 30:
                d = rng.choice([-1, 0, 0, 1, 1, 2])
            else:
                d = -rng.randint(0, 2 + (age - 30) // 2)
                if k == "speed":
                    d -= 1
            p["ratings"][k] = max(40, min(99, int(round(v + d))))
        p["age"] += 1
        if p["team"]:
            p["seasons"] += 1
        after = overall(p)
        if abs(after - before) >= 4 and p["team"]:
            notes.append(f"{p['name']} ({p['team'].upper()}) {before} -> {after}")
        retire = (p["age"] >= 37) or (p["age"] >= 33 and rng.random() < (p["age"] - 32) * 0.12) or (after < 48 and p["age"] > 29)
        if retire:
            _retire(st, pid)
            notes.append(f"{p['name']} retires at {p['age']}")
    for p in st["players"].values():
        p["injury"] = 0
    return notes


def _retire(st, pid):
    p = st["players"][pid]
    if p["team"]:
        t = team(st, p["team"])
        for lst in (t["roster"], t["reserve"]):
            if pid in lst:
                lst.remove(pid)
    if pid in st["free_agents"]:
        st["free_agents"].remove(pid)
    p["team"] = None
    p["retired"] = st["year"]


def expiring(st, tid):
    return [pid for pid in team(st, tid)["roster"] + team(st, tid)["reserve"] if st["players"][pid]["contract"]["years"] <= 1]


def resign(st, pid, years=3):
    p = st["players"][pid]
    ask = salary_ask(p)
    raise_ = ask - p["contract"]["salary"]
    if st["settings"]["cap_on"] and cap_room(st, p["team"]) < raise_:
        return False, "not enough cap room"
    p["contract"] = {"salary": ask, "years": years + 1}           # +1: this season's tick is still to come
    return True, f"{p['name']} re-signed (${ask:.2f}M x {years})"


def end_contracts(st, keep_user=()):
    """Contracts tick down; expired players hit free agency. CPU teams re-sign their good ones."""
    rng = _rng(st)
    for t in st["teams"]:
        for pid in list(t["roster"] + t["reserve"]):
            p = st["players"][pid]
            p["contract"]["years"] -= 1
            if p["contract"]["years"] > 0:
                continue
            if t["id"] == st["user"]:
                if pid in keep_user:
                    p["contract"] = {"salary": salary_ask(p), "years": 3}
                    continue
            elif overall(p) >= 62 and rng.random() < 0.7 and cap_room(st, t["id"]) > salary_ask(p) - p["contract"]["salary"]:
                p["contract"] = {"salary": salary_ask(p), "years": rng.randint(1, 4)}
                continue
            for lst in (t["roster"], t["reserve"]):
                if pid in lst:
                    lst.remove(pid)
            p["team"] = None
            st["free_agents"].append(pid)


# ----- draft ---------------------------------------------------------------------------------------------------------------
FIRST = "Aiden Brock Casey Dmitri Ezra Felix Gunnar Harlan Iker Jarek Koby Luca Marek Nolan Oskar Pavel Ronan Silas Tobin Viktor".split()
LAST = "Aldane Brightwater Coltrane Dvorak Eastwick Fallon Grieve Halvorsen Ingram Jaskola Kettering Lowry Maddox Nordahl " \
       "Osterberg Prentice Quinlan Rourke Stanek Tremblay Uhrin Varga Wexford Yeats".split()


def make_draft(st):
    rng = _rng(st)
    order = [r["id"] for r in reversed(standings(st))]
    champ = st["playoffs"]["champion"] if st.get("playoffs") else None
    if champ in order:
        order.remove(champ)
        order.append(champ)
    pool = []
    for _ in range(len(order) * 3 + 6):
        pos = rng.choice(["C", "LW", "RW", "LD", "RD", "C", "LW", "RW", "LD", "RD", "G"])
        pid = _new_pid(st)
        if pos == "G":
            r = {k: rng.randint(45, 64) for k in ("reflexes", "positioning", "glove", "blocker", "rebound_control", "endurance")}
        else:
            r = {k: rng.randint(42, 64) for k in ("speed", "shot_power", "shot_accuracy", "passing", "puck_control",
                                                  "checking", "defense", "endurance")}
        p = {"id": pid, "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "pos": pos, "number": rng.randint(2, 98),
             "age": rng.choice([18, 18, 19, 19, 20]), "ratings": r, "injury": 0, "team": None, "seasons": 0,
             "career": _blank_career(pos)}
        p["potential"] = min(99, overall(p) + rng.randint(8, 34))
        p["scout"] = (max(40, p["potential"] - rng.randint(0, 10)), min(99, p["potential"] + rng.randint(0, 10)))
        p["contract"] = {"salary": 0.75, "years": 3}
        st["players"][pid] = p
        pool.append(pid)
    st["draft"] = {"order": order * 3, "pick": 0, "pool": pool, "picks": []}
    st["phase"] = "draft"
    return st["draft"]


def draft_pick(st, pid=None):
    """Make the current pick (CPU chooses if pid is None). Returns (team id, player id)."""
    d = st["draft"]
    tid = d["order"][d["pick"]]
    if pid is None:
        pid = max(d["pool"], key=lambda q: (st["players"][q]["potential"] * 0.7 + overall(st["players"][q]) * 0.3, q))
    d["pool"].remove(pid)
    p = st["players"][pid]
    p["team"] = tid
    team(st, tid)["reserve"].append(pid)
    d["picks"].append((d["pick"] + 1, tid, pid))
    d["pick"] += 1
    if d["pick"] >= len(d["order"]):
        for q in d["pool"]:                                     # undrafted prospects go unsigned
            st["players"][q]["retired"] = st["year"]
        d["pool"] = []
        st["phase"] = "free_agency"
    return tid, pid


def draft_until_user(st):
    d = st["draft"]
    while st["phase"] == "draft" and d["order"][d["pick"]] != st["user"]:
        draft_pick(st)


def cpu_free_agency(st):
    """CPU teams fill holes with the best free agents they can afford."""
    rng = _rng(st)
    fas = sorted(st["free_agents"], key=lambda q: -overall(st["players"][q]))
    for t in st["teams"]:
        if t["id"] == st["user"]:
            continue
        need = len([p for p in t["roster"]]) < 20
        for pid in list(fas):
            if not need:
                break
            if rng.random() < 0.5:
                continue
            ok, _ = sign_free_agent(st, pid, t["id"], years=rng.randint(1, 3))
            if ok:
                fas.remove(pid)
                need = len(t["roster"]) < 20
    _cpu_fill_rosters(st)


def _cpu_fill_rosters(st):
    """Every team (CPU or the user's, as a safety net) can dress a full lineup: call up from reserve."""
    for t in st["teams"]:
        for pid in list(t["reserve"]):
            if len(t["roster"]) >= 22:
                break
            call_up(st, pid)


def ensure_lineups(st):
    """Every team must be able to dress a full lineup (2 G, 4 C/LW/RW, 3 LD/RD): sign the best free
    agent at a missing position, or call up a replacement-level player if there is none."""
    rng = _rng(st)
    for t in st["teams"]:
        have = collections.Counter(st["players"][p]["pos"] for p in t["roster"] + t["reserve"])
        for pos, need in DRESS.items():
            while have[pos] < need:
                fas = sorted((q for q in st["free_agents"] if st["players"][q]["pos"] == pos),
                             key=lambda q: -overall(st["players"][q]))
                pid = fas[0] if fas else _replacement(st, pos, rng)
                p = st["players"][pid]
                if pid in st["free_agents"]:
                    st["free_agents"].remove(pid)
                p["team"] = t["id"]
                p["contract"] = {"salary": min(salary_ask(p), 1.0), "years": 1}
                (t["roster"] if len(t["roster"]) < ACTIVE_MAX else t["reserve"]).append(pid)
                st["log"].append(f"{st['year']}: {t['abbr']} signed {p['name']} ({pos}) to fill the lineup")
                have[pos] += 1


def _replacement(st, pos, rng):
    pid = _new_pid(st)
    if pos == "G":
        r = {k: rng.randint(52, 62) for k in ("reflexes", "positioning", "glove", "blocker", "rebound_control", "endurance")}
    else:
        r = {k: rng.randint(48, 60) for k in ("speed", "shot_power", "shot_accuracy", "passing", "puck_control",
                                              "checking", "defense", "endurance")}
    p = {"id": pid, "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "pos": pos, "number": rng.randint(2, 98),
         "age": rng.randint(22, 28), "ratings": r, "injury": 0, "team": None, "seasons": 1, "career": _blank_career(pos)}
    p["potential"] = overall(p) + rng.randint(0, 4)
    p["contract"] = {"salary": 0.75, "years": 1}
    st["players"][pid] = p
    return pid


def start_next_season(st):
    st["year"] += 1
    ensure_lineups(st)
    _cpu_fill_rosters(st)
    for t in st["teams"]:
        _sort_depth(st, t)
    _start_season(st)


def _sort_depth(st, t):
    if t["id"] == st["user"]:
        return
    t["roster"].sort(key=lambda q: -overall(st["players"][q]))


def begin_offseason(st):
    """Step 1: development, aging, retirements. Then the user re-signs (phase 'resign')."""
    notes = offseason_develop(st)
    st["phase"] = "resign"
    st["offseason_notes"] = notes
    return notes


def finish_resign(st, keep):
    """Step 2: contracts expire (the user keeps `keep`), then the draft starts."""
    end_contracts(st, keep_user=set(keep))
    make_draft(st)


def finish_offseason(st):
    """Step 4 (after the draft and the user's free-agent signings): CPU free agency, new season."""
    cpu_free_agency(st)
    start_next_season(st)


def user_series(st):
    if st["phase"] != "playoffs":
        return None
    return next((s for s in st["playoffs"]["series"] if st["user"] in (s["hi"], s["lo"]) and not s["winner"]), None)


def finish_user_day(st, g):
    """After the user's engine game: record it, then quick-sim the rest of the day."""
    if st["phase"] == "playoffs":
        s = user_series(st)
        res = record_engine_game(st, g, playoff=True)
        if s is not None:
            record_series_game(st, s, res)
        sim_playoff_day(st, skip_user=True)
    else:
        res = record_engine_game(st, g)
        sim_day(st, skip_user=True)
    return res


def user_record(st):
    for r in standings(st):
        if r["id"] == st["user"]:
            return r
    return None


# ----- saves ---------------------------------------------------------------------------------------------------------------
def save_path(mode):
    return SAVES / f"{mode}.json.gz"


def save(st, path=None):
    path = Path(path or save_path(st["mode"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(st, f, separators=(",", ":"))
    os.replace(tmp, path)


def load(mode=None, path=None):
    path = Path(path or save_path(mode))
    with gzip.open(path, "rt", encoding="utf-8") as f:
        st = json.load(f)
    if st.get("playoffs"):
        for s in st["playoffs"]["series"]:
            s["w"] = list(s["w"])
    if st.get("draft"):
        st["draft"]["picks"] = [tuple(x) for x in st["draft"]["picks"]]
    return st


def exists(mode):
    return save_path(mode).exists()
