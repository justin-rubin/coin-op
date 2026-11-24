"""Attract mode: full-bleed game art cycling through Library.attract_queue()
every 8 s with a fade. The app pops this screen on any action."""

from __future__ import annotations

import pygame

from coinop.ui import header, theme, tile
from coinop.ui.screen import Screen

CYCLE_MS = 8000
FADE_MS = 450
BLINK_MS = 600
PANEL_Y = 420
UP_NEXT_X = 776
UP_NEXT_W, UP_NEXT_H = 144, 81
UP_NEXT_GAP = 12
BIG_NAME = 150


class AttractScreen(Screen):
    def __init__(self, app):
        Screen.__init__(self, app)
        self.queue = []
        self.index = 0
        self._hold = 0.0
        self._phase = "hold"    # hold, out, in
        self._phase_t = 0.0
        self.alpha = 1.0
        self._blink_t = 0.0
        self.press_on = True
        self._stage = None
        self._stage_index = -1
        self.refresh()

    def refresh(self) -> None:
        self.queue = list(self.app.library.attract_queue() or [])
        self.index = 0
        self._hold = 0.0
        self._phase = "hold"
        self.alpha = 1.0
        self._stage = None

    def on_action(self, action: str) -> bool:
        return True

    def current_game(self):
        if not self.queue:
            return None
        return self.queue[self.index % len(self.queue)]

    def advance(self) -> None:
        """Jump straight to the next game (no fade)."""
        if self.queue:
            self.index = (self.index + 1) % len(self.queue)
            self._stage = None

    # --- frame -------------------------------------------------------------

    def update(self, dt_ms: float) -> bool:
        changed = False
        self._blink_t += dt_ms
        if self._blink_t >= BLINK_MS:
            self._blink_t -= BLINK_MS
            if self._blink_t > BLINK_MS:
                self._blink_t = 0.0
            self.press_on = not self.press_on
            changed = True

        if len(self.queue) < 2:
            return changed
        if self._phase == "hold":
            self._hold += dt_ms
            if self._hold >= CYCLE_MS:
                self._phase = "out"
                self._phase_t = 0.0
        if self._phase == "out":
            self._phase_t += dt_ms
            self.alpha = max(0.0, 1.0 - self._phase_t / FADE_MS)
            if self._phase_t >= FADE_MS:
                self.advance()
                self._phase = "in"
                self._phase_t = 0.0
            return True
        if self._phase == "in":
            self._phase_t += dt_ms
            self.alpha = min(1.0, self._phase_t / FADE_MS)
            if self._phase_t >= FADE_MS:
                self._phase = "hold"
                self._hold = 0.0
                self.alpha = 1.0
            return True
        return changed

    def animating(self) -> bool:
        return self._phase != "hold"

    def draw(self, surface) -> None:
        surface.fill(theme.GROUND)
        if self._stage is None or self._stage_index != self.index:
            self._stage = self._render_stage()
            self._stage_index = self.index
        if self.alpha >= 1.0:
            self._stage.set_alpha(None)
            surface.blit(self._stage, (0, 0))
        elif self.alpha > 0.0:
            self._stage.set_alpha(int(255 * self.alpha))
            surface.blit(self._stage, (0, 0))

        x = theme.PAD_X
        t = theme.text("NOW SHOWING", theme.SEMIBOLD, 13, theme.ACCENT, 3)
        surface.blit(t, (x, theme.text_y_for_cap_top(PANEL_Y + 34, theme.SEMIBOLD, 13)))
        if self.press_on:
            t = theme.text("PRESS START", theme.HEADING, 32, theme.ACCENT, 4)
            surface.blit(t, (x, theme.text_y_for_cap_top(PANEL_Y + 204, theme.HEADING, 32)))
        if len(self.queue) > 1:
            t = theme.text("Up next", theme.SEMIBOLD, 13, theme.MUTED)
            surface.blit(t, (UP_NEXT_X, theme.text_y_for_cap_top(PANEL_Y + 34, theme.SEMIBOLD, 13)))

        # Top bar stays put while the stage fades; both sit on dark pills so
        # they read over any art color.
        cy = theme.PAD_TOP + theme.HEADER_H // 2
        mark = header.wordmark()
        mp = _dark_pill(mark.get_width() + 32, 44)
        surface.blit(mp, (x - 16, cy - mp.get_height() // 2))
        header.draw_wordmark(surface, x, cy)
        clock = theme.text(self.app.clock_text(), theme.SEMIBOLD, 15, theme.TEXT)
        cp = _dark_pill(clock.get_width() + 32, 44)
        px = theme.CONTENT_RIGHT + 16 - cp.get_width()
        surface.blit(cp, (px, cy - cp.get_height() // 2))
        theme.blit_text_centered_v(surface, clock, px + 16, cy - cp.get_height() // 2, cp.get_height(),
                                   theme.SEMIBOLD, 15)

    def _render_stage(self) -> pygame.Surface:
        s = pygame.Surface(theme.SCREEN_SIZE)
        s.fill(theme.GROUND)
        g = self.current_game()
        x = theme.PAD_X
        text_w = UP_NEXT_X - x - 32
        if g is None:
            s.fill(theme.SURFACE, (0, 0, theme.SCREEN_W, PANEL_Y))
            t = theme.text("COIN·OP", theme.HEADING, 64, theme.TEXT)
            s.blit(t, (x, theme.text_y_for_cap_top(PANEL_Y + 62, theme.HEADING, 64)))
            t = theme.text("No games in the library yet", theme.BODY, 17, theme.MUTED)
            s.blit(t, (x, theme.text_y_for_cap_top(PANEL_Y + 140, theme.BODY, 17)))
            return s.convert() if pygame.display.get_surface() is not None else s

        color = tuple(g.color)
        img = tile.art(g.image_path, theme.SCREEN_W, PANEL_Y)
        if img is not None:
            s.blit(img, (0, 0))
            big = theme.TEXT
            big_alpha = 30
        else:
            s.fill(color, (0, 0, theme.SCREEN_W, PANEL_Y))
            big = theme.mix(color, theme.GROUND, 0.25)
            big_alpha = 255
        # Big faded name across the art, bottom-aligned above the panel.
        name = (g.name or "").upper()
        size = BIG_NAME
        max_w = theme.SCREEN_W - 80
        while size > 60 and not theme.wrap_fits(name, theme.HEADING, size, max_w, 2):
            size = int(size * 0.9)
        lines = theme.wrap(name, theme.HEADING, size, max_w, 2)
        step = theme.line_step(theme.HEADING, size)
        base = PANEL_Y - 30
        for i, ln in enumerate(reversed(lines)):
            t = theme.text(ln, theme.HEADING, size, big)
            if big_alpha < 255:
                t = t.copy()
                t.set_alpha(big_alpha)
            s.blit(t, (40, theme.text_y_for_baseline(base - i * step, theme.HEADING, size)))

        # Name and meta in the bottom panel.
        nsize = 64
        while nsize > 36 and theme.text_width(g.name, theme.HEADING, nsize) > text_w:
            nsize -= 4
        t = theme.text_fit(g.name, theme.HEADING, nsize, theme.TEXT, text_w)
        s.blit(t, (x, theme.text_y_for_cap_top(PANEL_Y + 62, theme.HEADING, nsize)))
        meta_y = PANEL_Y + 62 + theme.cap_height(theme.HEADING, nsize) + 30
        meta = g.meta_line()
        meta = g.players_label() if not meta else meta + " · " + g.players_label()
        t = theme.text_fit(meta, theme.BODY, 17, theme.MUTED, text_w)
        s.blit(t, (x, theme.text_y_for_cap_top(meta_y, theme.BODY, 17)))

        shown = min(3, len(self.queue) - 1)
        o = theme.RING_OUT
        for k in range(shown):
            ng = self.queue[(self.index + 1 + k) % len(self.queue)]
            tx = UP_NEXT_X + k * (UP_NEXT_W + UP_NEXT_GAP)
            s.blit(tile.tile(ng, UP_NEXT_W, UP_NEXT_H, False, 14), (tx - o, PANEL_Y + 58 - o))
        return s.convert() if pygame.display.get_surface() is not None else s


_pills = theme.LRU(8)


def _dark_pill(w: int, h: int) -> pygame.Surface:
    key = (w, h)
    p = _pills.get(key)
    if p is None:
        p = _pills.put(key, theme.rounded(w, h, h // 2, theme.GROUND + (190,)))
    return p
