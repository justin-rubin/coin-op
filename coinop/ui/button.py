"""Action buttons: a glyph circle plus a label on a rounded panel."""

from __future__ import annotations

import pygame

from coinop.ui import glyph, theme

LABEL_SIZE = 17
GLYPH_D = 24
PAD_X = 18
PAD_Y = 10
RADIUS = 10

_cache = theme.LRU(64)


def button(app, action: str, label: str, primary: bool, focused: bool = False) -> pygame.Surface:
    g_label = glyph.label_for(app, action)
    key = (g_label, label, primary, focused)
    s = _cache.get(key)
    if s is not None:
        return s
    if primary:
        g = glyph.glyph(g_label, GLYPH_D, glyph.FILLED, theme.GROUND, theme.ACCENT)
        t = theme.text(label, theme.SEMIBOLD, LABEL_SIZE, theme.GROUND)
        bg, border, bw = theme.ACCENT, (theme.TEXT if focused else None), (2 if focused else 0)
    else:
        g = glyph.glyph(g_label, GLYPH_D, glyph.OUTLINE, theme.MUTED, theme.TEXT)
        t = theme.text(label, theme.SEMIBOLD, LABEL_SIZE, theme.TEXT)
        bg = theme.RAISED
        border = theme.ACCENT if focused else theme.BORDER
        bw = 2 if focused else 1
    h = GLYPH_D + 2 * PAD_Y
    w = PAD_X + g.get_width() + 10 + t.get_width() + PAD_X
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.blit(theme.rounded(w, h, RADIUS, bg, border, bw), (0, 0))
    s.blit(g, (PAD_X, PAD_Y))
    theme.blit_text_centered_v(s, t, PAD_X + g.get_width() + 10, 0, h, theme.SEMIBOLD, LABEL_SIZE)
    return _cache.put(key, theme.finish(s))
