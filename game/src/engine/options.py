"""Exhibition options, remembered between runs in saves/options.json. No pygame."""
import json
import os
from pathlib import Path

import paths

SAVE = paths.SAVES / "options.json"

PLAYERS = ["1P HOME vs CPU", "1P AWAY vs CPU", "2P VERSUS", "CPU vs CPU"]
PERIODS = [("5 MIN", 300), ("10 MIN", 600), ("20 MIN", 1200), ("2 MIN", 120)]
DIFFS = ["easy", "normal", "hard"]
OT = [("OT + SHOOTOUT", "shootout"), ("SUDDEN-DEATH OT", "ot"), ("TIES STAND", "none")]

DEFAULTS = {"league": "fphl", "home": "hbr", "away": "nth", "players": 0, "period": 0, "difficulty": 1, "offsides": True,
            "icing": True, "penalties": True, "overtime": 0, "line_changes": True, "sound": True, "replays": True,
            # M9 accessibility / display
            "fullscreen": False, "volume": 8, "game_speed": 0, "auto_switch": True, "aim_assist": False,
            "team_markers": False, "large_text": False}
SPEEDS = [("100%", 1.0), ("85%", 0.85), ("70%", 0.7)]


def load(path=None):
    try:
        data = json.loads(Path(path or SAVE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    out = dict(DEFAULTS)
    out.update({k: v for k, v in data.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    return out


def save(opts, path=None):
    path = Path(path or SAVE)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(opts, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def game_kwargs(opts):
    """Options -> Game(...) keyword arguments."""
    mode = opts["players"]
    human, human2 = {0: (0, None), 1: (1, None), 2: (0, 1), 3: (None, None)}[mode]
    return {"teams": (opts["home"], opts["away"]), "human": human, "human2": human2,
            "assists": {"auto_switch": opts["auto_switch"], "aim_assist": opts["aim_assist"]},
            "period_seconds": PERIODS[opts["period"]][1], "difficulty": DIFFS[opts["difficulty"]],
            "rules": {"offsides": opts["offsides"], "icing": opts["icing"], "penalties": opts["penalties"],
                      "overtime": OT[opts["overtime"]][1], "line_changes": opts["line_changes"]}}
