"""Visual effects driven by watching the sim (it never changes the sim): snow spray on hard
stops, ice chips off slap shots, a spark on a post, screen shake on big hits, the goal light."""
import math
import random


class Particle:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "life", "color", "size")

    def __init__(self, x, y, z, vx, vy, vz, life, color, size):
        self.x, self.y, self.z, self.vx, self.vy, self.vz = x, y, z, vx, vy, vz
        self.life, self.color, self.size = life, color, size


class FX:
    def __init__(self, seed=3):
        self.rng = random.Random(seed)
        self.parts = []
        self.shake = 0.0
        self.goal_light = {}            # net sign -> ticks left
        self._speed = {}

    def step(self, game):
        """Call once per sim step, after game.step()."""
        rng = self.rng
        for tm in game.teams:
            for s in tm.skaters:
                prev = self._speed.get(id(s), 0.0)
                sp = s.speed
                if prev > 14 and prev - sp > 0.6 and not s.down_ticks:          # digging in: snow spray
                    side = s.facing + math.pi / 2
                    for _ in range(3):
                        k = rng.choice((-1, 1))
                        self.parts.append(Particle(s.x, s.y, 0.3, math.cos(side) * k * rng.uniform(4, 10) + s.vx * 0.3,
                                                   math.sin(side) * k * rng.uniform(4, 10) + s.vy * 0.3, rng.uniform(3, 7),
                                                   rng.randint(16, 30), (245, 250, 255), rng.choice((2, 3))))
                self._speed[id(s)] = sp
        p = game.puck
        for e in game.events:
            if e[0] == "release" and e[1] in ("slap", "one-timer"):
                for _ in range(10):
                    a = rng.uniform(0, 2 * math.pi)
                    self.parts.append(Particle(p.x, p.y, 0.2, math.cos(a) * 8, math.sin(a) * 8, rng.uniform(4, 9),
                                               rng.randint(12, 22), (235, 245, 255), 2))
            elif e[0] == "post":
                for _ in range(12):
                    a = rng.uniform(0, 2 * math.pi)
                    self.parts.append(Particle(p.x, p.y, 2.0, math.cos(a) * 14, math.sin(a) * 14, rng.uniform(2, 8),
                                               rng.randint(8, 14), (255, 220, 120), 2))
            elif e[0] == "check" and e[1] == "down":
                self.shake = max(self.shake, 6.0)
            elif e[0] == "goal":
                self.goal_light[e[1]] = 150
                self.shake = max(self.shake, 3.0)
        dt = 1 / 60
        alive = []
        for q in self.parts:
            q.life -= 1
            if q.life <= 0:
                continue
            q.x += q.vx * dt
            q.y += q.vy * dt
            q.z = max(0.0, q.z + q.vz * dt)
            q.vz -= 30 * dt
            q.vx *= 0.94
            q.vy *= 0.94
            alive.append(q)
        self.parts = alive[-400:]
        self.shake *= 0.85
        if self.shake < 0.3:
            self.shake = 0.0
        for k in list(self.goal_light):
            self.goal_light[k] -= 1
            if self.goal_light[k] <= 0:
                del self.goal_light[k]

    def draw(self, s, arena):
        import pygame
        for sign, left in self.goal_light.items():
            x, y = arena.to_screen(0.0, sign * (arena.rink.goal_line + 6), 9.0)
            on = (left // 8) % 2 == 0
            glow = pygame.Surface((120, 120), pygame.SRCALPHA)
            for r in range(60, 0, -6):
                pygame.draw.circle(glow, (255, 40, 30, 6 if on else 2), (60, 60), r)
            s.blit(glow, (x - 60, y - 60))
            pygame.draw.circle(s, (255, 70, 50) if on else (120, 30, 30), (int(x), int(y)), 8)
        for q in self.parts:
            x, y = arena.to_screen(q.x, q.y, q.z)
            pygame.draw.circle(s, q.color, (int(x), int(y)), q.size)
