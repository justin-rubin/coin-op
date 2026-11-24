"""A short message pill above the footer that fades out after a few seconds."""

from __future__ import annotations

import pygame

from coinop.ui import theme

SHOW_MS = 4000
FADE_MS = 300
MAX_W = 1000
SIZE = 14
CENTER_Y = theme.SCREEN_H - 120


class Toast(object):
    def __init__(self):
        self.message = ""
        self._age = 0.0
        self._surf = None
        self._alpha = 0

    @property
    def visible(self) -> bool:
        return self._surf is not None

    def show(self, message: str) -> None:
        self.message = message
        self._age = 0.0
        self._surf = self._render(message)
        self._alpha = 255

    def hide(self) -> None:
        self._surf = None

    def _render(self, message: str) -> pygame.Surface:
        pad_x, pad_y = 20, 11
        label = theme.text_fit(message, theme.BODY, SIZE, theme.TEXT, MAX_W - 2 * pad_x)
        h = theme.cap_box_height(theme.BODY, SIZE) + 2 * pad_y
        w = label.get_width() + 2 * pad_x
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.blit(theme.rounded(w, h, h // 2, theme.RAISED, theme.BORDER, 1), (0, 0))
        theme.blit_text_centered_v(s, label, pad_x, 0, h, theme.BODY, SIZE)
        return theme.finish(s)

    def update(self, dt_ms: float) -> bool:
        """True when the toast's look changed this frame (redraw needed)."""
        if self._surf is None:
            return False
        self._age += dt_ms
        if self._age >= SHOW_MS + FADE_MS:
            self._surf = None
            return True
        if self._age > SHOW_MS:
            self._alpha = int(255 * (1.0 - (self._age - SHOW_MS) / FADE_MS))
            return True
        return False

    def animating(self) -> bool:
        return self._surf is not None and self._age > SHOW_MS

    def draw(self, surface) -> None:
        if self._surf is None:
            return
        s = self._surf
        if self._alpha < 255:
            s = s.copy()
            s.set_alpha(self._alpha)
        surface.blit(s, ((theme.SCREEN_W - s.get_width()) // 2, CENTER_Y - s.get_height() // 2))
