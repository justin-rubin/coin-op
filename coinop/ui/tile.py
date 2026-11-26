"""Game tiles: a rounded color block (or the scraped image, cover-scaled), the
uppercase name bottom-left, a players badge top-right and an accent focus ring.

A tile is rendered once per (game state, size, focused, style) and reused.
Images are loaded and scaled once per (path, size); nothing here runs per
frame for unchanged content. Callers only ask for tiles they are about to
show, which makes image loading lazy.
"""

from __future__ import annotations

import logging
import os

import pygame

from coinop.ui import theme

log = logging.getLogger(__name__)

MAX_ART_WIDTH = 640

_tile_cache = theme.LRU(400)
_art_cache = theme.LRU(160)   # (path, w, h) -> Surface or False
_raw_cache = theme.LRU(24)    # path -> Surface (downscaled to MAX_ART_WIDTH) or False


def _load_raw(path: str):
    if not path:
        return None
    v = _raw_cache.get(path)
    if v is not None:
        return v or None
    img = False
    if os.path.isfile(path):
        try:
            surf = pygame.image.load(path)
            if pygame.display.get_surface() is not None:
                surf = surf.convert_alpha()
            w, h = surf.get_size()
            if w > MAX_ART_WIDTH:
                nh = max(1, int(round(h * MAX_ART_WIDTH / float(w))))
                surf = _smooth(surf, (MAX_ART_WIDTH, nh))
            img = surf
        except (pygame.error, OSError, ValueError) as exc:
            log.warning("could not load image %s: %s", path, exc)
            img = False
    _raw_cache.put(path, img)
    return img or None


def _smooth(surf: pygame.Surface, size: tuple) -> pygame.Surface:
    if surf.get_bitsize() < 24:
        tmp = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        tmp.blit(surf, (0, 0))
        surf = tmp
    try:
        return pygame.transform.smoothscale(surf, size)
    except (ValueError, pygame.error):
        return pygame.transform.scale(surf, size)


def art(path: str, w: int, h: int):
    """The image at path cover-scaled and center-cropped to w x h, or None."""
    if not path:
        return None
    key = (path, w, h)
    v = _art_cache.get(key)
    if v is not None:
        return v or None
    raw = _load_raw(path)
    out = False
    if raw is not None:
        rw, rh = raw.get_size()
        scale = max(w / float(rw), h / float(rh))
        sw = max(w, int(round(rw * scale)))
        sh = max(h, int(round(rh * scale)))
        scaled = _smooth(raw, (sw, sh))
        # Crop by copying (same offsets the centered blit used): an alpha
        # blit onto an empty surface is ~50x slower on the Pi than a copy.
        crop = pygame.Rect(-((w - sw) // 2), -((h - sh) // 2), w, h)
        out = scaled.subsurface(crop).copy()
    _art_cache.put(key, out)
    return out or None


def has_art(game) -> bool:
    return bool(game.image_path) and _load_raw(game.image_path) is not None


def _state_key(game) -> tuple:
    return (game.id, game.name, game.image_path, game.players_min, game.players_max)


def tile(game, w: int, h: int, focused: bool = False, name_size: int = 21,
         large: bool = False, ring_color: tuple = theme.ACCENT) -> pygame.Surface:
    """Tile surface. It is RING_OUT px larger than (w, h) on every side, so
    blit it at (x - theme.RING_OUT, y - theme.RING_OUT)."""
    key = (_state_key(game), w, h, focused, name_size, large, tuple(ring_color))
    s = _tile_cache.get(key)
    if s is not None:
        return s
    o = theme.RING_OUT
    s = pygame.Surface((w + 2 * o, h + 2 * o), pygame.SRCALPHA)
    s.blit(_body(game, w, h, name_size, large), (o, o))
    if focused:
        rr = (16 if large else 12) + theme.RING_GAP
        s.blit(theme.ring(w + 2 * o, h + 2 * o, rr, theme.RING_WIDTH, ring_color), (0, 0))
    return _tile_cache.put(key, theme.finish(s))


def _body(game, w: int, h: int, name_size: int, large: bool) -> pygame.Surface:
    key = ("body", _state_key(game), w, h, name_size, large)
    s = _tile_cache.get(key)
    if s is not None:
        return s
    radius = 14 if large else 10
    color = tuple(game.color)
    img = art(game.image_path, w, h)
    if img is not None:
        s = img.copy()   # a copy, not an alpha blit onto an empty surface (see art)
    else:
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        s.fill(color)

    name = (game.name or "").upper()
    if large:
        if img is None:
            faded = theme.mix(color, theme.GROUND, 0.45)
            _draw_big_name(s, name, name_size, faded, 26, 16, w - 52, h - 36)
    else:
        pad = 12 if w >= 160 else 9
        if img is not None:
            strip_h = theme.cap_height(theme.HEADING, name_size) + 22
            strip = pygame.Surface((w, strip_h), pygame.SRCALPHA)
            strip.fill(theme.GROUND + (216,))
            s.blit(strip, (0, h - strip_h))
            fg = theme.TEXT
        else:
            fg = theme.GROUND
        size = name_size
        # Shrink one step when that makes the whole name fit; otherwise keep
        # the row's common size and ellipsize.
        small = int(round(size * 0.84))
        if (theme.text_width(name, theme.HEADING, size) > w - 2 * pad
                and theme.text_width(name, theme.HEADING, small) <= w - 2 * pad):
            size = small
        t = theme.text_fit(name, theme.HEADING, size, fg, w - 2 * pad)
        bottom = h - (pad - 2 if w >= 160 else 8)
        s.blit(t, (pad, theme.text_y_for_baseline(bottom, theme.HEADING, size)))

    badge_size = 13 if large else (11 if w >= 160 else 10)
    inset = 14 if large else (8 if w >= 160 else 6)
    b = theme.pill(game.players_label(), theme.SEMIBOLD, badge_size, theme.TEXT, theme.GROUND,
                   pad_x=8, pad_y=4 if large else 3)
    s.blit(b, (w - inset - b.get_width(), inset))
    s = theme.clip_rounded(s, radius)
    return _tile_cache.put(key, s)


def _draw_big_name(s, name, size, color, x, y, max_w, max_h):
    """Big wrapped name, bottom-aligned in the box, shrinking to fit 3 lines."""
    role = theme.HEADING
    while size > 24:
        if theme.wrap_fits(name, role, size, max_w, 3):
            lines = theme.wrap(name, role, size, max_w, 3)
            if len(lines) * theme.line_step(role, size) <= max_h:
                break
        size = int(size * 0.88)
    lines = theme.wrap(name, role, size, max_w, 3)
    step = theme.line_step(role, size)
    baseline = y + max_h
    for i, ln in enumerate(reversed(lines)):
        t = theme.text(ln, role, size, color)
        s.blit(t, (x, theme.text_y_for_baseline(baseline - i * step, role, size)))


def is_cached(game, w, h, focused=False, name_size=21, large=False,
              ring_color: tuple = theme.ACCENT) -> bool:
    key = (_state_key(game), w, h, focused, name_size, large, tuple(ring_color))
    return _tile_cache.get(key) is not None


def warm(game, w, h, name_size=21, large=False) -> None:
    """Render a tile ahead of time (unfocused) so scrolling to it is smooth."""
    tile(game, w, h, False, name_size, large)


def job(game, w, h, focused=False, name_size=21, large=False):
    """A prewarm job (see Screen.first_view_jobs) for one tile."""
    def run() -> bool:
        if is_cached(game, w, h, focused, name_size, large):
            return False
        tile(game, w, h, focused, name_size, large)
        return True
    return run


def clear() -> None:
    _tile_cache.clear()
    _art_cache.clear()
    _raw_cache.clear()
