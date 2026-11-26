"""M5 (art, presentation, audio, replay) and M6 (menus, options, box score, 2-player, soak) tests."""
import math
import os
import time
from types import SimpleNamespace

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame  # noqa: E402

from engine import options as opt  # noqa: E402
from engine.camera import Camera  # noqa: E402
from hockey import boxscore  # noqa: E402
from hockey import league as lg  # noqa: E402
from hockey.game import FACEOFF, FINAL, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402

T = Tuning.load()
pygame.init()
pygame.display.set_mode((1, 1))


def game(**kw):
    g = Game(T, seed=kw.pop("seed", 2), n=5, **kw)
    g.camera = Camera(40.7, 100.0, margin_ft=8)
    return g


def finished(seed=1, period=40):
    g = Game(T, seed=seed, n=5, human=None, period_seconds=period)
    while g.phase != FINAL:
        g.step()
    return g


# ----- M5: figures ---------------------------------------------------------------------------------------
def test_yaw_mapping_matches_the_kit():
    from render.figures import yaw_index
    assert yaw_index(math.pi / 2) == 0         # skating up the screen: back to the camera
    assert yaw_index(math.pi) == 8             # screen-left
    assert yaw_index(-math.pi / 2) == 16       # toward the camera
    assert yaw_index(0.0) == 24                # screen-right


def test_figure_sprites_are_coloured_per_team():
    from render.figures import Figures, skater_palette
    f = Figures()
    a, _ = f.sprite("skate", 3, 5, skater_palette((200, 0, 0), (255, 255, 255), (0, 0, 0)), "red", 60)
    b, _ = f.sprite("skate", 3, 5, skater_palette((0, 0, 200), (255, 255, 255), (0, 0, 0)), "blue", 60)
    assert 50 <= a.get_height() <= 75
    assert a.get_at((a.get_width() // 2, a.get_height() // 3)) != b.get_at((b.get_width() // 2, b.get_height() // 3))


def test_pose_follows_the_skater_state():
    from render.figures import skater_pose
    from hockey.skater import Skater
    s = Skater()
    assert skater_pose(s)[0] == "ready"
    s.vy, s.facing = 30.0, math.pi / 2
    assert skater_pose(s)[0] == "skate"
    s.tags["coast"] = True
    assert skater_pose(s)[0] == "glide"
    s.tags["coast"] = False
    s.vy = -30.0
    assert skater_pose(s)[0] == "backskate"
    s.winding = True
    assert skater_pose(s)[0] == "windup"
    s.winding, s.down_ticks = False, 50
    assert skater_pose(s)[0] in ("fall", "down")
    s.down_ticks = 0
    for anim, pose in (("slap", "slap"), ("wrist", "wrist"), ("pass", "pass"), ("check", "check")):
        s.tags["anim"] = (anim, 12)
        assert skater_pose(s)[0] == pose


def test_every_pose_the_game_asks_for_is_in_the_hockey_pack():
    """The figure pack is the kit's hockey outfit: skater poses and the goalie's g_* saves."""
    from render.figures import Figures
    poses = Figures().meta["poses"]
    for name in ("ready", "skate", "glide", "backskate", "windup", "slap", "wrist", "pass", "check", "fall",
                 "down", "getup", "celebrate", "g_ready", "g_butterfly", "g_glove", "g_blocker", "g_sprawl", "g_cover"):
        assert name in poses, name
    assert len(poses["skate"]["cells"]) == 16 and len(poses["skate"]["cells"][0]) == 32
    assert "blade" in Figures().materials and "pad" in Figures().materials


def test_goalie_save_pose_matches_where_the_puck_was():
    from hockey.goalie import Goalie
    from render.figures import goalie_pose
    g = Goalie(sign=1, facing=-math.pi / 2)          # top net, facing down the ice: his left is +x
    assert g._save_kind(1.0, 0.0, 3.0) == "glove"
    assert g._save_kind(-1.0, 0.0, 3.0) == "blocker"
    assert g._save_kind(0.5, 0.0, 0.2) == "butterfly"
    assert g._save_kind(-3.5, 0.0, 0.2) == "sprawl"
    g.pose, g.save_kind = "save", "glove"
    assert goalie_pose(g) == ("g_glove", 0)


# ----- M5: arena, fx, replay, audio ------------------------------------------------------------------------
def test_arena_draws_a_live_game_fast():
    from render.arena import Arena, H, W
    from render.broadcast import Broadcast
    from render.fx import FX
    g = game(human=0)
    a, fx, hud = Arena(g.rink), FX(), Broadcast()
    s = pygame.Surface((W, H))
    for _ in range(200):
        g.step((0.0, 1.0))
        g.camera.update(g.puck)
        fx.step(g)
    t0 = time.time()
    for _ in range(30):
        a.draw(s, g, fx, hud)
    assert (time.time() - t0) / 30 < 0.03          # well inside a 60 fps frame


def test_replay_plays_back_recorded_frames():
    from render.arena import Arena, H, W
    from render.replay import Replay
    g = game(human=None)
    r, a = Replay(seconds=2), Arena(g.rink)
    for _ in range(300):
        g.step()
        g.camera.update(g.puck)
        r.record(g)
    assert len(r.buf) == 120
    assert r.start()
    s = pygame.Surface((W, H))
    n = 0
    while (fr := r.frame()) is not None:
        a.draw(s, fr)
        n += 1
    assert n >= 120 / r.speed - 2


def test_audio_synthesizes_every_sound():
    from engine.audio import synth
    snd = synth()
    for k in ("stick", "slap", "boards", "post", "check", "whistle", "horn", "cheer", "organ", "crowd"):
        assert len(snd[k]) > 100 and abs(int(snd[k].max())) > 1000


def test_sound_never_changes_the_game():
    from engine.audio import direct
    a = Game(T, seed=9, n=5, human=None, period_seconds=30)
    b = Game(T, seed=9, n=5, human=None, period_seconds=30)
    loud = SimpleNamespace(ok=True, play=lambda *x, **k: None)
    while a.phase != FINAL:
        a.step()
        direct(loud, a)
    while b.phase != FINAL:
        b.step()
    assert [(t.score, t.shots) for t in a.teams] == [(t.score, t.shots) for t in b.teams] and a.frame == b.frame


def test_fx_reacts_to_events():
    from render.fx import FX
    g = game(human=None)
    fx = FX()
    g.events = [("check", "down", 30.0), ("goal", 1)]
    fx.step(g)
    assert fx.shake > 0 and 1 in fx.goal_light


# ----- M6: options, menus, box score -------------------------------------------------------------------------
def test_options_roundtrip_and_game_kwargs(tmp_path):
    o = opt.load(tmp_path / "none.json")
    o.update(players=2, period=1, difficulty=2, overtime=2)
    opt.save(o, tmp_path / "o.json")
    back = opt.load(tmp_path / "o.json")
    assert back == o
    kw = opt.game_kwargs(back)
    assert kw["human"] == 0 and kw["human2"] == 1 and kw["period_seconds"] == 600
    assert kw["difficulty"] == "hard" and kw["rules"]["overtime"] == "none"


def test_setup_never_picks_the_same_team_twice():
    from render.screens import Fonts, Setup
    o = dict(opt.DEFAULTS)
    st = Setup(Fonts(), o, lg.load())
    for _ in range(20):
        st._cycle("home", 1)
        assert o["home"] != o["away"]
    st.i = st.rows.index("START GAME")
    assert st.handle({"a"}) == "start"


def test_menus_and_postgame_draw():
    from render.screens import Controls, Fonts, ListMenu, PostGame, Setup, Title
    f = Fonts()
    s = pygame.Surface((768, 672))
    for scr in (Title(f), ListMenu(f, "MAIN", ["A", "B"], ["a", "b"]), Setup(f, dict(opt.DEFAULTS), lg.load()), Controls(f)):
        scr.draw(s)
    pg = PostGame(f, finished())
    for p in range(3):
        pg.page = p
        pg.draw(s)
    assert pg.handle({"a"}) == "menu"


def test_box_score_adds_up():
    g = finished(seed=3, period=60)
    stars = boxscore.three_stars(g)
    assert len(stars) == 3
    for tm in g.teams:
        line = boxscore.team_line(g, tm)
        assert line["goals"] == tm.score and line["shots"] == tm.shots
        rows = boxscore.skater_rows(g, tm)
        assert rows and sum(r["g"] for r in rows) <= tm.score
        gr = boxscore.goalie_row(g, tm)
        assert gr["sa"] >= gr["ga"]


# ----- M6: two players -------------------------------------------------------------------------------------
def test_two_players_each_control_their_own_team():
    g = Game(T, seed=4, n=5, human=0, human2=1)
    while g.phase == FACEOFF:
        g.step()
    g.step((0.0, 1.0), {"c"}, {"c"}, p2=(None, {"c"}, {"c"}))
    assert g.ctrl[0].team == 0 and g.ctrl[1].team == 1
    a0, b0 = g.ctrl[0], g.ctrl[1]
    ya = a0.y
    for _ in range(30):
        g.step((0.0, 1.0), set(), set(), p2=((0.0, -1.0), set(), set()))
    assert g.ctrl[0] is a0 or g.ctrl[0].team == 0
    assert a0.y > ya


def test_two_player_game_finishes():
    g = Game(T, seed=5, n=5, human=0, human2=1, period_seconds=30)
    for _ in range(60 * 60 * 8):
        g.step(None, set(), set(), p2=(None, set(), set()))
        if g.phase == FINAL:
            break
    assert g.phase == FINAL


# ----- M6: the whole app, headless ----------------------------------------------------------------------------
def test_app_soak_visits_every_state():
    import main
    args = SimpleNamespace(cpu=False, period=None, quick=False, smoke=16000, seed=3, mode="5v5", shots=None)
    app = main.App(args)
    app.run()
    assert {"game", "pause", "post"} <= app.visited
