"""Generate the leagues: data/league.json (our original 8-team league) and data/league_nhl.json
(the 32 NHL teams, 2025-26: real cities, names, abbreviations and approximate colours, with
generated, fictional players: the user asked for the teams, not the rosters).

Deterministic (fixed seeds) so the files are reproducible. Player names are invented for both.
Team logos are not data: the game shows a crest it draws, or a logo image the user supplies
(render/logos.py).
Usage: python game/tools/make_league.py
"""
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "league.json"
OUT_NHL = DATA / "league_nhl.json"

TEAMS = [
    ("hbr", "Harbor City", "Hammers", "HBR", (24, 92, 190), (250, 250, 250), (230, 180, 40)),
    ("nth", "Northfield", "Owls", "NTH", (200, 60, 40), (250, 245, 230), (30, 30, 36)),
    ("ptr", "Port Royal", "Pilots", "PTR", (20, 130, 110), (245, 245, 245), (240, 200, 60)),
    ("ash", "Ashford", "Iron", "ASH", (70, 70, 80), (240, 120, 30), (250, 250, 250)),
    ("lkv", "Lakeview", "Loons", "LKV", (30, 60, 120), (130, 190, 230), (250, 250, 250)),
    ("cdr", "Cedar Falls", "Timberjacks", "CDR", (40, 110, 50), (230, 200, 120), (30, 30, 30)),
    ("snd", "Sundown", "Coyotes", "SND", (190, 120, 40), (90, 40, 30), (250, 240, 220)),
    ("frs", "Frostburg", "Comets", "FRS", (120, 40, 150), (240, 240, 250), (90, 200, 230)),
]
# (id, city, name, abbr, jersey, stripes/trim, breezers/accent). Colours approximate each club's
# home sweater; trim is the stripe colour the figures use, accent the pants and gloves.
NHL = [
    ("ana", "Anaheim", "Ducks", "ANA", (252, 76, 2), (17, 17, 17), (17, 17, 17)),
    ("bos", "Boston", "Bruins", "BOS", (20, 20, 20), (252, 181, 20), (20, 20, 20)),
    ("buf", "Buffalo", "Sabres", "BUF", (0, 48, 135), (252, 181, 20), (0, 48, 135)),
    ("cgy", "Calgary", "Flames", "CGY", (200, 16, 46), (241, 190, 72), (20, 20, 20)),
    ("car", "Carolina", "Hurricanes", "CAR", (206, 17, 38), (20, 20, 20), (20, 20, 20)),
    ("chi", "Chicago", "Blackhawks", "CHI", (207, 10, 44), (20, 20, 20), (20, 20, 20)),
    ("col", "Colorado", "Avalanche", "COL", (111, 38, 61), (35, 97, 146), (111, 38, 61)),
    ("cbj", "Columbus", "Blue Jackets", "CBJ", (0, 38, 84), (206, 17, 38), (0, 38, 84)),
    ("dal", "Dallas", "Stars", "DAL", (0, 104, 71), (143, 143, 140), (20, 20, 20)),
    ("det", "Detroit", "Red Wings", "DET", (206, 17, 38), (250, 250, 250), (206, 17, 38)),
    ("edm", "Edmonton", "Oilers", "EDM", (4, 30, 66), (252, 76, 0), (4, 30, 66)),
    ("fla", "Florida", "Panthers", "FLA", (200, 16, 46), (185, 151, 91), (4, 30, 66)),
    ("lak", "Los Angeles", "Kings", "LAK", (20, 20, 20), (162, 170, 173), (20, 20, 20)),
    ("min", "Minnesota", "Wild", "MIN", (21, 71, 52), (175, 35, 36), (21, 71, 52)),
    ("mtl", "Montreal", "Canadiens", "MTL", (175, 30, 45), (25, 33, 104), (25, 33, 104)),
    ("nsh", "Nashville", "Predators", "NSH", (255, 184, 28), (4, 30, 66), (4, 30, 66)),
    ("njd", "New Jersey", "Devils", "NJD", (206, 17, 38), (20, 20, 20), (20, 20, 20)),
    ("nyi", "New York", "Islanders", "NYI", (0, 83, 155), (244, 125, 48), (0, 83, 155)),
    ("nyr", "New York", "Rangers", "NYR", (0, 56, 168), (206, 17, 38), (0, 56, 168)),
    ("ott", "Ottawa", "Senators", "OTT", (200, 16, 46), (194, 145, 44), (20, 20, 20)),
    ("phi", "Philadelphia", "Flyers", "PHI", (247, 73, 2), (20, 20, 20), (20, 20, 20)),
    ("pit", "Pittsburgh", "Penguins", "PIT", (20, 20, 20), (252, 181, 20), (20, 20, 20)),
    ("sjs", "San Jose", "Sharks", "SJS", (0, 109, 117), (20, 20, 20), (20, 20, 20)),
    ("sea", "Seattle", "Kraken", "SEA", (0, 22, 40), (153, 217, 217), (0, 22, 40)),
    ("stl", "St. Louis", "Blues", "STL", (0, 47, 135), (252, 181, 20), (0, 47, 135)),
    ("tbl", "Tampa Bay", "Lightning", "TBL", (0, 40, 104), (250, 250, 250), (0, 40, 104)),
    ("tor", "Toronto", "Maple Leafs", "TOR", (0, 32, 91), (250, 250, 250), (0, 32, 91)),
    ("uta", "Utah", "Mammoth", "UTA", (20, 20, 20), (105, 179, 231), (20, 20, 20)),
    ("van", "Vancouver", "Canucks", "VAN", (0, 32, 91), (0, 132, 61), (0, 32, 91)),
    ("vgk", "Vegas", "Golden Knights", "VGK", (51, 63, 72), (185, 151, 91), (20, 20, 20)),
    ("wsh", "Washington", "Capitals", "WSH", (200, 16, 46), (4, 30, 66), (4, 30, 66)),
    ("wpg", "Winnipeg", "Jets", "WPG", (4, 30, 66), (172, 22, 44), (4, 30, 66)),
]
FIRST = ("Alex Ben Cal Dane Eli Finn Gabe Hank Ivan Jake Kyle Liam Mats Nick Owen Pete Quinn Reid Sam Ty "
         "Vic Wes Zach Abe Bo Cole Drew Emil Gus Hugo Jon Kurt Lars Milo Nils Otto Paul Rolf Sven Theo").split()
LAST = ("Ahlberg Barrow Caskey Dunmore Ekholt Farrow Gillis Haldane Iverson Jarvi Kessling Lundqvar Marchand "
        "Norberg Oakley Pellerin Quist Rasko Strand Tolliver Ulven Vasko Whitlock Yarrow Zeller Brisbois Corrigan "
        "Delorme Fenwick Grummet Holloway Jansky Kowal Lindell Mercier Nyquist Orlov Paquin Renfrew Sorenson "
        "Thibault Vandal Westergard Brunell Cloutier Dufresne Engstrom Falk Gagnon Hedberg").split()

SK_RATINGS = ("speed", "shot_power", "shot_accuracy", "passing", "puck_control", "checking", "defense", "endurance")
G_RATINGS = ("reflexes", "positioning", "glove", "blocker", "rebound_control", "endurance")


def rating(rng, base, spread=10):
    return max(40, min(99, int(rng.gauss(base, spread))))


def skater(rng, pos, quality, used):
    name = None
    while name is None or name in used:
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    used.add(name)
    base = 62 + quality
    r = {k: rating(rng, base) for k in SK_RATINGS}
    if pos in ("LD", "RD"):
        r["defense"] = rating(rng, base + 8)
        r["checking"] = rating(rng, base + 6)
        r["shot_accuracy"] = rating(rng, base - 6)
    else:
        r["shot_accuracy"] = rating(rng, base + 4)
        r["puck_control"] = rating(rng, base + 4)
    return {"name": name, "pos": pos, "ratings": r}


def goalie(rng, quality, used):
    name = None
    while name is None or name in used:
        name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    used.add(name)
    return {"name": name, "pos": "G", "ratings": {k: rating(rng, 68 + quality, 8) for k in G_RATINGS}}


def build(team_list, seed, name, out):
    rng = random.Random(seed)
    used = set()
    teams = []
    for tid, city, nick, abbr, c1, c2, c3 in team_list:
        q = rng.randint(-4, 8)
        players, numbers = [], rng.sample(range(2, 99), 22)
        for line, quality in enumerate([q + 8, q + 3, q - 2, q - 7]):
            for pos in ("C", "LW", "RW"):
                players.append(skater(rng, pos, quality, used))
        for pair, quality in enumerate([q + 6, q + 1, q - 4]):
            for pos in ("LD", "RD"):
                players.append(skater(rng, pos, quality, used))
        players.append(goalie(rng, q + 4, used))
        players.append(goalie(rng, q - 4, used))
        for p, n in zip(players, numbers):
            p["number"] = n
        taken = {p["number"] for p in players if p["pos"] != "G"}
        goalie_nums = [p for p in players if p["pos"] == "G"]
        for g, choices in zip(goalie_nums, ([1, 30, 31, 35], [29, 33, 34, 40])):
            free = [n for n in choices if n not in taken] or [n for n in range(1, 99) if n not in taken]
            g["number"] = rng.choice(free)
            taken.add(g["number"])
        teams.append({"id": tid, "city": city, "name": nick, "abbr": abbr,
                      "colors": {"home": list(c1), "trim": list(c2), "accent": list(c3)},
                      "players": players})
    out.write_text(json.dumps({"league": name, "teams": teams}, indent=1), encoding="utf-8")
    print("wrote", out, len(teams), "teams")


def main():
    build(TEAMS, 1994, "Front Page Hockey League", OUT)
    build(NHL, 2025, "NHL", OUT_NHL)


if __name__ == "__main__":
    main()
