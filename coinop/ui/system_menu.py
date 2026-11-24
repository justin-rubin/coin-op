"""Modal system menu over a dimmed screen (SELECT from anywhere)."""

from __future__ import annotations

import pygame

from coinop.ui import glyph, theme
from coinop.ui.screen import Screen

ITEMS = ("Resume", "Reload library", "Quit to EmulationStation")
PANEL_W = 440
PANEL_Y = 170
PAD_X, PAD_Y = 24, 24
ITEM_H = 48
ITEM_GAP = 8


class SystemMenu(Screen):
    overlay = True

    def __init__(self, app):
        Screen.__init__(self, app)
        self.focus = 0
        self._dim = None

    def _choose(self) -> None:
        if self.focus == 0:
            self.app.pop(refresh=False)
        elif self.focus == 1:
            self.app.pop(refresh=False)
            self.app.reload_library()
        else:
            # In the loop this sets launcher.exit_code and the app exits; in
            # dev mode the app shows a toast. Either way close the menu.
            self.app.pop(refresh=False)
            self.app.quit_to_emulationstation()

    def on_action(self, action: str) -> bool:
        if action == "up":
            self.focus = (self.focus - 1) % len(ITEMS)
        elif action == "down":
            self.focus = (self.focus + 1) % len(ITEMS)
        elif action in ("accept", "start"):
            self._choose()
        elif action in ("back", "select"):
            self.app.pop(refresh=False)
        return True   # modal: swallow everything

    def draw(self, surface) -> None:
        if self._dim is None:
            self._dim = pygame.Surface(theme.SCREEN_SIZE)
            self._dim.fill((0, 0, 0))
            self._dim.set_alpha(158)
        surface.blit(self._dim, (0, 0))

        title_size = 32
        title_cap = theme.cap_height(theme.HEADING, title_size)
        hint_h = 22
        h = PAD_Y + title_cap + 24 + len(ITEMS) * ITEM_H + (len(ITEMS) - 1) * ITEM_GAP + 22 + hint_h + PAD_Y
        x = (theme.SCREEN_W - PANEL_W) // 2
        y = PANEL_Y
        surface.blit(theme.rounded(PANEL_W, h, 14, theme.SURFACE, theme.RAISED, 1), (x, y))

        cy = y + PAD_Y
        t = theme.text("System", theme.HEADING, title_size, theme.TEXT)
        surface.blit(t, (x + PAD_X, theme.text_y_for_cap_top(cy, theme.HEADING, title_size)))
        cy += title_cap + 24

        w = PANEL_W - 2 * PAD_X
        for i, label in enumerate(ITEMS):
            on = i == self.focus
            surface.blit(theme.rounded(w, ITEM_H, 10, theme.ACCENT if on else theme.RAISED), (x + PAD_X, cy))
            lt = theme.text(label, theme.SEMIBOLD, 18, theme.GROUND if on else theme.TEXT)
            theme.blit_text_centered_v(surface, lt, x + PAD_X + 16, cy, ITEM_H, theme.SEMIBOLD, 18)
            cy += ITEM_H + ITEM_GAP
        cy += 22 - ITEM_GAP

        hx = x + PAD_X
        for action, label in (("accept", "Choose"), ("back", "Close")):
            g = glyph.glyph(glyph.label_for(self.app, action), hint_h, glyph.OUTLINE, theme.MUTED, theme.SECONDARY)
            surface.blit(g, (hx, cy))
            lt = theme.text(label, theme.BODY, 14, theme.SECONDARY)
            theme.blit_text_centered_v(surface, lt, hx + g.get_width() + 8, cy, hint_h, theme.BODY, 14)
            hx += g.get_width() + 8 + max(70, lt.get_width() + 20)
