"""Game detail: art, title, meta, description, Play / Favorite / Back, the
cabinet control map and the emulator command line."""

from __future__ import annotations

import logging
import math
import os

import pygame

from coinop.ui import button, glyph, hint_bar, theme, tile
from coinop.ui.screen import Screen

log = logging.getLogger(__name__)

ART_W, ART_H = 620, 349
ART_Y = 92
ART_NAME = 72
COL_X = 704
COL_W = theme.CONTENT_RIGHT - COL_X
CMD_Y = 640
CABINET_BUTTONS = (("A", "B", "C"), ("X", "Y", "Z"))

HINTS = [("accept", "Select"), ("favorite", "Favorite"), ("back", "Back")]


def button_roles(genre: str) -> dict:
    """v1 guess at what the cabinet buttons do, from the genre."""
    g = (genre or "").lower()
    if "beat" in g or "fight" in g or "run" in g:
        return {"A": "Attack", "B": "Jump"}
    if "shoot" in g or "shmup" in g:
        return {"A": "Fire", "B": "Bomb"}
    return {"A": "Action"}


class DetailScreen(Screen):
    def __init__(self, app, game):
        Screen.__init__(self, app)
        self.game = game
        self.focus = 0   # 0 Play, 1 Favorite, 2 Back
        self._command = None

    def refresh(self) -> None:
        if self.game is None:
            return
        gid = self.game.id
        self.game = None
        for g in self.app.library.all_games():
            if g.id == gid:
                self.game = g
                break
        self._command = None

    def command(self) -> str:
        if self._command is None:
            try:
                self._command = self.app.launcher.build_command(self.game)
            except Exception as exc:  # noqa: BLE001 - shown, not fatal
                log.warning("build_command failed for %s: %s", self.game.id, exc)
                self._command = ""
        return self._command

    def _toggle_favorite(self) -> None:
        if self.game is None:
            return
        self.app.library.set_favorite(self.game, not self.game.favorite)
        self.app.request_refresh()

    def on_action(self, action: str) -> bool:
        if action == "left":
            self.focus = max(0, self.focus - 1)
        elif action == "right":
            self.focus = min(2, self.focus + 1)
        elif action == "accept":
            if self.game is None or self.focus == 2:
                self.app.pop()
            elif self.focus == 0:
                self.app.launch(self.game)
            else:
                self._toggle_favorite()
        elif action == "start":
            if self.game is not None:
                self.app.launch(self.game)
        elif action == "favorite":
            self._toggle_favorite()
        elif action == "back":
            self.app.pop()
        else:
            return False
        return True

    # --- frame -------------------------------------------------------------

    def draw(self, surface) -> None:
        surface.fill(theme.GROUND)
        # Back affordance, where the header sits on other screens.
        cy = theme.PAD_TOP + theme.HEADER_H // 2
        g = glyph.glyph(glyph.label_for(self.app, "back"), 22, glyph.OUTLINE, theme.MUTED, theme.SECONDARY)
        surface.blit(g, (theme.PAD_X, cy - g.get_height() // 2))
        t = theme.text("‹ Back", theme.SEMIBOLD, 16, theme.SECONDARY)
        theme.blit_text_centered_v(surface, t, theme.PAD_X + g.get_width() + 8, theme.PAD_TOP,
                                   theme.HEADER_H, theme.SEMIBOLD, 16)
        hint_bar.draw(surface, self.app, HINTS)

        game = self.game
        if game is None:
            t = theme.text("This game is no longer in the library.", theme.BODY, 18, theme.SECONDARY)
            surface.blit(t, (theme.PAD_X, 120))
            return

        o = theme.RING_OUT
        surface.blit(tile.tile(game, ART_W, ART_H, False, ART_NAME, True), (theme.PAD_X - o, ART_Y - o))
        self._draw_column(surface, game)
        self._draw_command(surface, game)

    def _draw_column(self, surface, game) -> None:
        x = COL_X
        y = ART_Y + 4   # cap top of the title, level with the art's top edge

        size = 50
        for s in (50, 44, 38):
            size = s
            if theme.wrap_fits(game.name, theme.HEADING, s, COL_W, 2):
                break
        lines = theme.wrap(game.name, theme.HEADING, size, COL_W, 2)
        step = theme.line_step(theme.HEADING, size)
        for i, ln in enumerate(lines):
            t = theme.text(ln, theme.HEADING, size, theme.TEXT)
            surface.blit(t, (x, theme.text_y_for_cap_top(y + i * step, theme.HEADING, size)))
        y += (len(lines) - 1) * step + theme.cap_height(theme.HEADING, size) + 18

        meta = game.meta_line()
        meta = game.players_label() if not meta else meta + " · " + game.players_label()
        t = theme.text_fit(meta, theme.BODY, 16, theme.MUTED, COL_W)
        surface.blit(t, (x, theme.text_y_for_cap_top(y, theme.BODY, 16)))
        y += theme.cap_height(theme.BODY, 16) + 16

        desc = (game.desc or "").strip()
        if desc:
            role, size_d = theme.BODY, 14
            lh = theme.font(role, size_d).get_linesize() + 2
            for ln in theme.wrap(desc, role, size_d, COL_W, 2):
                t = theme.text(ln, role, size_d, theme.SECONDARY)
                surface.blit(t, (x, theme.text_y_for_cap_top(y, role, size_d)))
                y += lh
            y += 8
        else:
            y += 4

        labels = (("accept", "Play", True),
                  ("favorite", "Unfavorite" if game.favorite else "Favorite", False),
                  ("back", "Back", False))
        bx = x
        bh = 0
        for i, (action, label, primary) in enumerate(labels):
            b = button.button(self.app, action, label, primary, i == self.focus)
            surface.blit(b, (bx, y))
            bx += b.get_width() + 10
            bh = b.get_height()
        y += bh + 18

        panel = _controls_panel(tuple(sorted(button_roles(game.genre).items())), COL_W)
        surface.blit(panel, (x, y))

    def _draw_command(self, surface, game) -> None:
        y = CMD_Y
        role, size = theme.BODY, 13
        cap = theme.text("Emulator command", theme.SEMIBOLD, 13, theme.MUTED)
        surface.blit(cap, (theme.PAD_X, theme.text_y_for_cap_top(y, theme.SEMIBOLD, 13)))
        rom_name = os.path.basename(game.rom_path or "")
        rom = theme.text_fit(rom_name, role, size, theme.MUTED, 240)
        rom_x = theme.CONTENT_RIGHT - rom.get_width()
        surface.blit(rom, (rom_x, theme.text_y_for_cap_top(y, role, size)))
        cmd_x = theme.PAD_X + cap.get_width() + 24
        cmd = theme.text_fit(self.command(), role, size, theme.SECONDARY, rom_x - 24 - cmd_x)
        surface.blit(cmd, (cmd_x, theme.text_y_for_cap_top(y, role, size)))


_panels = theme.LRU(16)


def _stick_icon(d: int) -> pygame.Surface:
    ss = theme.SS
    big = pygame.Surface((d * ss, d * ss), pygame.SRCALPHA)
    big.fill(theme.MUTED + (0,))
    c = d * ss // 2
    r = (d // 2 - 2) * ss
    pygame.draw.circle(big, theme.MUTED + (255,), (c, c), r, 2 * ss)
    pygame.draw.circle(big, theme.ACCENT + (255,), (c, c), int(r * 0.42))
    for i in range(4):
        a = i * math.pi / 2
        dx, dy = math.cos(a), math.sin(a)
        p0 = (c + dx * r * 0.68, c + dy * r * 0.68)
        p1 = (c + dx * r * 0.84, c + dy * r * 0.84)
        pygame.draw.line(big, theme.MUTED + (255,), p0, p1, 2 * ss)
    return pygame.transform.smoothscale(big, (d, d))


def _controls_panel(roles_items: tuple, w: int) -> pygame.Surface:
    key = (roles_items, w)
    s = _panels.get(key)
    if s is not None:
        return s
    roles = dict(roles_items)
    pad_x, pad_y = 20, 16
    cell_w, glyph_d, row_gap = 72, 40, 10
    label_size = 12
    label_h = theme.font(theme.BODY, label_size).get_linesize()
    row_h = glyph_d + 4 + label_h
    grid_h = 2 * row_h + row_gap
    title_h = 18
    foot_h = 18
    h = pad_y + title_h + 12 + grid_h + 14 + foot_h + pad_y
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    s.blit(theme.rounded(w, h, 14, theme.SURFACE, theme.RAISED, 1), (0, 0))

    t = theme.text("Cabinet controls", theme.SEMIBOLD, 14, theme.SECONDARY)
    s.blit(t, (pad_x, theme.text_y_for_cap_top(pad_y + 2, theme.SEMIBOLD, 14)))
    gy = pad_y + title_h + 12

    stick_d = 76
    stick = _stick_icon(stick_d)
    sx = pad_x + 8
    sy = gy + (grid_h - stick_d - label_h - 4) // 2
    s.blit(stick, (sx, sy))
    mv = theme.text("Move", theme.BODY, label_size, theme.TEXT)
    s.blit(mv, (sx + (stick_d - mv.get_width()) // 2, sy + stick_d + 4))

    gx = sx + stick_d + 40
    for r, line in enumerate(CABINET_BUTTONS):
        for c, letter in enumerate(line):
            cx = gx + c * (cell_w + 14)
            cy = gy + r * (row_h + row_gap)
            used = letter in roles
            if used:
                g = glyph.glyph(letter, glyph_d, glyph.FILLED, theme.ACCENT, theme.GROUND)
            else:
                g = glyph.glyph(letter, glyph_d, glyph.DASHED, theme.MUTED, theme.MUTED)
            s.blit(g, (cx + (cell_w - glyph_d) // 2, cy))
            lt = theme.text(roles[letter] if used else "Unused", theme.BODY, label_size,
                            theme.TEXT if used else theme.MUTED)
            s.blit(lt, (cx + (cell_w - lt.get_width()) // 2, cy + glyph_d + 4))

    foot = theme.text("Coin: SELECT    Start: START", theme.BODY, 13, theme.MUTED)
    s.blit(foot, (pad_x, h - pad_y - foot_h + 2))
    return _panels.put(key, theme.finish(s))
