"""M1 app-level tests: 3-button bindings, the vertical camera, and a headless render."""
import os

import pytest

from engine.camera import Camera
from engine.controls import ACTIONS, Bindings
from hockey.drill import SkateShootDrill
from hockey.puck import Puck
from hockey.tuning import Tuning

T = Tuning.load()


def test_classic_three_buttons():
    assert {"a", "b", "c"} <= set(ACTIONS)
    assert not {"x", "y", "l"} & set(ACTIONS)
    b = Bindings()
    # Genesis A-B-C row -> modern pad left / bottom / right face buttons
    assert b.action_for("pad", "x") == "a"
    assert b.action_for("pad", "a") == "b"
    assert b.action_for("pad", "b") == "c"
    assert b.action_for("keyboard", "l") == "c"


def test_camera_scrolls_vertically_and_stops_at_the_ends():
    cam = Camera(half_view_ft=37.8, rink_half_length=100.0)
    p = Puck(y=95.0)
    for _ in range(400):
        cam.update(p)
    assert cam.x == 0.0
    assert cam.y == pytest.approx(cam.limit, abs=0.01)
    assert cam.limit < 100.0 - 30


def test_camera_leads_the_play():
    cam = Camera(half_view_ft=37.8, rink_half_length=100.0)
    p = Puck(y=0.0, vy=40.0)
    for _ in range(200):
        cam.update(p)
    assert cam.y > 15.0


def test_render_headless():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame
    from render.rink_view import H, W, RinkView
    pygame.init()
    pygame.display.set_mode((1, 1))
    d = SkateShootDrill(T, seed=1)
    d.camera = Camera(37.8, 100.0)
    surf = pygame.Surface((W, H))
    view = RinkView(d.rink)
    for n in range(240):
        d.step((0.0, 1.0), {"c"} if 80 < n < 110 else set(), {"c"} if n == 81 else set())
        d.camera.update(d.puck)
        view.draw(surf, d)
    # the ice is drawn, and the HUD bar sits at the bottom
    assert surf.get_at((W // 2, 40))[:3] != (0, 0, 0)
    assert surf.get_at((2, H - 2))[:3] == (12, 14, 24)
