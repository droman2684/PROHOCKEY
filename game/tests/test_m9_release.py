"""M9 (1.0) tests: accessibility options, remapping, assists, save location, ROM independence,
frame-time budget, and the exploit probe."""
import importlib
import math
import os
import re
from pathlib import Path

import pygame
import pytest

from engine import options as opt
from engine.controls import Bindings
from hockey.game import FACEOFF, Game
from hockey.tuning import Tuning

T = Tuning.load()
GAME = Path(__file__).resolve().parents[1]


# ----- accessibility -------------------------------------------------------------------------------------
def test_options_screen_changes_and_saves(tmp_path):
    from render.screens import Fonts, OptionsScreen
    o = dict(opt.DEFAULTS)
    scr = OptionsScreen(Fonts(), o)
    scr.i = scr.rows.index("volume")
    scr.handle({"left"})
    assert o["volume"] == 7
    scr.i = scr.rows.index("game_speed")
    scr.handle({"right"})
    assert opt.SPEEDS[o["game_speed"]][1] == 0.85
    scr.i = scr.rows.index("team_markers")
    scr.handle({"a"})
    assert o["team_markers"]
    scr.draw(pygame.Surface((768, 672)))
    opt.save(o, tmp_path / "o.json")
    assert opt.load(tmp_path / "o.json")["team_markers"]


def test_remap_moves_a_key_and_protects_reserved_ones(tmp_path):
    b = Bindings()
    ok, msg = b.bind("keyboard", "c", "space")
    assert ok and b.action_for("keyboard", "space") == "c"
    ok, msg = b.bind("keyboard", "a", "space")
    assert ok and "MOVED FROM C" in msg and b.action_for("keyboard", "space") == "a"
    assert not b.bind("keyboard", "b", "escape")[0]
    b.save(tmp_path / "c.json")
    assert Bindings.load(tmp_path / "c.json").action_for("keyboard", "space") == "a"
    b.reset()
    assert b.action_for("keyboard", "space") is None


def test_remap_screen_captures_the_next_key():
    from render.screens import Fonts, RemapScreen
    b = Bindings()
    b.save = lambda *a: None
    scr = RemapScreen(Fonts(), b)
    scr.i = scr.actions.index("b")
    scr.handle({"a"})
    assert scr.waiting
    scr.key("m")
    assert not scr.waiting and b.action_for("keyboard", "m") == "b"
    scr.draw(pygame.Surface((768, 672)))


def live(**kw):
    g = Game(T, seed=4, n=5, human=0, **kw)
    while g.phase == FACEOFF:
        g.step()
    g.faceoff_open = False
    return g


def test_aim_assist_shoots_for_the_far_side_of_the_goalie():
    g = live(assists={"aim_assist": True})
    me = g.teams[0].skaters[0]
    a = g.teams[0].attack
    me.x, me.y, me.facing = 0.0, a * 60.0, a * math.pi / 2
    g.puck.carrier, g.puck.last_touch = me, me
    g.puck.x, g.puck.y = me.blade(T.stick.carry_dist)
    gl = g.teams[1].goalie
    gl.x = 1.5                                       # cheating to his right
    g.shoot(me, 2, None)
    # projected crossing of the goal line is on the other side
    p = g.puck
    tcross = (a * g.rink.goal_line - p.y) / p.vy
    assert p.x + p.vx * tcross < 0


def test_auto_switch_can_be_turned_off():
    assert live(assists={"auto_switch": False}).assists["auto_switch"] is False
    kw = opt.game_kwargs(dict(opt.DEFAULTS, auto_switch=False, aim_assist=True))
    assert kw["assists"] == {"auto_switch": False, "aim_assist": True}


def test_team_markers_and_large_text_draw():
    from engine.camera import Camera
    from render.arena import Arena
    from render.broadcast import Broadcast
    g = live()
    g.camera = Camera(40.7, 100.0, margin_ft=8)
    a = Arena(g.rink)
    a.markers = True
    s = pygame.Surface((768, 672))
    a.draw(s, g, None, Broadcast(large=True))
    assert Broadcast(large=True).f.get_height() > Broadcast().f.get_height()


# ----- release plumbing ------------------------------------------------------------------------------------
def test_saves_location_can_be_overridden(monkeypatch, tmp_path):
    import paths
    monkeypatch.setenv("HOCKEY_SAVES", str(tmp_path))
    assert importlib.reload(paths).SAVES == tmp_path
    monkeypatch.delenv("HOCKEY_SAVES")
    importlib.reload(paths)


def test_the_game_never_touches_the_rom_study():
    """Definition of success (CLAUDE.md): the game works with the ROM deleted. No runtime file
    may reference the ROM, its working copy, recordings, research or the analysis toolkit."""
    bad = re.compile(r"(?i:nhl94\.bin|NHL Hockey 94|original/|work/|GenesisAnalysis|research/recordings|disassembly/)"
                     r"|\w\.State\b")              # BizHawk savestates; case-sensitive so self.state doesn't match
    for folder in ("src", "data"):
        for f in (GAME / folder).rglob("*"):
            if f.suffix in (".py", ".json"):
                text = f.read_text(encoding="utf-8", errors="ignore")
                assert not bad.search(text), f"{f} references the ROM study"
    assets = [p.suffix.lower() for p in (GAME / "assets").rglob("*") if p.is_file()]
    assert ".bin" not in assets


def test_frame_time_budget():
    import sys
    sys.path.insert(0, str(GAME / "tools"))
    import perf_probe
    r = perf_probe.measure(600)
    assert r["p99"] < 16.7 and r["startup_s"] < 5.0


def test_no_unstoppable_shots():
    import sys
    sys.path.insert(0, str(GAME / "tools"))
    import qa_probes
    rates = {}
    for kind in ("wrist", "slap", "one-timer"):
        for x, y in ((0, 65), (0, 75), (-14, 65)):
            rates[(kind, x, y)] = sum(qa_probes.trial(T, 2000 + k, x, y, kind) for k in range(6)) / 6
    assert max(rates.values()) <= 0.5, rates
