"""Footer: 52 px, a 1 px top rule, an optional tip on the left and button
hints (outlined glyph circle + label) on the right."""

from __future__ import annotations

from coinop.ui import glyph, theme

GLYPH_D = 24
LABEL_SIZE = 14


def draw(surface, app, hints: list, tip: str = "") -> None:
    top = theme.SCREEN_H - theme.FOOTER_H
    surface.fill(theme.RAISED, (0, top, theme.SCREEN_W, 1))
    h = theme.FOOTER_H
    cy = top + h // 2

    items = []
    total = 0
    for action, label in hints:
        g = glyph.glyph(glyph.label_for(app, action), GLYPH_D, glyph.OUTLINE, theme.MUTED, theme.SECONDARY)
        t = theme.text(label, theme.BODY, LABEL_SIZE, theme.SECONDARY)
        w = g.get_width() + 8 + t.get_width()
        items.append((g, t, w))
        total += w
    total += 22 * max(0, len(items) - 1)

    x = theme.CONTENT_RIGHT - total
    hints_left = x
    for g, t, w in items:
        surface.blit(g, (x, cy - g.get_height() // 2))
        theme.blit_text_centered_v(surface, t, x + g.get_width() + 8, top, h, theme.BODY, LABEL_SIZE)
        x += w + 22

    if tip:
        max_w = hints_left - theme.PAD_X - 32
        t = theme.text_fit(tip, theme.BODY, LABEL_SIZE, theme.MUTED, max_w)
        theme.blit_text_centered_v(surface, t, theme.PAD_X, top, h, theme.BODY, LABEL_SIZE)
