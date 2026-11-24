"""Top bar shared by Home and Players: wordmark, section pills, seat squares,
controller count and clock."""

from __future__ import annotations

import pygame

from coinop.ui import theme

# "Collections" comes back when that screen exists (PLAN.md, Phase 3).
# L/R cycles through these in order.
SECTIONS = ("Home", "Players", "All games")

WORDMARK = "COIN·OP"
WORDMARK_SIZE = 32
WORDMARK_SPACING = 3
NAV_SIZE = 15
SEAT = 22


def wordmark() -> pygame.Surface:
    return theme.text(WORDMARK, theme.HEADING, WORDMARK_SIZE, theme.TEXT, WORDMARK_SPACING)


def draw_wordmark(surface, x: int, center_y: int) -> int:
    """Draw the wordmark with its caps centered on center_y; returns its width."""
    t = wordmark()
    cap = theme.cap_height(theme.HEADING, WORDMARK_SIZE)
    surface.blit(t, (x, theme.text_y_for_cap_top(center_y - cap // 2, theme.HEADING, WORDMARK_SIZE)))
    return t.get_width()


def _seat(i: int, on: bool) -> pygame.Surface:
    color = theme.PLAYER_COLORS[i]
    num = theme.GROUND
    if not on:
        color = theme.mix(color, theme.GROUND, 0.75)
        num = theme.mix(theme.GROUND, color, 0.35)
    key = ("seat", i, on)
    s = _seats.get(key)
    if s is not None:
        return s
    s = pygame.Surface((SEAT, SEAT), pygame.SRCALPHA)
    s.blit(theme.rounded(SEAT, SEAT, 5, color), (0, 0))
    t = theme.text(str(i + 1), theme.SEMIBOLD, 12, num)
    theme.blit_text_centered_v(s, t, (SEAT - t.get_width()) // 2, 0, SEAT, theme.SEMIBOLD, 12)
    return _seats.put(key, theme.finish(s))


_seats = theme.LRU(16)


def draw(surface, app, active: int) -> None:
    top = theme.PAD_TOP
    cy = top + theme.HEADER_H // 2
    x = theme.PAD_X
    x += draw_wordmark(surface, x, cy) + 28

    for i, name in enumerate(SECTIONS):
        on = i == active
        p = theme.pill(name, theme.SEMIBOLD if on else theme.BODY, NAV_SIZE,
                       theme.GROUND if on else theme.SECONDARY,
                       theme.ACCENT if on else None, pad_x=16, pad_y=8)
        surface.blit(p, (x, cy - p.get_height() // 2))
        x += p.get_width() + 4

    # Right side, laid out from the right edge: clock, count, seats.
    right = theme.CONTENT_RIGHT
    clock = theme.text(app.clock_text(), theme.SEMIBOLD, 15, theme.TEXT)
    right -= clock.get_width()
    theme.blit_text_centered_v(surface, clock, right, top, theme.HEADER_H, theme.SEMIBOLD, 15)
    right -= 16

    n = app.controller_count()
    count = theme.text("%d controller%s" % (n, "" if n == 1 else "s"), theme.BODY, 14, theme.MUTED)
    right -= count.get_width()
    theme.blit_text_centered_v(surface, count, right, top, theme.HEADER_H, theme.BODY, 14)
    right -= 16

    right -= 4 * SEAT + 3 * 6
    for i in range(4):
        surface.blit(_seat(i, i < n), (right + i * (SEAT + 6), cy - SEAT // 2))
