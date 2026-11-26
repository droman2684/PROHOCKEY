"""Original audio (M5): every sound is synthesized here with numpy at startup, so nothing is
sampled from any game. A sound director maps sim events to sounds. If the mixer can't open
(headless, no device) everything becomes a silent no-op."""
import math
import random

import numpy as np

_rng = random.Random(7)          # never the game's rng: sound must not change the simulation

RATE = 22050


def _env(n, attack=0.005, decay=0.2):
    t = np.arange(n) / RATE
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / max(decay, 1e-4))


def _noise(n, rng):
    return rng.uniform(-1, 1, n)


def _lowpass(x, k):
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):          # one-pole filter; short sounds only
        acc += k * (x[i] - acc)
        y[i] = acc
    return y


def synth(rng=None):
    rng = rng or np.random.default_rng(94)
    S = {}
    n = int(0.09 * RATE)
    S["stick"] = (_lowpass(_noise(n, rng), 0.5) * 0.7 + np.sin(2 * math.pi * 900 * np.arange(n) / RATE) * 0.3) * _env(n, 0.001, 0.025)
    n = int(0.16 * RATE)
    S["slap"] = (_noise(n, rng) * 0.9) * _env(n, 0.001, 0.035) + np.sin(2 * math.pi * 140 * np.arange(n) / RATE) * _env(n, 0.001, 0.06)
    n = int(0.25 * RATE)
    S["boards"] = _lowpass(_noise(n, rng), 0.08) * 2.5 * _env(n, 0.002, 0.08)
    n = int(0.6 * RATE)
    t = np.arange(n) / RATE
    S["post"] = (np.sin(2 * math.pi * 1760 * t) + 0.5 * np.sin(2 * math.pi * 2630 * t)) * _env(n, 0.001, 0.18) * 0.6
    n = int(0.35 * RATE)
    S["check"] = _lowpass(_noise(n, rng), 0.05) * 3.0 * _env(n, 0.003, 0.09) + np.sin(2 * math.pi * 70 * np.arange(n) / RATE) * _env(n, 0.002, 0.12)
    n = int(0.12 * RATE)
    S["skate"] = _lowpass(_noise(n, rng), 0.35) * 0.35 * _env(n, 0.02, 0.05)
    n = int(0.7 * RATE)
    t = np.arange(n) / RATE
    vib = 1 + 0.03 * np.sin(2 * math.pi * 28 * t)
    S["whistle"] = (np.sin(2 * math.pi * 2900 * t * vib) * 0.5 + np.sin(2 * math.pi * 3150 * t * vib) * 0.3) * np.clip(t / 0.02, 0, 1) * np.clip((0.7 - t) / 0.08, 0, 1) * 0.5
    n = int(1.8 * RATE)
    t = np.arange(n) / RATE
    saw = sum(np.sin(2 * math.pi * f * k * t) / k for f in (110, 138.6) for k in range(1, 7))
    S["horn"] = saw * np.clip(t / 0.05, 0, 1) * np.clip((1.8 - t) / 0.3, 0, 1) * 0.18
    n = int(2.2 * RATE)
    t = np.arange(n) / RATE
    S["cheer"] = _lowpass(_noise(n, rng), 0.25) * np.sin(math.pi * np.clip(t / 2.2, 0, 1)) * 0.9
    # a short organ riff (original): a rising arpeggio with drawbar-ish harmonics
    notes = [262, 330, 392, 523, 392, 523]
    parts = []
    for f in notes:
        m = int(0.14 * RATE)
        tt = np.arange(m) / RATE
        tone = sum(np.sin(2 * math.pi * f * h * tt) / h for h in (1, 2, 3, 4))
        parts.append(tone * np.clip(tt / 0.01, 0, 1) * np.clip((0.14 - tt) / 0.03, 0, 1) * 0.22)
    S["organ"] = np.concatenate(parts)
    n = int(4.0 * RATE)
    S["crowd"] = _lowpass(_noise(n, rng), 0.12) * 0.25
    out = {}
    for k, v in S.items():
        v = np.clip(v, -1, 1)
        out[k] = (v * 26000).astype(np.int16)
    return out


class Audio:
    def __init__(self, enabled=True, volume=0.8):
        self.ok = False
        self.sounds = {}
        self.volume = volume
        if not enabled:
            return
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 2, 512)
            data = synth()
            for k, v in data.items():
                st = np.ascontiguousarray(np.stack([v, v], axis=1))
                snd = pygame.sndarray.make_sound(st)
                snd.set_volume(volume)
                self.sounds[k] = snd
            self.crowd_ch = None
            self.ok = True
        except Exception:
            self.ok = False

    def play(self, name, vol=1.0):
        if not self.ok or name not in self.sounds:
            return
        ch = self.sounds[name].play()
        if ch is not None:
            ch.set_volume(self.volume * vol)

    def ambience(self, on=True):
        if not self.ok:
            return
        snd = self.sounds["crowd"]
        if on and (self.crowd_ch is None or not self.crowd_ch.get_busy()):
            self.crowd_ch = snd.play(loops=-1)
            if self.crowd_ch:
                self.crowd_ch.set_volume(self.volume * 0.35)
        elif not on and self.crowd_ch is not None:
            self.crowd_ch.stop()
            self.crowd_ch = None


SOUND_FOR = {"release": None, "boards": "boards", "post": "post", "goal": "horn", "drop": "stick",
             "offside": "whistle", "icing": "whistle", "freeze": "whistle", "out_of_play": "whistle",
             "penalty": "whistle", "horn": "horn", "save": "stick", "block": "stick", "pickup": "skate",
             "shootout_result": None, "poke_success": "stick"}


def direct(audio, game):
    """Play sounds for this sim step's events."""
    if audio is None or not audio.ok:
        return
    for e in game.events:
        k = e[0]
        if k == "release":
            audio.play("slap" if e[1] in ("slap", "one-timer") else "stick", 1.0 if e[1] != "pass" else 0.6)
        elif k == "check":
            audio.play("check", 1.0 if e[1] == "down" else 0.5)
        elif k == "goal":
            audio.play("horn")
            audio.play("cheer")
        elif k == "penalty_over" or k == "period_end":
            pass
        elif k == "boards":
            audio.play("boards", min(1.0, e[2] / 60.0))
        else:
            name = SOUND_FOR.get(k)
            if name:
                audio.play(name, 0.4 if name == "skate" else 1.0)
        if k == "faceoff_won" and _rng.random() < 0.15:
            audio.play("organ", 0.5)
