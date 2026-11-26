"""1.2: the NHL league (32 teams, generated players), switching leagues, logos (our crests or the
user's own images), 16-team playoffs and the screens that have to fit 32 teams."""
import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame  # noqa: E402

from engine import options as opt  # noqa: E402
from hockey import franchise as fr  # noqa: E402
from hockey import league as lg  # noqa: E402
from hockey.game import Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402

S = pygame.Surface((768, 672))


def test_nhl_league_has_32_complete_teams():
    nhl = lg.load(which="nhl")
    teams = nhl["teams"]
    assert len(teams) == 32
    assert len({t["id"] for t in teams}) == 32 and len({t["abbr"] for t in teams}) == 32
    assert not {t["id"] for t in teams} & {t["id"] for t in lg.load(which="fphl")["teams"]}   # ids don't collide
    for t in teams:
        assert sum(p["pos"] == "G" for p in t["players"]) == 2 and len(t["players"]) == 20, t["id"]
        for k in ("home", "trim", "accent"):
            assert len(t["colors"][k]) == 3 and all(0 <= c <= 255 for c in t["colors"][k])
    names = [p["name"] for t in teams for p in t["players"]]
    assert len(names) == len(set(names))                      # generated, fictional, unique
    assert {"tor", "mtl", "bos", "edm", "uta", "sea", "vgk"} <= {t["id"] for t in teams}


def test_our_league_is_the_default_and_unchanged():
    assert opt.DEFAULTS["league"] == "fphl"
    assert len(lg.load()["teams"]) == 8 and lg.load()["key"] == "fphl"


def test_switching_leagues_keeps_home_and_away_valid():
    o = dict(opt.DEFAULTS)
    lg.fit_teams(o, lg.load(which="nhl"))
    ids = [t["id"] for t in lg.load(which="nhl")["teams"]]
    assert o["home"] in ids and o["away"] in ids and o["home"] != o["away"]


def test_setup_screen_switches_league():
    from render.screens import Fonts, Setup
    o = dict(opt.DEFAULTS)
    scr = Setup(Fonts(), o, lg.load())
    scr.i = scr.rows.index("league")
    scr.handle({"right"})
    assert o["league"] == "nhl" and len(scr.ids) == 32 and o["home"] in scr.ids
    scr.draw(S)
    scr.i = scr.rows.index("home")
    for _ in range(31):
        scr.handle({"right"})
        scr.draw(S)                                            # every card (and its logo) draws


def test_nhl_exhibition_game_plays():
    nhl = lg.load(which="nhl")
    g = Game(Tuning.load(), seed=3, n=5, teams=("tor", "mtl"), league=nhl, human=None,
             period_seconds=30)
    for _ in range(3000):
        g.step()
    assert g.teams[0].data["id"] == "tor" and g.teams[1].abbr == "MTL"


def test_nhl_season_runs_with_16_playoff_teams():
    st = fr.new_state("season", "tor", {"games_per_team": 14, "playoff_teams": 16, "series_len": 1}, seed=9,
                      league=lg.load(which="nhl"))
    assert len(st["teams"]) == 32 and len(st["schedule"]) == 14
    fr.sim_to_end_of_regular(st)
    assert sum(r["gp"] for r in fr.standings(st)) == 32 * 14
    fr.start_playoffs(st)
    assert len(st["playoffs"]["series"]) == 8
    fr.sim_playoffs(st)
    assert st["playoffs"]["champion"] in {t["id"] for t in st["teams"]}


def test_new_league_screen_offers_the_nhl_and_16_team_playoffs():
    from render.league_ui import NewLeague
    from render.screens import Fonts
    o = dict(opt.DEFAULTS)
    nl = NewLeague(Fonts(), "franchise", lg.load(), o)
    assert nl.PLAYOFF == [4] and len(nl.ids) == 8
    nl.i = nl.rows.index("league")
    nl.handle({"right"})
    assert len(nl.ids) == 32 and nl.settings()["playoff_teams"] == 16 and o["league"] == "nhl"
    nl.draw(S)


def test_bracket_fits_16_teams():
    from render.league_ui import BracketView, LeagueUI
    from render.screens import Fonts
    st = fr.new_state("season", "tor", {"games_per_team": 4, "playoff_teams": 16, "series_len": 1}, seed=2,
                      league=lg.load(which="nhl"))
    fr.sim_to_end_of_regular(st)
    fr.start_playoffs(st)
    ui = LeagueUI(Fonts(), st)
    ui.save = lambda: None
    surf = pygame.Surface((768, 672))
    BracketView().draw(surf, ui)
    fr.sim_playoffs(st)
    BracketView().draw(surf, ui)                               # all four rounds and the champion


def test_crests_and_user_logos(tmp_path, monkeypatch):
    import paths
    from render import logos
    monkeypatch.setattr(paths, "LOGOS", tmp_path)
    logos._cache.clear()
    logos._files.clear()
    tor = lg.team_by_id(lg.load(which="nhl"), "tor")
    crest = logos.logo(tor, 64)
    assert crest.get_size() == (64, 64) and crest.get_at((32, 32)).a == 255 and crest.get_at((1, 63)).a == 0
    # a user-supplied image wins, scaled into the box keeping its shape
    img = pygame.Surface((200, 100), pygame.SRCALPHA)
    img.fill((10, 200, 30, 255))
    pygame.image.save(img, str(tmp_path / "mtl.png"))
    mtl = lg.team_by_id(lg.load(which="nhl"), "mtl")
    got = logos.logo(mtl, 64)
    c = got.get_at((32, 32))
    assert logos.has_user_logo(mtl) and c.g > 180 and c.r < 30 and got.get_at((32, 2)).a == 0
    logos.ensure_folder([lg.load(which="nhl")])
    assert "tor" in (tmp_path / "README.txt").read_text(encoding="utf-8")
    logos._cache.clear()
    logos._files.clear()


def test_center_ice_shows_the_home_logo():
    from engine.camera import Camera
    from main import _center_team
    from render.arena import Arena
    nhl = lg.load(which="nhl")
    g = Game(Tuning.load(), seed=1, n=5, teams=("edm", "cgy"), league=nhl, human=None)
    assert _center_team(g)["id"] == "edm"
    g2 = Game(Tuning.load(), seed=1, n=5, human=None)
    assert _center_team(g2) is None                           # our league: the FPHL emblem
    g.camera = Camera(40.7, 100.0, margin_ft=8)
    a = Arena(g.rink, center=_center_team(g))
    a.draw(S, g, None, None)
    assert math.isfinite(a.cam_y)


def test_nhl_franchise_two_years():
    """32 teams through the whole franchise loop: season, 16-team playoffs, re-signing, a 32-team
    draft, free agency and the next season, with legal rosters every year."""
    import collections

    from test_m7_m8_franchise import run_offseason
    st = fr.new_state("franchise", "edm", {"games_per_team": 14, "playoff_teams": 16, "series_len": 1}, seed=21,
                      league=lg.load(which="nhl"))
    for _ in range(2):
        fr.sim_to_end_of_regular(st)
        fr.sim_playoffs(st)
        run_offseason(st, user_pick=False)
    assert st["year"] == 2028 and len(st["history"]) == 2 and len(st["teams"]) == 32
    for t in st["teams"]:
        assert len(t["roster"]) <= fr.ACTIVE_MAX and len(t["reserve"]) <= fr.RESERVE_MAX
        pos = collections.Counter(p["pos"] for p in fr.game_team(st, t["id"])["players"])
        assert pos["G"] == 2 and sum(v for k, v in pos.items() if k != "G") == 18, (t["id"], pos)
