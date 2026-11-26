"""Home: a hero block that always shows the focused game, then horizontal rows
(Continue playing, Four-player co-op, Favorites, All games)."""

from __future__ import annotations

import math

import pygame

from coinop.ui import button, header, hint_bar, theme, tile
from coinop.ui.screen import Screen

TILE_W, TILE_H = 212, 120
TILE_STEP = 228
TILE_NAME = 21
ROW_H = 176
ROW_TILE_Y = 34
ROWS_TOP_PAD = 8
HERO_Y = 92
HERO_W, HERO_H = 462, 260
HERO_NAME = 64
INFO_X = 550
ROWS_Y = 368
VIEW_LEFT = theme.PAD_X
VIEW_RIGHT = theme.CONTENT_RIGHT
SCROLL_MS = 120
HERO_FADE_MS = 160

SECTION_COUNT = len(header.SECTIONS)


def section_hints(section: int) -> list:
    nxt = header.SECTIONS[(section + 1) % SECTION_COUNT]
    return [
        ("accept", "Play"),
        ("details", "Details"),
        ("favorite", "Favorite"),
        ("next", nxt),
        ("select", "Menu"),
    ]

EMPTY_TEXT = ("No games found. Check es_systems.cfg and your ROM folders, "
              "then choose Reload library from the SELECT menu.")


class _Row(object):
    def __init__(self, title: str, games: list, y: int):
        self.title = title
        self.games = games
        self.y = y
        self.col = 0
        self.offset = theme.Tween(0.0, SCROLL_MS)


class HomeScreen(Screen):
    section = 0

    def __init__(self, app):
        Screen.__init__(self, app)
        self.rows = []
        self.row = 0
        self.content_h = 0
        self.vscroll = theme.Tween(0.0, SCROLL_MS + 30)
        self.hero_fade = theme.Tween(1.0, HERO_FADE_MS)
        self._hero_id = ""
        self._hero_veil = None
        self.refresh()

    # --- data -------------------------------------------------------------

    def refresh(self) -> None:
        lib = self.app.library
        keep_title = ""
        keep_id = ""
        if self.rows:
            keep_title = self.rows[self.row].title
            cur = self.current_game()
            if cur is not None:
                keep_id = cur.id
        if not keep_id:
            keep_id = self.initial_focus_id(lib)

        defs = self.row_defs(lib)
        self.rows = []
        y = ROWS_TOP_PAD
        for title, games in defs:
            games = list(games or [])
            if not games:
                continue
            self.rows.append(_Row(title, games, y))
            y += ROW_H
        self.content_h = y
        self.row = 0
        self._restore_focus(keep_title, keep_id)
        for r in self.rows:
            self._scroll_row(r, False)
        self._scroll_rows(False)
        self._hero_id = ""
        self._set_hero(False)

    def row_defs(self, lib) -> list:
        """[(title, games)] top to bottom; empty rows are dropped."""
        return [
            ("Continue playing", lib.recently_played()),
            ("Four-player co-op", lib.games_for_players(4)),
            ("Favorites", lib.favorites()),
            ("All games", lib.all_games()),
        ]

    def initial_focus_id(self, lib) -> str:
        f = lib.home_focus()
        return f.id if f is not None else ""

    def eyebrow(self, g) -> str:
        if self.rows and self.rows[self.row].title == "Continue playing":
            return "Continue playing"
        return "Full cabinet pick" if g.players_max >= 3 else "Featured"

    def _restore_focus(self, title: str, gid: str) -> None:
        if not gid:
            return
        for pass_i in (0, 1):
            for ri, r in enumerate(self.rows):
                if pass_i == 0 and r.title != title:
                    continue
                for gi, g in enumerate(r.games):
                    if g.id == gid:
                        self.row = ri
                        r.col = gi
                        return

    def current_game(self):
        if not self.rows:
            return None
        r = self.rows[self.row]
        if not r.games:
            return None
        return r.games[max(0, min(r.col, len(r.games) - 1))]

    # --- focus and scrolling ---------------------------------------------------

    def _scroll_row(self, r: _Row, animate: bool) -> None:
        view_w = VIEW_RIGHT - VIEW_LEFT
        offset = r.offset.target
        x = r.col * TILE_STEP + offset
        if x < 0:
            offset = -r.col * TILE_STEP
        elif x + TILE_W > view_w:
            offset = view_w - TILE_W - r.col * TILE_STEP
        r.offset.to(offset, animate)

    def _scroll_rows(self, animate: bool) -> None:
        if not self.rows:
            self.vscroll.set(0)
            return
        view_h = theme.SCREEN_H - theme.FOOTER_H - ROWS_Y
        target = -(self.rows[self.row].y - ROWS_TOP_PAD)
        min_y = min(0, view_h - self.content_h)
        target = max(min_y, min(0, target))
        self.vscroll.to(target, animate)

    def _set_hero(self, animate: bool) -> None:
        g = self.current_game()
        gid = g.id if g is not None else ""
        if gid == self._hero_id:
            return
        self._hero_id = gid
        if animate:
            self.hero_fade.set(0.45)
            self.hero_fade.to(1.0)
        else:
            self.hero_fade.set(1.0)

    def _focus_changed(self) -> None:
        self._scroll_row(self.rows[self.row], True)
        self._scroll_rows(True)
        self._set_hero(True)

    def _move_col(self, delta: int) -> None:
        r = self.rows[self.row]
        c = max(0, min(len(r.games) - 1, r.col + delta))
        if c != r.col:
            r.col = c
            self._focus_changed()

    def _move_row(self, delta: int) -> None:
        nr = max(0, min(len(self.rows) - 1, self.row + delta))
        if nr != self.row:
            self.row = nr
            self._focus_changed()

    # --- input -------------------------------------------------------------

    def on_action(self, action: str) -> bool:
        if action in ("prev", "next"):
            step = 1 if action == "next" else -1
            self.app.goto_section((self.section + step) % SECTION_COUNT)
            return True
        if action == "back" and self.section != 0:
            self.app.goto_section(0)
            return True
        if not self.rows:
            return False
        if action == "left":
            self._move_col(-1)
        elif action == "right":
            self._move_col(1)
        elif action == "up":
            self._move_row(-1)
        elif action == "down":
            self._move_row(1)
        elif action in ("accept", "start"):
            g = self.current_game()
            if g is not None:
                self.app.launch(g)
        elif action == "details":
            self.app.open_detail(self.current_game())
        elif action == "favorite":
            g = self.current_game()
            if g is not None:
                self.app.library.set_favorite(g, not g.favorite)
                self.app.request_refresh()
        else:
            return False
        return True

    # --- frame -------------------------------------------------------------

    def update(self, dt_ms: float) -> bool:
        busy = False
        for r in self.rows:
            if r.offset.step(dt_ms):
                busy = True
        if self.vscroll.step(dt_ms):
            busy = True
        if self.hero_fade.step(dt_ms):
            busy = True
        if not busy and self.rows:
            self._warm_neighbors()
        return busy

    def _visible_cols(self, r: _Row, margin: int = 1):
        x0 = -r.offset.value
        first = max(0, int(math.floor((x0 - VIEW_LEFT) / TILE_STEP)) - margin)
        last = min(len(r.games) - 1,
                   int(math.floor((x0 + theme.SCREEN_W - VIEW_LEFT) / TILE_STEP)) + margin)
        return first, last

    def _warm_neighbors(self) -> None:
        """Pre-render a couple of tiles just outside the view (lazy art).

        First the hero for each game one step away (left, right, up, down):
        with art it costs ~75 ms on a Pi 3 (PNG decode + smoothscale), which
        would otherwise land on the frame right after the move. One per call,
        since this runs on idle frames."""
        for g in self._neighbor_games():
            if not tile.is_cached(g, HERO_W, HERO_H, False, HERO_NAME, True):
                tile.warm(g, HERO_W, HERO_H, HERO_NAME, True)
                return
        budget = 2
        for ri in range(max(0, self.row - 1), min(len(self.rows), self.row + 3)):
            r = self.rows[ri]
            first, last = self._visible_cols(r, 2)
            for i in range(first, last + 1):
                g = r.games[i]
                if not tile.is_cached(g, TILE_W, TILE_H, False, TILE_NAME):
                    tile.warm(g, TILE_W, TILE_H, TILE_NAME)
                    budget -= 1
                    if budget <= 0:
                        return

    def first_view_jobs(self) -> list:
        if not self.rows:
            return []
        out = []
        g = self.current_game()
        if g is not None:
            out.append(tile.job(g, HERO_W, HERO_H, False, HERO_NAME, True))
        view_h = theme.SCREEN_H - theme.FOOTER_H - ROWS_Y
        top = -self.vscroll.target
        for ri, r in enumerate(self.rows):
            if r.y + ROW_TILE_Y > top + view_h or r.y + ROW_TILE_Y + TILE_H < top:
                continue
            x0 = -r.offset.target
            first = max(0, int(x0 // TILE_STEP))
            last = min(len(r.games) - 1, int((x0 + VIEW_RIGHT - VIEW_LEFT) // TILE_STEP))
            for i in range(first, last + 1):
                out.append(tile.job(r.games[i], TILE_W, TILE_H, ri == self.row and i == r.col, TILE_NAME))
        return out

    def _neighbor_games(self) -> list:
        """Games that become the hero after one move from the current focus."""
        out = []
        r = self.rows[self.row]
        for gi in (r.col + 1, r.col - 1):
            if 0 <= gi < len(r.games):
                out.append(r.games[gi])
        for ri in (self.row + 1, self.row - 1):
            if 0 <= ri < len(self.rows) and self.rows[ri].games:
                nr = self.rows[ri]
                out.append(nr.games[max(0, min(nr.col, len(nr.games) - 1))])
        return out

    def draw(self, surface) -> None:
        surface.fill(theme.GROUND)
        header.draw(surface, self.app, self.section)
        if not self.rows:
            lines = theme.wrap(EMPTY_TEXT, theme.BODY, 18, 760, 3)
            y = 300
            for ln in lines:
                t = theme.text(ln, theme.BODY, 18, theme.SECONDARY)
                surface.blit(t, ((theme.SCREEN_W - t.get_width()) // 2, y))
                y += theme.font(theme.BODY, 18).get_linesize() + 4
            nxt = header.SECTIONS[(self.section + 1) % SECTION_COUNT]
            hint_bar.draw(surface, self.app, [("next", nxt), ("select", "Menu")])
            return

        g = self.current_game()
        self._draw_hero(surface, g)
        self._draw_info(surface, g)
        self._draw_rows(surface)
        hint_bar.draw(surface, self.app, section_hints(self.section))

    def _draw_hero(self, surface, g) -> None:
        o = theme.RING_OUT
        surface.blit(tile.tile(g, HERO_W, HERO_H, False, HERO_NAME, True), (VIEW_LEFT - o, HERO_Y - o))
        a = self.hero_fade.value
        if a < 1.0:
            if self._hero_veil is None:
                self._hero_veil = pygame.Surface((HERO_W, HERO_H))
                self._hero_veil.fill(theme.GROUND)
            self._hero_veil.set_alpha(int(255 * (1.0 - a)))
            surface.blit(self._hero_veil, (VIEW_LEFT, HERO_Y))

    def _draw_info(self, surface, g) -> None:
        x = INFO_X
        max_w = VIEW_RIGHT - INFO_X
        y = HERO_Y + 8  # cap top of the eyebrow

        eyebrow = self.eyebrow(g).upper()
        t = theme.text(eyebrow, theme.SEMIBOLD, 13, theme.ACCENT, 2)
        surface.blit(t, (x, theme.text_y_for_cap_top(y, theme.SEMIBOLD, 13)))
        y += theme.cap_height(theme.SEMIBOLD, 13) + 18

        size = 58
        for s in (58, 50, 44):
            size = s
            if theme.wrap_fits(g.name, theme.HEADING, s, max_w, 2):
                break
        lines = theme.wrap(g.name, theme.HEADING, size, max_w, 2)
        step = theme.line_step(theme.HEADING, size)
        cap = theme.cap_height(theme.HEADING, size)
        for i, ln in enumerate(lines):
            t = theme.text(ln, theme.HEADING, size, theme.TEXT)
            surface.blit(t, (x, theme.text_y_for_cap_top(y + i * step, theme.HEADING, size)))
        y += (len(lines) - 1) * step + cap + 18

        meta = g.meta_line()
        if meta:
            t = theme.text_fit(meta, theme.BODY, 17, theme.MUTED, max_w)
            surface.blit(t, (x, theme.text_y_for_cap_top(y, theme.BODY, 17)))
            y += theme.cap_height(theme.BODY, 17) + 16

        chips = [(g.players_label(), theme.SECONDARY)]
        if g.playcount > 0:
            chips.append(("Played %d×" % g.playcount, theme.SECONDARY))
        if g.favorite:
            chips.append(("Favorite", theme.ACCENT))
        cx = x
        ch = 0
        for label, fg in chips:
            p = theme.pill(label, theme.SEMIBOLD, 13, fg, theme.RAISED, pad_x=12, pad_y=7)
            surface.blit(p, (cx, y))
            cx += p.get_width() + 8
            ch = p.get_height()
        y += ch + 16

        b1 = button.button(self.app, "accept", "Play", True)
        b2 = button.button(self.app, "details", "Details", False)
        # Keep the buttons on the hero's bottom edge when there is room.
        by = max(y, HERO_Y + HERO_H - b1.get_height())
        surface.blit(b1, (x, by))
        surface.blit(b2, (x + b1.get_width() + 12, by))

    def _draw_rows(self, surface) -> None:
        clip = pygame.Rect(0, ROWS_Y, theme.SCREEN_W, theme.SCREEN_H - theme.FOOTER_H - ROWS_Y)
        old_clip = surface.get_clip()
        surface.set_clip(clip)
        o = theme.RING_OUT
        vy = ROWS_Y + int(round(self.vscroll.value))
        for ri, r in enumerate(self.rows):
            top = vy + r.y
            if top > clip.bottom or top + ROW_TILE_Y + TILE_H + o < clip.top:
                continue
            t = theme.text(r.title, theme.SEMIBOLD, 17, theme.TEXT)
            surface.blit(t, (VIEW_LEFT, top))
            c = theme.text(str(len(r.games)), theme.BODY, 14, theme.MUTED)
            # Align the count's baseline with the title's.
            base = top + theme.font(theme.SEMIBOLD, 17).get_ascent()
            surface.blit(c, (VIEW_LEFT + t.get_width() + 10, theme.text_y_for_baseline(base, theme.BODY, 14)))

            ty = top + ROW_TILE_Y
            sx = VIEW_LEFT + int(round(r.offset.value))
            first, last = self._visible_cols(r, 0)
            focus_i = r.col if ri == self.row else -1
            for i in range(first, last + 1):
                tx = sx + i * TILE_STEP
                if tx + TILE_W + o < 0 or tx - o > theme.SCREEN_W:
                    continue
                if i == focus_i:
                    continue
                surface.blit(tile.tile(r.games[i], TILE_W, TILE_H, False, TILE_NAME), (tx - o, ty - o))
            if first <= focus_i <= last:
                tx = sx + focus_i * TILE_STEP
                surface.blit(tile.tile(r.games[focus_i], TILE_W, TILE_H, True, TILE_NAME), (tx - o, ty - o))
        surface.blit(theme.fade_bottom(theme.SCREEN_W, 20), (0, clip.bottom - 20))
        surface.set_clip(old_clip)
