"""Who's playing? Four seat cards (1P..4P) filter a 6-column grid of games
that seat at least that many players."""

from __future__ import annotations

import pygame

from coinop.ui import header, hint_bar, theme, tile
from coinop.ui.screen import Screen

TITLE_Y = 88
CARD_Y = 152
CARD_W, CARD_H = 284, 124
CARD_GAP = 16
COLS = 6
TILE_W, TILE_H = 184, 104
TILE_NAME = 18
STEP_X, STEP_Y = 200, 120
HEAD_Y = 300
GRID_Y = 336
GRID_PAD = 8
SCROLL_MS = 120

HINTS = [("accept", "Play"), ("details", "Details"), ("back", "Home")]
TIP = "Press START on every controller to set the count automatically"


class PlayersScreen(Screen):
    section = 1

    def __init__(self, app):
        Screen.__init__(self, app)
        self.n = max(1, min(4, app.controller_count()))
        self.zone = 0      # 0 = cards row, 1 = grid
        self.index = 0
        self.games = []
        self.counts = [0, 0, 0, 0]
        self.scroll = theme.Tween(0.0, SCROLL_MS)
        self.refresh()

    # --- data -------------------------------------------------------------

    def refresh(self) -> None:
        keep_id = ""
        if self.zone == 1:
            g = self.current_game()
            if g is not None:
                keep_id = g.id
        lib = self.app.library
        self.counts = [len(lib.games_for_players(k + 1)) for k in range(4)]
        self._rebuild()
        if keep_id:
            for i, g in enumerate(self.games):
                if g.id == keep_id:
                    self.index = i
                    break
        if not self.games:
            self.zone = 0
        self._apply_scroll(False)

    def _rebuild(self) -> None:
        self.games = list(self.app.library.games_for_players(self.n) or [])
        self.index = 0
        self.scroll.set(0)

    def current_game(self):
        if 0 <= self.index < len(self.games):
            return self.games[self.index]
        return None

    def set_n(self, k: int) -> None:
        k = max(1, min(4, k))
        if k == self.n:
            return
        self.n = k
        self._rebuild()
        if not self.games:
            self.zone = 0
        self._apply_scroll(False)

    # --- focus and scrolling ---------------------------------------------------

    def _view_h(self) -> int:
        return theme.SCREEN_H - theme.FOOTER_H - GRID_Y

    def _apply_scroll(self, animate: bool) -> None:
        if self.zone != 1:
            self.scroll.to(0, animate)
            return
        view_h = self._view_h() - GRID_PAD
        top = (self.index // COLS) * STEP_Y
        bottom = top + TILE_H
        s = self.scroll.target
        if top < s:
            s = top
        elif bottom > s + view_h:
            s = bottom - view_h
        self.scroll.to(s, animate)

    def _move_grid(self, delta: int) -> None:
        count = len(self.games)
        if count == 0:
            return
        row = self.index // COLS
        ni = self.index + delta
        if delta in (1, -1):
            if ni < 0 or ni >= count or ni // COLS != row:
                return
        elif ni >= count:
            if (count - 1) // COLS > row:
                ni = count - 1
            else:
                return
        elif ni < 0:
            return
        self.index = ni
        self._apply_scroll(True)

    def _enter_grid(self) -> None:
        if not self.games:
            return
        self.zone = 1
        self.index = max(0, min(len(self.games) - 1, self.index))
        self._apply_scroll(True)

    # --- input -------------------------------------------------------------

    def on_action(self, action: str) -> bool:
        if action == "left":
            if self.zone == 0:
                self.set_n(self.n - 1)
            else:
                self._move_grid(-1)
        elif action == "right":
            if self.zone == 0:
                self.set_n(self.n + 1)
            else:
                self._move_grid(1)
        elif action == "down":
            if self.zone == 0:
                self._enter_grid()
            else:
                self._move_grid(COLS)
        elif action == "up":
            if self.zone == 1:
                if self.index < COLS:
                    self.zone = 0
                    self._apply_scroll(True)
                else:
                    self._move_grid(-COLS)
        elif action == "accept":
            if self.zone == 0:
                self._enter_grid()
            else:
                g = self.current_game()
                if g is not None:
                    self.app.launch(g)
        elif action == "details":
            if self.zone == 1 and self.current_game() is not None:
                self.app.open_detail(self.current_game())
        elif action == "favorite":
            g = self.current_game()
            if self.zone == 1 and g is not None:
                self.app.library.set_favorite(g, not g.favorite)
                self.app.request_refresh()
        elif action == "start":
            # Everyone pressing START ends with the count matching the
            # connected controllers, so use that directly.
            self.set_n(max(1, min(4, self.app.controller_count())))
        elif action == "next":
            self.app.goto_section(2)
        elif action in ("back", "prev"):
            self.app.goto_section(0)
        else:
            return False
        return True

    # --- frame -------------------------------------------------------------

    def update(self, dt_ms: float) -> bool:
        busy = self.scroll.step(dt_ms)
        if not busy:
            self._warm()
        return busy

    def _row_range(self, margin: int):
        first = max(0, int(self.scroll.value // STEP_Y) - margin)
        last = int((self.scroll.value + self._view_h()) // STEP_Y) + margin
        return first, last

    def _warm(self) -> None:
        first, last = self._row_range(1)
        budget = 2
        for i in range(first * COLS, min(len(self.games), (last + 1) * COLS)):
            g = self.games[i]
            if not tile.is_cached(g, TILE_W, TILE_H, False, TILE_NAME):
                tile.warm(g, TILE_W, TILE_H, TILE_NAME)
                budget -= 1
                if budget <= 0:
                    return

    def first_view_jobs(self) -> list:
        out = []
        for k in range(4):
            # The seat cards are supersampled rounded shapes: ~75 ms each cold.
            sel = (k + 1) == self.n
            out.append(_card_job(k, self.counts[k], sel, sel and self.zone == 0))
        first, last = self._row_range(0)
        focus = self.index if self.zone == 1 else -1
        for i in range(first * COLS, min(len(self.games), (last + 1) * COLS)):
            out.append(tile.job(self.games[i], TILE_W, TILE_H, i == focus, TILE_NAME))
        return out

    def draw(self, surface) -> None:
        surface.fill(theme.GROUND)
        header.draw(surface, self.app, 1)

        t = theme.text("How many are playing?", theme.HEADING, 46, theme.TEXT)
        surface.blit(t, (theme.PAD_X, theme.text_y_for_cap_top(TITLE_Y + 8, theme.HEADING, 46)))

        for k in range(4):
            x = theme.PAD_X + k * (CARD_W + CARD_GAP)
            surface.blit(_card(k, self.counts[k], (k + 1) == self.n, (k + 1) == self.n and self.zone == 0),
                         (x - theme.RING_OUT, CARD_Y - theme.RING_OUT))

        head = "Everything in your library" if self.n == 1 else "Games that seat %d or more at once" % self.n
        t = theme.text(head, theme.SEMIBOLD, 18, theme.TEXT)
        surface.blit(t, (theme.PAD_X, theme.text_y_for_cap_top(HEAD_Y + 4, theme.SEMIBOLD, 18)))

        if not self.games:
            t = theme.text("No games seat that many players.", theme.BODY, 16, theme.MUTED)
            surface.blit(t, (theme.PAD_X, GRID_Y + 8))
        else:
            self._draw_grid(surface)

        hint_bar.draw(surface, self.app, HINTS, TIP)

    def _draw_grid(self, surface) -> None:
        clip = pygame.Rect(0, GRID_Y - GRID_PAD, theme.SCREEN_W,
                           theme.SCREEN_H - theme.FOOTER_H - GRID_Y + GRID_PAD)
        old = surface.get_clip()
        surface.set_clip(clip)
        o = theme.RING_OUT
        sy = int(round(self.scroll.value))
        first, last = self._row_range(0)
        focus = self.index if self.zone == 1 else -1
        for i in range(first * COLS, min(len(self.games), (last + 1) * COLS)):
            if i == focus:
                continue
            x = theme.PAD_X + (i % COLS) * STEP_X
            y = GRID_Y + (i // COLS) * STEP_Y - sy
            surface.blit(tile.tile(self.games[i], TILE_W, TILE_H, False, TILE_NAME), (x - o, y - o))
        if 0 <= focus < len(self.games):
            x = theme.PAD_X + (focus % COLS) * STEP_X
            y = GRID_Y + (focus // COLS) * STEP_Y - sy
            surface.blit(tile.tile(self.games[focus], TILE_W, TILE_H, True, TILE_NAME), (x - o, y - o))
        surface.blit(theme.fade_bottom(theme.SCREEN_W, 20), (0, clip.bottom - 20))
        surface.set_clip(old)


_cards = theme.LRU(32)


def _card_job(k: int, count: int, selected: bool, focused: bool):
    def run() -> bool:
        if _cards.get((k, count, selected, focused)) is not None:
            return False
        _card(k, count, selected, focused)
        return True
    return run


def _card(k: int, count: int, selected: bool, focused: bool) -> pygame.Surface:
    key = (k, count, selected, focused)
    s = _cards.get(key)
    if s is not None:
        return s
    o = theme.RING_OUT
    s = pygame.Surface((CARD_W + 2 * o, CARD_H + 2 * o), pygame.SRCALPHA)
    if selected:
        s.blit(theme.rounded(CARD_W, CARD_H, 14, theme.ACCENT), (o, o))
        fg = theme.GROUND
        sub = theme.mix(theme.GROUND, theme.ACCENT, 0.25)
    else:
        s.blit(theme.rounded(CARD_W, CARD_H, 14, theme.SURFACE, theme.BORDER, 1), (o, o))
        fg = theme.TEXT
        sub = theme.MUTED
    # Seat squares, one per player.
    for i in range(k + 1):
        sq = theme.rounded(18, 18, 4, theme.PLAYER_COLORS[i], theme.GROUND, 2)
        s.blit(sq, (o + 20 + i * 24, o + 18))
    t = theme.text("%dP" % (k + 1), theme.HEADING, 46, fg)
    s.blit(t, (o + 20, theme.text_y_for_cap_top(o + 50, theme.HEADING, 46)))
    label = "%d game%s" % (count, "" if count == 1 else "s")
    t = theme.text(label, theme.BODY, 15, sub)
    s.blit(t, (o + 20, theme.text_y_for_baseline(o + CARD_H - 18, theme.BODY, 15)))
    if focused:
        s.blit(theme.ring(CARD_W + 2 * o, CARD_H + 2 * o, 14 + theme.RING_GAP, theme.RING_WIDTH, theme.TEXT), (0, 0))
    return _cards.put(key, theme.finish(s))
