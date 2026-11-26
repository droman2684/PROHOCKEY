import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


@pytest.fixture(autouse=True)
def _pygame_alive():
    """The app soak test ends with pygame.quit(); later tests that draw need it back."""
    if "pygame" in sys.modules:
        import pygame
        if not pygame.get_init() or not pygame.font.get_init():
            pygame.init()
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((1, 1))
    yield
