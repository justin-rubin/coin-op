"""Render every COIN·OP screen to PNG without a display, and a headless smoke test.

    SDL_VIDEODRIVER=dummy python3 -m coinop.tools.screenshots out/ --coinop-home=fixtures/home
    SDL_VIDEODRIVER=dummy python3 -m coinop.tools.screenshots --smoke --coinop-home=fixtures/home

Stats persistence is disabled (fixtures stay clean), the clock is frozen at
7:01 PM and the attract shuffle is seeded so images are reproducible.
"""

from __future__ import annotations

import logging
import os
import random
import sys
import tempfile
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from coinop.ui import theme  # noqa: E402

FROZEN = time.struct_time((2026, 11, 22, 19, 1, 0, 6, 326, 0))


class _FakeInput(object):
    """Wraps the real InputMapper to pretend a number of controllers."""

    def __init__(self, real, count: int):
        self.real = real
        self.count = count

    def controller_count(self) -> int:
        return self.count

    def __getattr__(self, name):
        return getattr(self.real, name)


def build_app(argv: list, controllers: int = 2):
    from coinop.input import InputMapper
    from coinop.launcher import Launcher
    from coinop.library.loader import Library, resolve_home
    from coinop.ui.app import App

    random.seed(7)
    home, _override = resolve_home(list(argv), dict(os.environ))
    library = Library(home, True, stats_path="")
    env = dict(os.environ)
    env.pop("COINOP_LOOP", None)   # always dev mode here
    launcher = Launcher(library, env)
    mapper = _FakeInput(InputMapper(library.home), controllers)
    return App(library, launcher, mapper, time_fn=lambda: FROZEN)


def _settle(app, ms: float = 2000.0) -> None:
    """Run updates until animations finish (no idle timeout)."""
    t = 0.0
    while t < ms:
        app.idle_ms = 0.0
        app.update(16.0)
        t += 16.0


def _save(app, surface, out_dir: str, name: str) -> str:
    app.draw(surface)
    path = os.path.join(out_dir, name)
    pygame.image.save(surface, path)
    print("wrote", path)
    return path


def screenshots(out_dir: str, argv: list) -> int:
    os.makedirs(out_dir, exist_ok=True)
    pygame.display.init()
    pygame.font.init()
    surface = pygame.display.set_mode(theme.SCREEN_SIZE)

    app = build_app(argv, controllers=2)
    _settle(app)
    _save(app, surface, out_dir, "home.png")

    app.dispatch("down")
    app.dispatch("down")
    app.dispatch("right")
    _settle(app)
    _save(app, surface, out_dir, "home_row2.png")

    # Players with 4 controllers (auto count), focus in the grid.
    app4 = build_app(argv, controllers=4)
    app4.dispatch("next")
    _settle(app4)
    app4.dispatch("down")
    app4.dispatch("right")
    _settle(app4)
    _save(app4, surface, out_dir, "players_4p.png")

    # Players with 2 controllers, focus on the cards.
    app.goto_section(1)
    _settle(app)
    _save(app, surface, out_dir, "players_2p.png")

    # All games, two rows down.
    app.goto_section(2)
    app.dispatch("down")
    app.dispatch("down")
    _settle(app)
    _save(app, surface, out_dir, "all_games.png")

    app2 = build_app(argv, controllers=2)
    app2.dispatch("details")
    _settle(app2)
    _save(app2, surface, out_dir, "detail.png")

    app2.dispatch("back")
    app2.open_attract()
    _settle(app2, 500)
    _save(app2, surface, out_dir, "attract.png")
    app2.dispatch("accept")   # wake up

    app2.dispatch("select")
    app2.dispatch("down")
    _settle(app2, 100)
    _save(app2, surface, out_dir, "system_menu.png")
    app2.dispatch("back")

    app2.dispatch("accept")   # dev-mode launch → toast
    _settle(app2, 100)
    _save(app2, surface, out_dir, "toast.png")

    # Extra: scraped-art code path with a generated image.
    tmp = _make_test_image()
    try:
        app3 = build_app(argv, controllers=1)
        g = app3.library.featured()
        g.image_path = tmp
        app3.request_refresh()
        _settle(app3)
        _save(app3, surface, out_dir, "home_art.png")
        app3.dispatch("details")
        _settle(app3)
        _save(app3, surface, out_dir, "detail_art.png")
        app3.dispatch("back")
        app3.open_attract()
        _settle(app3, 300)
        while app3.top().current_game() is not g:
            app3.top().advance()
        _save(app3, surface, out_dir, "attract_art.png")
    finally:
        os.unlink(tmp)
    pygame.quit()
    return 0


def _make_test_image() -> str:
    """A 800x450 gradient with shapes, saved to a temp PNG."""
    s = pygame.Surface((800, 450))
    for y in range(450):
        c = theme.mix((40, 60, 140), (220, 80, 60), y / 449.0)
        s.fill(c, (0, y, 800, 1))
    pygame.draw.circle(s, (250, 220, 90), (600, 140), 80)
    pygame.draw.rect(s, (30, 30, 40), (0, 330, 800, 120))
    for i in range(8):
        pygame.draw.rect(s, (90 + i * 15, 200, 120), (40 + i * 95, 260 - i * 12, 70, 70 + i * 12))
    fd, path = tempfile.mkstemp(suffix=".png", prefix="coinop-test-")
    os.close(fd)
    pygame.image.save(s, path)
    return path


def smoke(argv: list) -> int:
    """Drive the action routing through every screen; any exception fails."""
    from coinop.ui.all_games import AllGamesScreen
    from coinop.ui.attract import AttractScreen
    from coinop.ui.detail import DetailScreen
    from coinop.ui.home import HomeScreen
    from coinop.ui.players import PlayersScreen
    from coinop.ui.system_menu import SystemMenu

    pygame.display.init()
    pygame.font.init()
    surface = pygame.display.set_mode(theme.SCREEN_SIZE)
    app = build_app(argv, controllers=3)
    steps = []

    def step(action, expect=None, repeat=False):
        app.dispatch(action, repeat=repeat)
        for _ in range(12):
            app.update(16.0)
        app.draw(surface)
        top = type(app.top()).__name__
        steps.append("%-9s -> %s" % (action, top))
        if expect is not None and not isinstance(app.top(), expect):
            raise AssertionError("after %r expected %s, got %s" % (action, expect.__name__, top))

    app.update(16.0)
    app.draw(surface)
    assert isinstance(app.top(), HomeScreen)
    for a in ("right", "right", "right"):
        step(a, HomeScreen)
    step("down", HomeScreen)
    step("accept", HomeScreen)
    if not app.toast.visible or "Dev mode" not in app.toast.message:
        raise AssertionError("no dev-mode toast after accept: %r" % app.toast.message)
    step("details", DetailScreen)
    step("right", DetailScreen)
    step("accept", DetailScreen)    # Favorite toggle
    step("left", DetailScreen)
    step("start", DetailScreen)     # launch toast
    step("back", HomeScreen)
    step("favorite", HomeScreen)
    step("next", PlayersScreen)
    step("left", PlayersScreen)
    step("right", PlayersScreen)
    step("right", PlayersScreen)
    step("start", PlayersScreen)
    if app.top().n != 3:
        raise AssertionError("START should set 3 players, got %d" % app.top().n)
    step("down", PlayersScreen)
    for a in ("right", "down", "down", "down", "up", "left"):
        step(a, PlayersScreen)
    step("details", DetailScreen)
    step("back", PlayersScreen)
    step("select", SystemMenu)
    step("down", SystemMenu)
    step("down", SystemMenu)
    step("up", SystemMenu)
    step("up", SystemMenu)
    step("accept", PlayersScreen)   # Resume
    step("select", SystemMenu)
    step("down", SystemMenu)
    step("accept", PlayersScreen)   # Reload library
    step("select", SystemMenu)
    step("up", SystemMenu)
    step("accept", PlayersScreen)   # Quit to ES (dev mode: toast)
    if app.launcher.exit_code is not None:
        raise AssertionError("dev mode must not set exit_code")
    step("back", HomeScreen)
    # Idle → attract, cycle, wake.
    app.idle_ms = 0.0
    for _ in range(int(180000 / 100) + 2):
        app.update(100.0)
    if not isinstance(app.top(), AttractScreen):
        raise AssertionError("idle did not open attract")
    for _ in range(200):
        app.update(50.0)       # 10 s: one full cycle with fade
        app.draw(surface)
    step("down", HomeScreen)
    step("down", HomeScreen, repeat=True)   # suppressed repeat, must not raise
    step("next", PlayersScreen)
    step("next", AllGamesScreen)
    for a in ("down", "right", "right", "down", "up", "left"):
        step(a, AllGamesScreen)
    step("details", DetailScreen)
    step("back", AllGamesScreen)
    step("next", HomeScreen)        # L/R wraps around
    step("prev", AllGamesScreen)
    step("prev", PlayersScreen)
    step("prev", HomeScreen)
    step("prev", AllGamesScreen)
    step("back", HomeScreen)
    pygame.quit()
    for s in steps:
        print("  " + s)
    print("smoke OK: %d steps" % len(steps))
    return 0


def main(argv: list) -> int:
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    if "--smoke" in argv:
        return smoke(argv)
    pos = [a for a in argv if not a.startswith("--")]
    # "--coinop-home <path>" form: drop the path from the positionals.
    if "--coinop-home" in argv:
        i = argv.index("--coinop-home")
        if i + 1 < len(argv) and argv[i + 1] in pos:
            pos.remove(argv[i + 1])
    out_dir = pos[0] if pos else "out"
    return screenshots(out_dir, argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
