"""Control bindings for the classic 3-button layout (adapted from the football engine).

Actions: the d-pad, A / B / C, START. Keys are pygame key names; pad buttons are SDL
GameController position names. A Genesis-style A-B-C row maps onto a modern pad's
X-A-B (left, bottom, right face buttons). No pygame import, so this is unit-testable.
"""
import copy
import json
import os
from pathlib import Path

import paths

ACTIONS = ["up", "down", "left", "right", "a", "b", "c", "start"]
LABELS = {
    "up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT",
    "a": "A  SPEED BURST", "b": "B  PASS", "c": "C  SHOOT (TAP WRIST / HOLD SLAP)", "start": "START  PAUSE",
}
DEFAULTS = {
    "keyboard": {
        "up": ["up", "w"], "down": ["down", "s"], "left": ["left", "a"], "right": ["right", "d"],
        "a": ["j", "z"], "b": ["k", "x"], "c": ["l", "c"], "start": ["return", "p"],
    },
    "pad": {
        "up": ["dpup"], "down": ["dpdown"], "left": ["dpleft"], "right": ["dpright"],
        "a": ["x", "button2"], "b": ["a", "button0"], "c": ["b", "button1"],
        "start": ["start", "button7"],
    },
}
# Two players on one keyboard: P1 on WASD + J/K/L, P2 on the arrows + , . /
DEFAULTS_P1_SPLIT = {
    "keyboard": {"up": ["w"], "down": ["s"], "left": ["a"], "right": ["d"],
                 "a": ["j"], "b": ["k"], "c": ["l"], "start": ["return"]},
    "pad": DEFAULTS["pad"],
}
DEFAULTS_P2 = {
    "keyboard": {"up": ["up"], "down": ["down"], "left": ["left"], "right": ["right"],
                 "a": [","], "b": ["."], "c": ["/"], "start": ["right shift"]},
    "pad": DEFAULTS["pad"],
}
RESERVED_KEYS = {"escape", "f1", "f11", "f12"}
PAD_BUTTONS = ["a", "b", "x", "y", "back", "guide", "start", "leftstick", "rightstick",
               "leftshoulder", "rightshoulder", "dpup", "dpdown", "dpleft", "dpright"]

SAVE_PATH = paths.SAVES / "controls.json"


class Bindings:
    def __init__(self, data=None, base=None):
        self.data = copy.deepcopy(base or DEFAULTS)
        if data:
            for device in ("keyboard", "pad"):
                for action, names in data.get(device, {}).items():
                    if action in ACTIONS and isinstance(names, list):
                        self.data[device][action] = [str(n) for n in names]

    @classmethod
    def load(cls, path=None):
        try:
            return cls(json.loads(Path(path or SAVE_PATH).read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return cls()

    def save(self, path=None):
        path = Path(path or SAVE_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def keys(self, action):
        return self.data["keyboard"][action]

    def buttons(self, action):
        return self.data["pad"][action]

    def bind(self, device, action, name):
        """Make `name` the binding for `action` on `device` (from the football engine). It moves off
        any other action that had it. Returns (ok, message)."""
        if device == "keyboard" and name in RESERVED_KEYS:
            return False, f"{name.upper()} IS RESERVED"
        moved = None
        for other in ACTIONS:
            if other != action and name in self.data[device][other]:
                self.data[device][other].remove(name)
                moved = other
        keep = [n for n in self.data[device][action] if device == "pad" and n.startswith("button") and n != name]
        self.data[device][action] = [name] + keep
        return True, (f"{name.upper()} MOVED FROM {moved.upper()}" if moved else f"{action.upper()} = {name.upper()}")

    def reset(self):
        self.data = copy.deepcopy(DEFAULTS)

    def action_for(self, device, name):
        for action in ACTIONS:
            if name in self.data[device][action]:
                return action
        return None
