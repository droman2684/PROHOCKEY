"""M7/M8 screens, driven headless: the hub, tables, bracket, lines, trades, free agents, the
offseason flow, and a league game played through the app's real-engine path."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: E402

from hockey import franchise as fr  # noqa: E402
from hockey.game import FINAL  # noqa: E402

pygame.init()
pygame.display.set_mode((1, 1))
S = pygame.Surface((768, 672))


def ui_for(mode="franchise", seed=5, games=14):
    from render.league_ui import LeagueUI
    from render.screens import Fonts
    st = fr.new_state(mode, "hbr", {"games_per_team": games}, seed=seed)
    ui = LeagueUI(Fonts(), st)
    ui.save = lambda: None                    # tests don't touch the real save files
    return ui


def choose(ui, label):
    """Select a hub/menu item by label and activate it."""
    v = ui.stack[-1]
    items = v.items() if callable(v.items) else v.items
    v.i = [lab for lab, _ in items].index(label)
    return ui.handle({"a"})


def test_hub_offers_the_right_actions():
    ui = ui_for()
    labels = [l for l, _ in ui.stack[-1].items()]
    for want in ("PLAY NEXT GAME", "SIM NEXT DAY", "SIM TO PLAYOFFS", "STANDINGS", "LEADERS", "MY TEAM", "LINES",
                 "TRANSACTIONS", "SAVE & EXIT"):
        assert want in labels
    ui.draw(S)


def test_play_next_game_asks_the_app_to_play():
    ui = ui_for()
    ev = choose(ui, "PLAY NEXT GAME")
    assert ev[0] == "play" and "hbr" in ev[1:]


def test_tables_and_bracket_draw():
    ui = ui_for()
    choose(ui, "SIM 7 DAYS")
    for label in ("STANDINGS", "LEADERS", "MY TEAM"):
        choose(ui, label)
        v = ui.stack[-1]
        ui.draw(S)
        for _ in range(len(v.tabs)):
            ui.handle({"right"})
            ui.draw(S)
        ui.handle({"b"})
    choose(ui, "SIM TO PLAYOFFS")
    assert ui.st["phase"] == "playoffs"
    ui.draw(S)                                 # the bracket was pushed
    ui.handle({"a"})


def test_lines_swap_two_centers():
    ui = ui_for()
    choose(ui, "LINES")
    v = ui.stack[-1]
    rows = v._rows()[1]
    c1, c2 = [r[0] for r in rows if r[1] == "C"][:2]
    roster = fr.team(ui.st, "hbr")["roster"]
    before = roster.index(c1), roster.index(c2)
    v.on_select(c1)
    v.on_select(c2)
    assert (roster.index(c2), roster.index(c1)) == before


def test_trade_flow_through_the_screens():
    ui = ui_for()
    st = ui.st
    choose(ui, "TRANSACTIONS")
    choose(ui, "TRADE")
    mine = ui.stack[-1]
    best = max((p for p in fr.team(st, "hbr")["roster"] if st["players"][p]["pos"] != "G"),
               key=lambda p: fr.trade_value(st["players"][p]))
    mine.on_select(best)
    mine.on_start()
    pick = ui.stack[-1]
    theirs = min((p for p in fr.team(st, "ash")["roster"] if st["players"][p]["pos"] != "G"),
                 key=lambda p: fr.trade_value(st["players"][p]))
    pick.tab = [t["id"] for t in st["teams"] if t["id"] != "hbr"].index("ash")
    pick.on_select(theirs)
    assert st["players"][best]["team"] == "ash" and "ACCEPTED" in ui.flash


def test_full_season_mode_ends_with_awards():
    ui = ui_for(mode="season")
    choose(ui, "SIM TO PLAYOFFS")
    ui.handle({"a"})                           # close the bracket
    choose(ui, "SIM PLAYOFFS")
    assert ui.st["phase"] == "done"
    assert ui.stack[-1].title.endswith("AWARDS")
    ui.draw(S)


def test_franchise_offseason_through_the_screens():
    ui = ui_for(seed=8)
    st = ui.st
    fr.sim_to_end_of_regular(st)
    fr.sim_playoffs(st)
    ui._after_progress()
    ui.handle({"a"})                           # close awards
    choose(ui, "START OFFSEASON")
    ui.draw(S)
    ui.handle({"a"})                           # notes -> re-sign view
    rs = ui.stack[-1]
    rows = rs._rows()[1]
    if rows:
        rs.on_select(rows[0][0])
    rs.on_start()                               # -> draft view (or FA if the user has no pick left)
    while st["phase"] == "draft":
        v = ui.stack[-1]
        v.on_select(v._rows()[1][0][0])
        if st["phase"] == "draft":
            continue
    ui.draw(S)
    assert st["phase"] == "free_agency"
    while len(ui.stack) > 1:
        ui.pop()
    choose(ui, "START NEXT SEASON")
    assert st["year"] == 2027 and st["phase"] == "regular"


def test_league_game_plays_in_the_engine_and_is_recorded(tmp_path, monkeypatch):
    import main
    monkeypatch.setattr(fr, "SAVES", tmp_path)
    args = SimpleNamespace(cpu=False, period=None, quick=False, smoke=0, seed=4, mode="5v5", shots=None)
    app = main.App(args)
    ui = ui_for()
    ui.st["settings"]["period_seconds"] = 20
    app.league_ui = ui
    h, a = fr.user_game_today(ui.st)
    app.start_game(5, league=(ui.st, h, a))
    g = app.game
    assert g.teams[g.human].data["id"] == "hbr"
    while g.phase != FINAL:
        hum, g.human = g.human, None
        g.step()
        g.human = hum
    app.end_game()
    app._frame({"a"}, 1 / 60)                   # leave the postgame
    assert app.state == "league"
    assert ui.st["day"] == 1 and len(ui.st["results"]) == 4
    assert any(not r.get("sim") for r in ui.st["results"])
