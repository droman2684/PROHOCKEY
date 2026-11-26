"""Keyboard + controllers -> an 8-way d-pad, an analog stick and A/B/C/START, per player.

Adapted from the football engine's input.py: same GameController-by-position reading and raw
joystick fallback, plus player slots for 2-player games: P1 uses pad 0 and its keys, P2 pad 1
and its keys (engine/controls.py). In a 1-player game P1 owns every pad.
"""
import math

import pygame

try:
    import pygame._sdl2.controller as sdl_controller
except ImportError:
    sdl_controller = None

from engine.controls import PAD_BUTTONS, Bindings

AXIS_DEADZONE = 0.5
STICK_DEADZONE = 0.5
_BUTTON_IDS = {name: getattr(pygame, f"CONTROLLER_BUTTON_{'DPAD_' + name[2:].upper() if name.startswith('dp') else name.upper()}")
               for name in PAD_BUTTONS}
_BUTTON_NAMES = {v: k for k, v in _BUTTON_IDS.items()}


class Devices:
    """The connected pads, shared by both players' Input objects."""

    def __init__(self):
        pygame.joystick.init()
        if sdl_controller is not None:
            sdl_controller.init()
        self.rescan()

    def rescan(self):
        self.pads = []
        for i in range(pygame.joystick.get_count()):
            if sdl_controller is not None and sdl_controller.is_controller(i):
                self.pads.append(("ctrl", sdl_controller.Controller(i)))
            else:
                self.pads.append(("raw", pygame.joystick.Joystick(i)))
        self.ids = []
        for kind, p in self.pads:
            js = p.as_joystick() if kind == "ctrl" else p
            self.ids.append(js.get_instance_id())


class Input:
    def __init__(self, bindings=None, devices=None, slot=None):
        """slot: which pad this player uses (0, 1), or None for all pads (1-player)."""
        self.bindings = bindings or Bindings.load()
        self.dev = devices or Devices()
        self.slot = slot

    def rescan(self):
        self.dev.rescan()

    def _mine(self):
        pads = self.dev.pads
        return pads if self.slot is None else pads[self.slot:self.slot + 1]

    def _owns(self, instance_id):
        if instance_id is None:
            return False
        if self.slot is None:
            return True
        return self.slot < len(self.dev.ids) and self.dev.ids[self.slot] == instance_id

    def _event_name(self, ev):
        if ev.type == pygame.KEYDOWN:
            return "keyboard", pygame.key.name(ev.key)
        if ev.type == pygame.CONTROLLERBUTTONDOWN and ev.button in _BUTTON_NAMES and self._owns(getattr(ev, "instance_id", None)):
            return "pad", _BUTTON_NAMES[ev.button]
        if ev.type == pygame.JOYBUTTONDOWN and self._owns(getattr(ev, "instance_id", None)):
            if any(k == "raw" for k, _ in self._mine()):
                return "pad", f"button{ev.button}"
        return None

    def handle(self, ev):
        """Actions pressed by this event (a set, usually empty or one)."""
        if ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED,
                       pygame.CONTROLLERDEVICEADDED, pygame.CONTROLLERDEVICEREMOVED):
            self.rescan()
            return set()
        hit = self._event_name(ev)
        if hit is None:
            return set()
        action = self.bindings.action_for(*hit)
        return {action} if action else set()

    def _held(self, action):
        k = pygame.key.get_pressed()
        for name in self.bindings.keys(action):
            try:
                if k[pygame.key.key_code(name)]:
                    return True
            except (ValueError, IndexError):
                continue
        for kind, p in self._mine():
            if kind == "ctrl":
                if any(n in _BUTTON_IDS and p.get_button(_BUTTON_IDS[n]) for n in self.bindings.buttons(action)):
                    return True
            else:
                for n in self.bindings.buttons(action):
                    if n.startswith("button") and n[6:].isdigit() and int(n[6:]) < p.get_numbuttons() and p.get_button(int(n[6:])):
                        return True
        return False

    def held_buttons(self):
        return {a for a in ("a", "b", "c") if self._held(a)}

    def stick(self):
        best = None
        for kind, c in self._mine():
            if kind != "ctrl":
                continue
            ax = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
            ay = c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
            m = math.hypot(ax, ay)
            if m > STICK_DEADZONE and (best is None or m > best[0]):
                best = (m, ax / m, ay / m)
        return None if best is None else (best[1], best[2])

    def dpad(self):
        dx = self._held("right") - self._held("left")
        dy = self._held("down") - self._held("up")
        for kind, p in self._mine():
            if kind == "ctrl":
                ax = p.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767
                ay = p.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
            else:
                if p.get_numhats():
                    hx, hy = p.get_hat(0)
                    dx, dy = dx or hx, dy or -hy
                ax = p.get_axis(0) if p.get_numaxes() >= 2 else 0.0
                ay = p.get_axis(1) if p.get_numaxes() >= 2 else 0.0
            if abs(ax) > AXIS_DEADZONE:
                dx = dx or (1 if ax > 0 else -1)
            if abs(ay) > AXIS_DEADZONE:
                dy = dy or (1 if ay > 0 else -1)
        return (max(-1, min(1, dx)), max(-1, min(1, dy)))
