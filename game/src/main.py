"""Front Page Sports Hockey Pro.

Run:     .venv/Scripts/python game/src/main.py                 title -> menus -> exhibition
         ... main.py --quick                                    straight into a game with the saved options
         ... main.py --quick --mode 2v2 | --cpu | --period 120  quick-start variants
         ... main.py --mode drill                               the M1 skate-and-shoot drill
         ... main.py --shots DIR                                scripted screenshots (no window)
         ... main.py --smoke N                                  run the whole app headless for N frames (soak)
In game: ESC/START pause menu (resume, replay, controls, quit), F12 screenshot.
"""
import argparse
import os
import random
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))

from version import VERSION  # noqa: E402
from engine import options as opt  # noqa: E402
from engine.camera import Camera  # noqa: E402
from engine.interp import FrameClock, Interpolator  # noqa: E402
from hockey.drill import SkateShootDrill, stick_from_dpad  # noqa: E402
from hockey.game import FINAL, GOAL, Game  # noqa: E402
from hockey.tuning import Tuning  # noqa: E402


def fr_load(mode):
    from hockey import franchise as fr
    return fr.load(mode)


def _center_team(g):
    """Center ice shows the home team's logo (theirs if supplied, else our crest), except in our
    own league without a supplied logo, where it's the league emblem."""
    from hockey import league as lg
    from render import logos
    home = g.teams[0].data
    ours = {t["id"] for t in lg.load(which="fphl")["teams"]}
    if logos.has_user_logo(home) or home["id"] not in ours:
        return home
    return None


def make_game(t, kw, seed):
    from render.arena import H, SCALE
    g = Game(t, seed=seed, n=kw.pop("n", 5), **kw)
    g.camera = Camera(H / 2 / SCALE, t.rink.half_length, margin_ft=8)
    g.camera.snap(g.puck)
    return g


class App:
    def __init__(self, args):
        import pygame
        from engine.audio import Audio
        from engine.controls import Bindings
        from engine.input import Devices, Input
        from render.screens import Fonts, ListMenu, Title
        from hockey import league as lg
        self.pg = pygame
        self.args = args
        pygame.init()
        from render.arena import H, W
        # SCALED: the 768x672 game scales to any window size or full screen, letterboxed
        headless = args.smoke or os.environ.get("SDL_VIDEODRIVER") == "dummy"
        flags = 0 if headless else pygame.SCALED | pygame.RESIZABLE
        self.screen = pygame.display.set_mode((W, H), flags)
        pygame.display.set_caption(f"Front Page Sports Hockey Pro {VERSION}")
        import paths
        icon = paths.ASSETS / "icon.png"
        if icon.exists():
            pygame.display.set_icon(pygame.image.load(str(icon)))
        self.t = Tuning.load()
        self.opts = opt.load()
        self.league = lg.load(which=self.opts["league"])
        lg.fit_teams(self.opts, self.league)
        from render import logos
        logos.ensure_folder([lg.load(which=k) for k in lg.LEAGUES])
        if args.cpu:
            self.opts["players"] = 3
        if args.period:
            self.opts["period"] = next((i for i, p in enumerate(opt.PERIODS) if p[1] == args.period), self.opts["period"])
        self.fonts = Fonts()
        self.audio = Audio(enabled=self.opts["sound"] and not args.smoke, volume=self.opts["volume"] / 10)
        if self.opts["fullscreen"] and not headless:
            pygame.display.toggle_fullscreen()
        self.devices = Devices()
        self.menu_in = Input(Bindings.load(), self.devices, None)
        self.title = Title(self.fonts)
        self.main_menu = ListMenu(self.fonts, "MAIN MENU", ["EXHIBITION", "SEASON", "FRANCHISE", "OPTIONS", "CONTROLS", "QUIT"],
                                  ["setup", "season", "franchise", "options", "controls", "quit"])
        self.league_ctx = None
        self.pause = ListMenu(self.fonts, "PAUSED", ["RESUME", "INSTANT REPLAY", "CONTROLS", "QUIT TO MENU"],
                              ["resume", "replay", "controls", "quit_game", "resume"])
        self.state = "title"
        self.after_controls = "menu"
        self.game = None
        self.frames = 0
        self.shot_n = 0
        self.visited = set()
        if args.quick or args.cpu or args.smoke:
            self.start_game(n=2 if args.mode == "2v2" else 5)

    # ----- game lifecycle ---------------------------------------------------------------------------
    def start_game(self, n=5, league=None):
        from engine.controls import DEFAULTS_P1_SPLIT, DEFAULTS_P2, Bindings
        from engine.input import Input
        from render.arena import Arena
        from render.broadcast import Broadcast
        from render.fx import FX
        from render.replay import Replay
        opt.save(self.opts)
        kw = opt.game_kwargs(self.opts)
        kw["n"] = n
        kw["league"] = self.league
        self.league_ctx = league
        if league is not None:
            from hockey import franchise as fr
            st, h, a = league
            s = st["settings"]
            playoff = st["phase"] == "playoffs"
            rules = dict(kw["rules"], **s.get("rules", {}))
            if playoff:
                rules["overtime"] = "shootout"          # a playoff game can't end tied
            kw.update(teams=(fr.game_team(st, h), fr.game_team(st, a)), human=0 if st["user"] == h else 1,
                      human2=None, period_seconds=s["period_seconds"], difficulty=s["difficulty"], rules=rules)
        if self.args.smoke:
            kw.update(human=None, human2=None, period_seconds=40)
        self.game = make_game(self.t, kw, seed=self.args.seed if self.args.seed is not None else random.randrange(1 << 30))
        g = self.game
        if g.human2 is not None:
            self.p1 = Input(Bindings(base=DEFAULTS_P1_SPLIT), self.devices, 0)
            self.p2 = Input(Bindings(base=DEFAULTS_P2), self.devices, 1)
        else:
            self.p1, self.p2 = Input(Bindings.load(), self.devices, None), None
        self.arena = Arena(g.rink, crowd_colors=(g.teams[0].color, g.teams[1].color), center=_center_team(g))
        self.arena.markers = self.opts["team_markers"]
        self.fx, self.hud, self.replay = FX(), Broadcast(large=self.opts["large_text"]), Replay()
        self.speed = opt.SPEEDS[self.opts["game_speed"]][1]
        self.clock, self.interp = FrameClock(self.t.sim.fps, max_steps=3), Interpolator(snap_px=15.0)
        self.pressed = {0: set(), 1: set()}
        self.replay_at = None
        self.final_frames = 0
        self.state = "game"
        self.audio.ambience(True)

    def end_game(self):
        from render.screens import PostGame
        self.post = PostGame(self.fonts, self.game)
        self.audio.ambience(False)
        self.state = "post"

    # ----- the loop ------------------------------------------------------------------------------------
    def run(self):
        pg = self.pg
        timer = pg.time.Clock()
        while True:
            self.frames += 1
            if self.args.smoke and self.frames > self.args.smoke:
                print("smoke ok", self.frames - 1, "frames, state", self.state,
                      [(tm.abbr, tm.score, tm.shots) for tm in self.game.teams] if self.game else "")
                pg.quit()
                return
            elapsed = timer.tick(120) / 1000.0 if not self.args.smoke else 1 / 60
            acts = set()
            for ev in pg.event.get():
                if ev.type == pg.QUIT:
                    pg.quit()
                    return
                if ev.type == pg.KEYDOWN and ev.key == pg.K_F12:
                    self.shot_n += 1
                    pg.image.save(self.screen, f"hockey_shot_{self.shot_n:03d}.png")
                if ev.type == pg.KEYDOWN and ev.key == pg.K_ESCAPE:
                    acts.add("back")
                if ev.type == pg.KEYDOWN and ev.key == pg.K_F11 and not self.args.smoke:
                    pg.display.toggle_fullscreen()
                    self.opts["fullscreen"] = not self.opts["fullscreen"]
                    opt.save(self.opts)
                if self.state == "remap" and ev.type == pg.KEYDOWN and ev.key != pg.K_ESCAPE:
                    self.remap.key(pg.key.name(ev.key))
                    continue
                if self.state == "game":
                    self.pressed[0] |= self.p1.handle(ev)
                    if self.p2:
                        self.pressed[1] |= self.p2.handle(ev)
                else:
                    acts |= self.menu_in.handle(ev)
            if self.args.smoke:
                acts |= self._smoke_input()
            if self.state == "game" and ("back" in acts or "start" in self.pressed[0] or "start" in self.pressed[1]):
                if self.game.phase == FINAL:
                    self.end_game()
                else:
                    self.state = "pause"
                    self.pause.i = 0
                self.pressed = {0: set(), 1: set()}
                acts = set()
            self.visited.add(self.state)
            if not self._frame(acts, elapsed):
                pg.quit()
                return
            pg.display.flip()

    def _smoke_input(self):
        """Headless soak: drive the menus and pause screens a little while the CPU plays."""
        f = self.frames
        if self.state == "game" and f % 2400 == 1200:
            return {"back"}
        if self.state == "pause":
            return {"down"} if f % 2400 == 1230 else {"a"} if f % 2400 == 1260 else set()
        if self.state == "post" and f % 300 == 0:
            return {"right"} if f % 900 else {"a"}
        if self.state in ("menu", "title"):
            if self.state == "menu":
                self.start_game()
            return {"start"}
        return set()

    def _frame(self, acts, elapsed):
        s = self.screen
        st = self.state
        if st == "title":
            if self.title.handle(acts) == "menu":
                self.state = "menu"
            self.title.draw(s)
        elif st == "menu":
            ev = self.main_menu.handle(acts)
            if ev == "setup":
                from render.screens import Setup
                self.setup = Setup(self.fonts, self.opts, self.league)
                self.state = "setup"
            elif ev == "controls":
                from render.screens import Controls
                self.controls, self.after_controls, self.state = Controls(self.fonts), "menu", "controls"
            elif ev in ("season", "franchise"):
                self._league_menu(ev)
            elif ev == "options":
                from render.screens import OptionsScreen
                self.options_scr, self.state = OptionsScreen(self.fonts, self.opts), "options"
            elif ev == "quit":
                return False
            elif "back" in acts:
                self.state = "title"
            self.main_menu.draw(s)
        elif st == "setup":
            ev = self.setup.handle(acts)
            self.league = self.setup.league                 # the setup can switch leagues
            if ev == "start":
                self.start_game()
            elif ev == "menu":
                opt.save(self.opts)
                self.state = "menu"
            else:
                self.setup.draw(s)
        elif st == "controls":
            if self.controls.handle(acts) == "back":
                self.state = self.after_controls
            self.controls.draw(s)
        elif st == "game":
            self._game_frame(elapsed)
        elif st == "pause":
            ev = self.pause.handle(acts)
            self._draw_game(replay_frame=None)
            self.pause.draw(s, overlay=True)
            if ev == "resume":
                self.state = "game"
                self.clock.reset()
            elif ev == "replay":
                self.replay.start()
                self.state = "game"
                self.clock.reset()
            elif ev == "controls":
                from render.screens import Controls
                self.controls, self.after_controls, self.state = Controls(self.fonts), "pause", "controls"
            elif ev == "quit_game":
                self.audio.ambience(False)
                self.state = "league" if self.league_ctx else "menu"
                self.league_ctx = None
        elif st == "post":
            if self.post.handle(acts) == "menu":
                if self.league_ctx:
                    from hockey import franchise as fr
                    fr.finish_user_day(self.league_ui.st, self.game)
                    self.league_ctx = None
                    self.league_ui.back_from_game()
                    self.state = "league"
                else:
                    self.state = "menu"
            self.post.draw(s)
        elif st == "options":
            ev = self.options_scr.handle(acts)
            if ev == "back":
                opt.save(self.opts)
                self.audio.volume = self.opts["volume"] / 10
                for snd in self.audio.sounds.values():
                    snd.set_volume(self.audio.volume)
                self.state = "menu"
            elif ev == "remap":
                from render.screens import RemapScreen
                self.remap, self.state = RemapScreen(self.fonts, self.menu_in.bindings), "remap"
            elif ev == "reset_controls":
                self.menu_in.bindings.reset()
                self.menu_in.bindings.save()
            self.options_scr.draw(s)
        elif st == "remap":
            if self.remap.handle(acts) == "back":
                self.state = "options"
            self.remap.draw(s)
        elif st == "league_menu":
            ev = self.lmenu.handle(acts)
            if ev == "continue":
                self._open_league(fr_load(self.lmode))
            elif ev == "new":
                from render.league_ui import NewLeague
                self.newleague, self.state = NewLeague(self.fonts, self.lmode, self.league, self.opts), "new_league"
            elif ev == "title" or "back" in acts:
                self.state = "menu"
            self.lmenu.draw(s)
        elif st == "new_league":
            ev = self.newleague.handle(acts)
            if ev == "create":
                from hockey import franchise as fr
                k = opt.game_kwargs(self.opts)
                settings = dict(self.newleague.settings(), period_seconds=k["period_seconds"],
                                difficulty=k["difficulty"], rules=k["rules"])
                self.league = self.newleague.league
                st_ = fr.new_state(self.lmode, self.newleague.team_id(), settings, seed=random.randrange(1 << 30),
                                   league=self.league)
                fr.save(st_)
                self._open_league(st_)
            elif ev == "back":
                self.state = "menu"
            else:
                self.newleague.draw(s)
        elif st == "league":
            ev = self.league_ui.handle(acts)
            if ev == "exit":
                self.state = "menu"
            elif isinstance(ev, tuple) and ev[0] == "play":
                self.start_game(5, league=(self.league_ui.st, ev[1], ev[2]))
                return True
            self.league_ui.draw(s)
        return True

    def _league_menu(self, mode):
        from hockey import franchise as fr
        from render.screens import ListMenu
        self.lmode = mode
        if fr.exists(mode):
            self.lmenu = ListMenu(self.fonts, mode.upper(), [f"CONTINUE {mode.upper()}", f"NEW {mode.upper()}", "BACK"],
                                  ["continue", "new", "title"])
            self.state = "league_menu"
        else:
            from render.league_ui import NewLeague
            self.newleague, self.state = NewLeague(self.fonts, mode, self.league, self.opts), "new_league"

    def _open_league(self, st_):
        from render.league_ui import LeagueUI
        self.league_ui = LeagueUI(self.fonts, st_)
        self.state = "league"

    def _input(self, inp):
        if inp is None:
            return None, frozenset()
        stick = inp.stick()
        stick = (stick[0], -stick[1]) if stick else stick_from_dpad(*inp.dpad())
        return stick, inp.held_buttons()

    def _game_frame(self, elapsed):
        g = self.game
        if self.replay.playing:
            if self.pressed[0] & {"a", "b", "c"}:
                self.replay.stop()
            self.pressed = {0: set(), 1: set()}
            fr = self.replay.frame()
            if fr is not None:
                self._draw_game(replay_frame=fr)
                return
            self.clock.reset()
            self.interp.clear()
        s1, h1 = self._input(self.p1)
        s2, h2 = self._input(self.p2)
        if self.args.smoke:
            s1, h1 = None, frozenset()
        steps = self.clock.advance(elapsed * self.speed)
        for i in range(steps):
            if i == steps - 1:
                self.interp.capture([g])
            p1 = self.pressed[0] if i == 0 else set()
            p2 = self.pressed[1] if i == 0 else set()
            g.step(s1, set(h1) | p1, p1, p2=(s2, set(h2) | p2, p2))
            g.camera.update(g.puck)
            self.fx.step(g)
            from engine.audio import direct
            direct(self.audio, g)
            self.replay.record(g)
            if any(e[0] == "goal" for e in g.events) and self.opts["replays"]:
                self.replay_at = g.frame + 75
            if self.replay_at is not None and g.frame >= self.replay_at and g.phase == GOAL:
                self.replay_at = None
                self.replay.start(seconds=4.5)
                break
        if steps:
            self.pressed = {0: set(), 1: set()}
        if g.phase == FINAL:
            self.final_frames += 1
            if self.final_frames > 300:
                self.end_game()
                return
        self.interp.apply([g], self.clock.alpha)
        self._draw_game(None)
        self.interp.restore()

    def _draw_game(self, replay_frame=None):
        if replay_frame is not None:
            self.arena.draw(self.screen, replay_frame, None, None)
            self.hud.draw(self.screen, self.game, self.arena, replay=True)
        else:
            self.arena.draw(self.screen, self.game, self.fx, self.hud)


# ----- drill (M1) and screenshot modes ----------------------------------------------------------------------
def run_drill(seed):
    import pygame
    from engine.input import Input
    from render.rink_view import H, W, RinkView, SCALE, VIEW_H
    pygame.init()
    screen = pygame.display.set_mode((W * 3, H * 3))
    pygame.display.set_caption(f"Front Page Sports Hockey Pro {VERSION} - M1 drill")
    canvas = pygame.Surface((W, H))
    t = Tuning.load()
    d = SkateShootDrill(t, seed=seed)
    d.camera = Camera(VIEW_H / 2 / SCALE, t.rink.half_length)
    view, inp = RinkView(d.rink), Input()
    clock, interp, timer, pressed = FrameClock(60), Interpolator(15.0), pygame.time.Clock(), set()
    while True:
        elapsed = timer.tick(120) / 1000
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            pressed |= {a for a in inp.handle(ev) if a in ("a", "b", "c")}
        st = inp.stick()
        st = (st[0], -st[1]) if st else stick_from_dpad(*inp.dpad())
        held = inp.held_buttons()
        steps = clock.advance(elapsed)
        for i in range(steps):
            if i == steps - 1:
                interp.capture([d])
            first = pressed if i == 0 else set()
            d.step(st, held | first, first)
            d.camera.update(d.puck)
        if steps:
            pressed = set()
        interp.apply([d], clock.alpha)
        view.draw(canvas, d)
        interp.restore()
        pygame.transform.scale(canvas, screen.get_size(), screen)
        pygame.display.flip()


def run_shots(out_dir, seed, mode):
    """Scripted screenshots of a CPU game (arena renderer) plus the menus and the postgame."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame
    from render.arena import Arena, H, W
    from render.broadcast import Broadcast
    from render.fx import FX
    from render.screens import Controls, Fonts, PostGame, Setup, Title
    from hockey import league as lg
    pygame.init()
    pygame.display.set_mode((W, H))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    t = Tuning.load()
    s = pygame.Surface((W, H))
    fonts = Fonts()
    Title(fonts).draw(s)
    pygame.image.save(s, str(out / "00_title.png"))
    Setup(fonts, opt.load(), lg.load()).draw(s)
    pygame.image.save(s, str(out / "01_setup.png"))
    Controls(fonts).draw(s)
    pygame.image.save(s, str(out / "02_controls.png"))
    g = make_game(t, {"n": 2 if mode == "2v2" else 5, "human": None, "period_seconds": 120}, seed or 4)
    g.human = 0
    g.ctrl[0] = g.teams[0].skaters[0]
    arena, fx, hud = Arena(g.rink, (g.teams[0].color, g.teams[1].color)), FX(), Broadcast()
    n, saved = 0, 0
    while g.phase != FINAL and n < 60 * 60 * 30:
        hum, g.human = g.human, None
        g.step()
        g.human = hum
        if g.ctrl.get(0) not in g.teams[0].skaters and g.teams[0].skaters:
            g.ctrl[0] = g.teams[0].skaters[0]
        g.camera.update(g.puck)
        fx.step(g)
        n += 1
        kinds = {e[0] for e in g.events}
        if saved < 12 and (n in (40, 700) or (kinds & {"goal", "penalty", "offside", "icing"} and n % 2 == 0)):
            for _ in range(25 if "goal" in kinds else 0):
                hum, g.human = g.human, None
                g.step()
                g.human = hum
                fx.step(g)
            arena.draw(s, g, fx, hud)
            label = next(iter(kinds & {"goal", "penalty", "offside", "icing"}), "play")
            pygame.image.save(s, str(out / f"g{n:06d}_{label}.png"))
            saved += 1
    arena.draw(s, g, fx, hud)
    pygame.image.save(s, str(out / "g_final.png"))
    pg = PostGame(fonts, g)
    for page in range(3):
        pg.page = page
        pg.draw(s)
        pygame.image.save(s, str(out / f"post_{page}.png"))
    print("final", [(tm.abbr, tm.score, tm.shots) for tm in g.teams], g.goals_log[-3:], "->", out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["5v5", "2v2", "drill"], default="5v5")
    ap.add_argument("--quick", action="store_true", help="skip the menus, use the saved options")
    ap.add_argument("--cpu", action="store_true", help="computer vs computer")
    ap.add_argument("--period", type=int, default=None, help="game-clock seconds per period (120/300/600/1200)")
    ap.add_argument("--shots", help="write scripted screenshots to this folder and exit")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--smoke", type=int, default=0, help="run the app headless for N frames and exit")
    a = ap.parse_args()
    if a.shots:
        run_shots(a.shots, a.seed, a.mode)
    elif a.mode == "drill":
        run_drill(a.seed or 1)
    else:
        if a.smoke:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        App(a).run()
