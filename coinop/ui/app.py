"""COIN·OP app: display setup, the screen stack, action routing, idle timer,
toasts and the main loop."""

from __future__ import annotations

import logging
import os
import sys
import time

import pygame

from coinop.ui import theme
from coinop.ui.toast import Toast

log = logging.getLogger("coinop")

IDLE_MS = 180 * 1000
FAST_FPS = 60
IDLE_FPS = 15
TITLE = "COIN·OP"


class App(object):
    """Owns the screen stack. Built without a loop by the screenshots tool."""

    def __init__(self, library, launcher, input_mapper, time_fn=None):
        self.library = library
        self.launcher = launcher
        self.input = input_mapper
        self.time_fn = time_fn or time.localtime
        self.stack = []
        self.toast = Toast()
        self.idle_ms = 0.0
        self.dirty = True
        self._refresh_queued = False
        self._suppress_repeat = False
        self._last_clock = ""
        self._last_count = -1
        self._prewarm = None  # first-view jobs for the other tabs; None = not built yet
        from coinop.ui.home import HomeScreen
        self.push(HomeScreen(self))

    # --- helpers used by screens --------------------------------------------

    def clock_text(self) -> str:
        return theme.clock_text(self.time_fn())

    def controller_count(self) -> int:
        try:
            return int(self.input.controller_count())
        except Exception:  # noqa: BLE001
            return 0

    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, screen) -> None:
        self.stack.append(screen)
        self.dirty = True

    def pop(self, refresh: bool = True) -> None:
        if len(self.stack) <= 1:
            return
        self.stack.pop()
        top = self.top()
        top.on_enter()
        if refresh:
            self.request_refresh()
        self.dirty = True

    def replace(self, screen) -> None:
        if self.stack:
            self.stack.pop()
        self.push(screen)

    def goto_section(self, index: int) -> None:
        top = self.top()
        if top is not None and getattr(top, "section", -1) == index:
            return
        if index == 1:
            from coinop.ui.players import PlayersScreen
            self.replace(PlayersScreen(self))
        elif index == 2:
            from coinop.ui.all_games import AllGamesScreen
            self.replace(AllGamesScreen(self))
        else:
            from coinop.ui.home import HomeScreen
            self.replace(HomeScreen(self))

    def open_detail(self, game) -> None:
        if game is None:
            return
        from coinop.ui.detail import DetailScreen
        self.push(DetailScreen(self, game))

    def open_system_menu(self) -> None:
        from coinop.ui.system_menu import SystemMenu
        if isinstance(self.top(), SystemMenu):
            return
        self.push(SystemMenu(self))

    def open_attract(self) -> None:
        from coinop.ui.attract import AttractScreen
        if isinstance(self.top(), AttractScreen):
            return
        self.push(AttractScreen(self))

    def request_refresh(self) -> None:
        """Coalesced: every screen on the stack refreshes before the next draw."""
        self._refresh_queued = True
        self.dirty = True

    def flush_refresh(self) -> None:
        if not self._refresh_queued:
            return
        self._refresh_queued = False
        for s in list(self.stack):
            s.refresh()
        self.dirty = True

    def show_toast(self, message: str) -> None:
        self.toast.show(message)
        self.dirty = True

    def launch(self, game) -> None:
        if game is None:
            return
        command = self.launcher.launch(game)
        if self.launcher.exit_code is not None:
            return
        if not self.launcher.in_loop():
            if command:
                self.show_toast("Dev mode: would run " + command)
            else:
                self.show_toast("No emulator command for %s" % game.system)
            # launch() recorded a play, so rows and counts changed.
            self.request_refresh()
        elif not command:
            self.show_toast("No emulator command for %s" % game.system)

    def quit_to_emulationstation(self) -> None:
        self.launcher.quit_to_emulationstation()
        if self.launcher.exit_code is None and not self.launcher.in_loop():
            self.show_toast("Dev mode: would quit to EmulationStation")

    def reload_library(self) -> None:
        from coinop.ui import tile
        try:
            self.library.reload()
        except Exception:  # noqa: BLE001 - keep the menu alive
            log.exception("library reload failed")
            self.show_toast("Reload failed, see the log")
        tile.clear()
        self._prewarm = None
        self.request_refresh()
        n = len(self.library.all_games())
        self.show_toast("Library reloaded: %d game%s" % (n, "" if n == 1 else "s"))

    # --- routing -------------------------------------------------------------

    def dispatch(self, action: str, repeat: bool = False) -> None:
        """Route one action to the top screen (idle reset, attract, SELECT)."""
        from coinop.ui.attract import AttractScreen
        from coinop.ui.system_menu import SystemMenu
        if repeat and self._suppress_repeat:
            return
        if not repeat:
            self._suppress_repeat = False
        self.idle_ms = 0.0
        self.dirty = True
        top = self.top()
        if top is None:
            return
        if isinstance(top, AttractScreen):
            # Any input wakes up; the action is consumed, and a held
            # direction must not keep scrolling the screen underneath.
            self.pop(refresh=False)
            self._suppress_repeat = True
            return
        if action == "select" and not isinstance(top, SystemMenu):
            self.open_system_menu()
            return
        top.on_action(action)

    def update(self, dt_ms: float) -> bool:
        """Advance timers and animations; True if anything is animating."""
        self.flush_refresh()
        busy = False
        self.idle_ms += dt_ms
        if self.idle_ms >= IDLE_MS:
            self.idle_ms = 0.0
            self.open_attract()
        t0 = time.perf_counter()
        for s in self._visible_screens():
            if s.update(dt_ms):
                busy = True
        # On an otherwise idle frame, render one tile another tab will need
        # (decode + smoothscale is ~30-75 ms on a Pi 3; doing it at switch
        # time made Q/E lag). Skipped if the screen just did its own warming.
        if not busy and time.perf_counter() - t0 < 0.005 and self._prewarm_step():
            busy = True
        if self.toast.update(dt_ms):
            busy = True
        if self.toast.animating():
            busy = True
        clock = self.clock_text()
        count = self.controller_count()
        if clock != self._last_clock or count != self._last_count:
            self._last_clock = clock
            self._last_count = count
            self.dirty = True
        if busy:
            self.dirty = True
        return busy

    def _prewarm_step(self) -> bool:
        """Run prewarm jobs for the other tabs until one does real work. True
        if one did (keep frames coming), False once everything is cached."""
        if self._prewarm is None:
            self._prewarm = self._build_prewarm()
        while self._prewarm:
            job = self._prewarm.pop(0)
            try:
                if job():
                    return True
            except Exception:  # noqa: BLE001 - warming is optional
                log.exception("prewarm job failed")
        return False

    def _build_prewarm(self) -> list:
        from coinop.ui.all_games import AllGamesScreen
        from coinop.ui.home import HomeScreen
        from coinop.ui.players import PlayersScreen
        top = self.top()
        out = []
        for cls in (AllGamesScreen, PlayersScreen, HomeScreen):
            if top is not None and getattr(top, "section", -1) == cls.section:
                continue
            try:
                out.extend(cls(self).first_view_jobs())
            except Exception:  # noqa: BLE001 - warming is optional
                log.exception("prewarm %s failed", cls.__name__)
        return out

    def _visible_screens(self) -> list:
        i = len(self.stack) - 1
        while i > 0 and getattr(self.stack[i], "overlay", False):
            i -= 1
        return self.stack[max(0, i):]

    def draw(self, surface) -> None:
        self.flush_refresh()
        for s in self._visible_screens():
            s.draw(surface)
        self.toast.draw(surface)
        self.dirty = False


# --- display -------------------------------------------------------------------

def _drivers_to_try() -> list:
    if os.environ.get("SDL_VIDEODRIVER"):
        return [os.environ["SDL_VIDEODRIVER"]]
    if sys.platform.startswith("linux"):
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            # A desktop session: kmsdrm/rpi cannot take the display anyway.
            return [None]
        return ["kmsdrm", "rpi", None]
    return [None]


def open_display(fullscreen: bool):
    """Init the video subsystem with the first driver that works and open the
    1280x720 surface. Returns (surface, driver_name)."""
    errors = []
    for drv in _drivers_to_try():
        if drv is None:
            os.environ.pop("SDL_VIDEODRIVER", None)
        else:
            os.environ["SDL_VIDEODRIVER"] = drv
        try:
            pygame.display.init()
            surface = _set_mode(fullscreen)
            name = pygame.display.get_driver()
            log.info("video driver: %s (%s)", name, "fullscreen" if fullscreen else "window")
            return surface, name
        except pygame.error as exc:
            errors.append("%s: %s" % (drv or "default", exc))
            log.info("video driver %s failed: %s", drv or "default", exc)
            pygame.display.quit()
    raise RuntimeError("no usable video driver (%s)" % "; ".join(errors))


def _set_mode(fullscreen: bool):
    size = theme.SCREEN_SIZE
    if fullscreen:
        try:
            surface = pygame.display.set_mode(size, pygame.SCALED | pygame.FULLSCREEN)
        except pygame.error as exc:
            log.info("SCALED|FULLSCREEN failed (%s), trying FULLSCREEN", exc)
            surface = pygame.display.set_mode(size, pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
    else:
        surface = pygame.display.set_mode(size)
        pygame.display.set_caption(TITLE)
    return surface


def build(argv: list):
    """Library, Launcher and InputMapper as the contract describes."""
    from coinop.input import InputMapper
    from coinop.launcher import Launcher
    from coinop.library.loader import Library, resolve_home

    home, override = resolve_home(list(argv), dict(os.environ))
    library = Library(home, override)
    launcher = Launcher(library)
    mapper = InputMapper(library.home)
    return library, launcher, mapper


def run(argv) -> int:
    argv = list(argv or [])
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    windowed = "--windowed" in argv
    show_fps = "--fps" in argv

    library, launcher, mapper = build(argv)
    log.info("library: %d games from %s", len(library.all_games()), library.home)

    fullscreen = launcher.in_loop() and not windowed
    pygame.init()   # joystick subsystem too; InputMapper opens devices on JOYDEVICEADDED
    surface, _driver = open_display(fullscreen)
    if not pygame.font.get_init():
        pygame.font.init()

    app = App(library, launcher, mapper)
    return main_loop(app, surface, show_fps)


def main_loop(app: App, surface, show_fps: bool = False) -> int:
    clock = pygame.time.Clock()
    fast = True
    frames = 0
    fps_t = time.time()
    while True:
        dt = clock.tick(FAST_FPS if fast else IDLE_FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return 0
            for action in app.input.handle_event(event) or []:
                app.dispatch(action)
            if event.type in (pygame.VIDEOEXPOSE, getattr(pygame, "WINDOWEXPOSED", -1)):
                app.dirty = True
            if app.launcher.exit_code is not None:
                break
        if app.launcher.exit_code is None:
            for action in app.input.update(pygame.time.get_ticks()) or []:
                app.dispatch(action, repeat=True)
        if app.launcher.exit_code is not None:
            code = app.launcher.exit_code
            log.info("exiting with %s", code)
            pygame.quit()
            return code

        busy = app.update(dt)
        holding = False
        try:
            holding = bool(app.input.holding())
        except Exception:  # noqa: BLE001
            holding = False
        if app.dirty:
            app.draw(surface)
            pygame.display.flip()
            frames += 1
        fast = busy or holding or app.dirty

        if show_fps:
            now = time.time()
            if now - fps_t >= 2.0:
                print("fps %.1f (drawn %.1f/s)" % (clock.get_fps(), frames / (now - fps_t)), flush=True)
                frames = 0
                fps_t = now
