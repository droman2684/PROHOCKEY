"""Loads game/data/tuning.json. Every number there carries a 'why' (checked by tests)."""
import copy
import json
from pathlib import Path

import paths

PATH = paths.DATA / "tuning.json"


class Section(dict):
    """A tuning section with attribute access: T.skating.top_speed."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as e:
            raise AttributeError(name) from e


class Tuning:
    def __init__(self, data):
        self.raw = data
        for name, sec in data.items():
            setattr(self, name, Section({k: v for k, v in sec.items() if k != "why"}))

    @classmethod
    def load(cls, path=None, overrides=None):
        data = json.loads(Path(path or PATH).read_text(encoding="utf-8"))
        if overrides:
            data = copy.deepcopy(data)
            for sec, vals in overrides.items():
                data[sec].update(vals)
        return cls(data)
