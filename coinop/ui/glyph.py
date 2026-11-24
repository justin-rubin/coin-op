"""Controller button glyphs: a circle with a letter ("A"), or a pill for longer
names ("START"). Outline, filled or dashed. Rendered once and cached."""

from __future__ import annotations

import math

import pygame

from coinop.ui import theme

OUTLINE = "outline"
FILLED = "filled"
DASHED = "dashed"

_cache = theme.LRU(200)


def glyph(label: str, diameter: int = 24, look: str = OUTLINE,
          color: tuple = theme.MUTED, text_color: tuple = theme.SECONDARY) -> pygame.Surface:
    label = label or "?"
    key = (label, diameter, look, tuple(color), tuple(text_color))
    s = _cache.get(key)
    if s is not None:
        return s
    if len(label) <= 1:
        size = int(round(diameter * 0.5))
    else:
        size = int(round(diameter * 0.42))
    t = theme.text(label, theme.SEMIBOLD, size, text_color)
    h = diameter
    w = diameter if len(label) <= 1 else max(diameter, t.get_width() + int(round(diameter * 0.9)))
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    r = h // 2
    stroke = 2 if diameter < 36 else 2
    if look == FILLED:
        s.blit(theme.rounded(w, h, r, color), (0, 0))
    elif look == DASHED:
        s.blit(_dashed_circle(diameter, color, stroke), (0, 0))
    else:
        s.blit(theme.ring(w, h, r, stroke, color), (0, 0))
    x = (w - t.get_width()) // 2
    theme.blit_text_centered_v(s, t, x, 0, h, theme.SEMIBOLD, size)
    return _cache.put(key, theme.finish(s))


def _dashed_circle(d: int, color: tuple, stroke: int) -> pygame.Surface:
    ss = theme.SS
    big = pygame.Surface((d * ss, d * ss), pygame.SRCALPHA)
    big.fill(tuple(color) + (0,))
    c = d * ss / 2.0
    r = (d / 2.0 - stroke / 2.0) * ss
    segs = 14
    step = 2 * math.pi / segs
    for i in range(segs):
        a0 = i * step
        a1 = a0 + step * 0.55
        n = 6
        pts = []
        for k in range(n + 1):
            a = a0 + (a1 - a0) * k / n
            pts.append((c + math.cos(a) * r, c + math.sin(a) * r))
        pygame.draw.lines(big, tuple(color) + (255,), False, pts, stroke * ss)
    return pygame.transform.smoothscale(big, (d, d))


def label_for(app, action: str) -> str:
    """Glyph text for an action from the input mapper ("?" if unmapped)."""
    g = ""
    try:
        g = app.input.glyph(action)
    except Exception:  # noqa: BLE001 - glyphs are cosmetic
        g = ""
    return g or "?"
