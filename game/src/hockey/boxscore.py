"""Box score and three stars from a finished (or running) Game. Pure logic, no pygame."""


def team_line(g, tm):
    opp = g.teams[1 - tm.idx]
    pp_goals = sum(1 for e in g.goals_log if e[2] == tm.abbr and e[5] == "PP")
    return {"abbr": tm.abbr, "name": tm.name, "goals": tm.score, "shots": tm.shots,
            "hits": sum(s.stats["hits"] for s in tm.roster), "pim": sum(s.stats["pim"] for s in tm.roster),
            "pp": f"{pp_goals}/{opp.penalties}", "faceoffs": getattr(tm, "fo_won", 0),
            "periods": [sum(1 for e in g.goals_log if e[2] == tm.abbr and e[0] == per) for per in ("1ST", "2ND", "3RD", "OT")]}


def skater_rows(g, tm):
    rows = []
    for s in tm.roster:
        st = s.stats
        if not st["toi"]:
            continue
        sec = st["toi"] / 60 * g.t.game.clock_rate          # ticks -> game seconds
        rows.append({"num": s.number, "name": g.name_of(s), "pos": s.info["pos"], "g": st["g"], "a": st["a"],
                     "pts": st["g"] + st["a"], "pm": st["pm"], "sog": st["sog"], "hits": st["hits"],
                     "pim": st["pim"], "toi": f"{int(sec) // 60}:{int(sec) % 60:02d}"})
    rows.sort(key=lambda r: (-r["pts"], -r["g"], -r["sog"]))
    return rows


def goalie_row(g, tm):
    gl = tm.goalie
    sa, ga = gl.stats["sa"], gl.stats["ga"]
    return {"num": gl.number, "name": gl.info["name"], "sa": sa, "ga": ga, "sv": sa - ga,
            "svpct": f"{(sa - ga) / sa:.3f}".lstrip("0") if sa else "---"}


def three_stars(g):
    """Points, goals and shots for skaters; saves and save% for goalies; winners get a nudge."""
    cands = []
    win = None
    if g.teams[0].score != g.teams[1].score:
        win = 0 if g.teams[0].score > g.teams[1].score else 1
    for tm in g.teams:
        bonus = 0.5 if tm.idx == win else 0.0
        for s in tm.roster:
            st = s.stats
            score = st["g"] * 3 + st["a"] * 2 + st["sog"] * 0.2 + st["hits"] * 0.1 + st["pm"] * 0.3 + bonus
            if st["toi"]:
                cands.append((score, g.name_of(s), tm.abbr, f"{st['g']}G {st['a']}A"))
        gl = tm.goalie
        sa, ga = gl.stats["sa"], gl.stats["ga"]
        if sa:
            score = (sa - ga) * 0.25 - ga * 0.8 + bonus + (2 if ga == 0 else 0)
            cands.append((score, gl.info["name"], tm.abbr, f"{sa - ga} SV"))
    cands.sort(key=lambda c: -c[0])
    return [{"name": n, "team": t, "line": line} for _, n, t, line in cands[:3]]
