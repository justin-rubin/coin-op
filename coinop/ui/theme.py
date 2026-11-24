"""Colors, layout constants, fonts, cached text and cached shapes for the UI.

Everything that is expensive to make (font.render, antialiased rounded
shapes) is made once and kept in a small LRU cache, so a frame is only fills
and blits.
"""

from __future__ import annotations

import logging
import os
import time
from collections import OrderedDict

import pygame

log = logging.getLogger(__name__)


def rgb(value: str) -> tuple:
    h = value.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a: tuple, b: tuple, t: float) -> tuple:
    """Color a blended toward b by t (0 = a, 1 = b). Used instead of alpha."""
    return (
        int(round(a[0] + (b[0] - a[0]) * t)),
        int(round(a[1] + (b[1] - a[1]) * t)),
        int(round(a[2] + (b[2] - a[2]) * t)),
    )


# Colors (from the mockups, see PLAN.md).
GROUND = rgb("#0D0E12")
SURFACE = rgb("#17191F")
RAISED = rgb("#21242C")
BORDER = rgb("#2A2D36")
TEXT = rgb("#F2EFE8")
SECONDARY = rgb("#C9CBD1")
MUTED = rgb("#9A9DA6")
ACCENT = rgb("#FFB547")
PLAYER_COLORS = (rgb("#E8734A"), rgb("#4FA3D9"), rgb("#E5C14B"), rgb("#7BC47F"))

# Layout, in design pixels (1280x720).
SCREEN_W = 1280
SCREEN_H = 720
SCREEN_SIZE = (SCREEN_W, SCREEN_H)
PAD_X = 48
PAD_TOP = 28
HEADER_H = 44
FOOTER_H = 52
CONTENT_W = SCREEN_W - 2 * PAD_X
CONTENT_RIGHT = SCREEN_W - PAD_X

# Focus ring around tiles: 3 px wide, 4 px away from the tile edge.
RING_WIDTH = 3
RING_GAP = 4
RING_OUT = RING_WIDTH + RING_GAP

# Font roles.
HEADING = "heading"
BODY = "body"
SEMIBOLD = "semibold"

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT_FILES = {
    HEADING: "BigShouldersDisplay-ExtraBold.ttf",
    BODY: "Inter-Regular.ttf",
    SEMIBOLD: "Inter-SemiBold.ttf",
}

# pygame's built-in font (freesansbold) renders about 0.69x the requested
# size, and is much wider than Big Shoulders. These factors make the
# fallback read at roughly the intended size.
FALLBACK_SCALE = {HEADING: 1.18, BODY: 1.32, SEMIBOLD: 1.32}

ELLIPSIS = "…"

_fonts = {}           # (role, size) -> Font
_font_is_fallback = {}  # role -> bool


def _font_path(role: str) -> str:
    name = FONT_FILES.get(role, "")
    path = os.path.join(FONT_DIR, name)
    if os.path.isfile(path):
        return path
    if role == SEMIBOLD:
        alt = os.path.join(FONT_DIR, FONT_FILES[BODY])
        if os.path.isfile(alt):
            return alt
    return ""


def font(role: str, size: int) -> pygame.font.Font:
    key = (role, size)
    f = _fonts.get(key)
    if f is not None:
        return f
    path = _font_path(role)
    f = None
    if path:
        try:
            f = pygame.font.Font(path, size)
            if role == SEMIBOLD and os.path.basename(path) == FONT_FILES[BODY]:
                f.set_bold(True)
            _font_is_fallback[role] = False
        except (pygame.error, OSError) as exc:
            log.warning("could not load font %s: %s", path, exc)
            f = None
    if f is None:
        scaled = max(6, int(round(size * FALLBACK_SCALE.get(role, 1.3))))
        f = pygame.font.Font(None, scaled)
        # freesansbold is already bold; synthetic bold on top only smears it.
        _font_is_fallback[role] = True
    _fonts[key] = f
    return f


def is_fallback(role: str) -> bool:
    if role not in _font_is_fallback:
        font(role, 16)
    return _font_is_fallback.get(role, True)


# --- LRU caches -----------------------------------------------------------------

class LRU(object):
    def __init__(self, limit: int):
        self.limit = limit
        self._d = OrderedDict()

    def get(self, key):
        v = self._d.get(key)
        if v is not None:
            self._d.move_to_end(key)
        return v

    def put(self, key, value):
        self._d[key] = value
        self._d.move_to_end(key)
        while len(self._d) > self.limit:
            self._d.popitem(last=False)
        return value

    def clear(self):
        self._d.clear()

    def __len__(self):
        return len(self._d)


_text_cache = LRU(800)
_shape_cache = LRU(400)


def finish(surf: pygame.Surface) -> pygame.Surface:
    """Prepare a cached, never-modified alpha surface for fast blitting:
    convert_alpha() when a display mode is set, then RLE-encode it.

    RLE matters on the Pi: SDL's per-pixel alpha blitter there runs at about
    4 Mpx/s (12 tiles = ~105 ms), while an RLE-encoded copy copies opaque runs
    and skips transparent ones, blending only the antialiased edges (~2 ms for
    the same tiles). Output is identical. Callers must treat the result as
    read-only: drawing onto an RLE surface forces SDL to decode it again."""
    if pygame.display.get_init() and pygame.display.get_surface() is not None:
        try:
            surf = surf.convert_alpha()
        except pygame.error:
            return surf
    return rle(surf)


def rle(surf: pygame.Surface) -> pygame.Surface:
    """Turn on RLE acceleration for a per-pixel alpha surface (see finish)."""
    try:
        surf.set_alpha(255, pygame.RLEACCEL)
    except pygame.error:
        pass
    return surf


def text(s: str, role: str, size: int, color: tuple, spacing: int = 0) -> pygame.Surface:
    """Rendered text surface, cached by (text, role, size, color, spacing)."""
    key = (s, role, size, tuple(color), spacing)
    surf = _text_cache.get(key)
    if surf is not None:
        return surf
    f = font(role, size)
    if not s:
        surf = pygame.Surface((0, f.get_height()), pygame.SRCALPHA)
    elif spacing == 0:
        surf = f.render(s, True, color)
    else:
        parts = [f.render(ch, True, color) for ch in s]
        w = sum(p.get_width() for p in parts) + spacing * (len(parts) - 1)
        surf = pygame.Surface((max(1, w), f.get_height()), pygame.SRCALPHA)
        x = 0
        for p in parts:
            surf.blit(p, (x, 0))
            x += p.get_width() + spacing
    return _text_cache.put(key, finish(surf))


def text_width(s: str, role: str, size: int, spacing: int = 0) -> int:
    w = font(role, size).size(s)[0]
    if spacing and s:
        w += spacing * (len(s) - 1)
    return w


_layout_cache = LRU(600)


def ellipsize(s: str, role: str, size: int, max_w: int, spacing: int = 0) -> str:
    key = ("ell", s, role, size, max_w, spacing)
    v = _layout_cache.get(key)
    if v is not None:
        return v
    return _layout_cache.put(key, _ellipsize(s, role, size, max_w, spacing))


def _ellipsize(s: str, role: str, size: int, max_w: int, spacing: int = 0) -> str:
    if text_width(s, role, size, spacing) <= max_w:
        return s
    lo, hi = 0, len(s)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if text_width(s[:mid].rstrip() + ELLIPSIS, role, size, spacing) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return s[:lo].rstrip() + ELLIPSIS


def text_fit(s: str, role: str, size: int, color: tuple, max_w: int, spacing: int = 0) -> pygame.Surface:
    return text(ellipsize(s, role, size, max_w, spacing), role, size, color, spacing)


def wrap(s: str, role: str, size: int, max_w: int, max_lines: int) -> list:
    """Greedy word wrap; the last allowed line is ellipsized if text remains.
    Cached, so calling it every frame is cheap."""
    key = ("wrap", s, role, size, max_w, max_lines)
    v = _layout_cache.get(key)
    if v is not None:
        return list(v)
    return list(_layout_cache.put(key, tuple(_wrap(s, role, size, max_w, max_lines))))


def _wrap(s: str, role: str, size: int, max_w: int, max_lines: int) -> list:
    words = s.split()
    lines = []
    cur = ""
    i = 0
    while i < len(words):
        w = words[i]
        trial = w if not cur else cur + " " + w
        if text_width(trial, role, size) <= max_w or not cur:
            cur = trial
            i += 1
        else:
            lines.append(cur)
            cur = ""
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
        cur = ""
    if i < len(words) or cur:
        rest = " ".join(words[i:])
        last = lines[-1] if lines else ""
        lines[-1:] = [ellipsize((last + " " + rest).strip(), role, size, max_w)]
    lines = [ellipsize(ln, role, size, max_w) for ln in lines]
    return lines


def wrap_fits(s: str, role: str, size: int, max_w: int, max_lines: int) -> bool:
    lines = wrap(s, role, size, max_w, max_lines)
    return not any(ln.endswith(ELLIPSIS) for ln in lines) or s.endswith(ELLIPSIS)


def line_step(role: str, size: int) -> int:
    """Line advance for wrapped headings (tighter than the font's linesize)."""
    f = font(role, size)
    if role == HEADING:
        return int(round(f.get_height() * (0.98 if is_fallback(role) else 0.9)))
    return f.get_linesize()


def cap_height(role: str, size: int) -> int:
    key = ("cap", role, size)
    v = _shape_cache.get(key)
    if v is not None:
        return v
    f = font(role, size)
    m = f.metrics("H")
    cap = m[0][3] if m and m[0] else int(size * 0.7)
    return _shape_cache.put(key, cap)


# --- Antialiased shapes -----------------------------------------------------------
# pygame.draw has no antialiasing for filled rounded rects or circles, so masks
# are drawn at SS x size and smoothscaled down once, then tinted with
# BLEND_RGBA_MULT. A tinted shape is cached by size, radius and color.

SS = 4


def _ss_mask(w: int, h: int, radius: int, width: int = 0) -> pygame.Surface:
    key = ("mask", w, h, radius, width)
    m = _shape_cache.get(key)
    if m is not None:
        return m
    # 4x supersampling for small shapes; 2x is plenty (and much cheaper on a
    # Pi) for big ones like the hero and detail art.
    SS = 4 if max(w, h) <= 320 else 2
    big = pygame.Surface((max(1, w * SS), max(1, h * SS)), pygame.SRCALPHA)
    big.fill((255, 255, 255, 0))
    r = min(radius, w // 2, h // 2) * SS
    rect = big.get_rect()
    if width <= 0:
        pygame.draw.rect(big, (255, 255, 255, 255), rect, 0, border_radius=r)
    else:
        pygame.draw.rect(big, (255, 255, 255, 255), rect, 0, border_radius=r)
        bw = width * SS
        inner = rect.inflate(-2 * bw, -2 * bw)
        if inner.width > 0 and inner.height > 0:
            ir = max(0, r - bw)
            pygame.draw.rect(big, (255, 255, 255, 0), inner, 0, border_radius=ir)
    m = pygame.transform.smoothscale(big, (max(1, w), max(1, h)))
    return _shape_cache.put(key, m)


def _tint(mask: pygame.Surface, color: tuple) -> pygame.Surface:
    s = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    c = tuple(color)
    if len(c) == 3:
        c = c + (255,)
    s.fill(c)
    s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return s


def rounded(w: int, h: int, radius: int, color: tuple,
            border: tuple = None, border_width: int = 0) -> pygame.Surface:
    """Filled rounded rect (optionally with an inside border), antialiased, cached."""
    key = ("rr", w, h, radius, tuple(color), tuple(border) if border else None, border_width)
    s = _shape_cache.get(key)
    if s is not None:
        return s
    s = _tint(_ss_mask(w, h, radius), color)
    if border is not None and border_width > 0:
        s.blit(_tint(_ss_mask(w, h, radius, border_width), border), (0, 0))
    return _shape_cache.put(key, finish(s))


def ring(w: int, h: int, radius: int, width: int, color: tuple) -> pygame.Surface:
    key = ("ring", w, h, radius, width, tuple(color))
    s = _shape_cache.get(key)
    if s is not None:
        return s
    s = _tint(_ss_mask(w, h, radius, width), color)
    return _shape_cache.put(key, finish(s))


def clip_rounded(surf: pygame.Surface, radius: int) -> pygame.Surface:
    """Copy of surf with its corners rounded off (alpha), antialiased."""
    w, h = surf.get_size()
    if surf.get_flags() & pygame.SRCALPHA:
        out = surf.copy()   # much cheaper on the Pi than an alpha blit onto an empty surface
    else:
        out = pygame.Surface((w, h), pygame.SRCALPHA)
        out.blit(surf, (0, 0))
    out.blit(_ss_mask(w, h, radius), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return finish(out)


def pill(label: str, role: str, size: int, fg: tuple, bg: tuple,
         pad_x: int = 12, pad_y: int = 4, border: tuple = None, radius: int = -1) -> pygame.Surface:
    """Text on a rounded background, cached."""
    key = ("pill", label, role, size, tuple(fg), tuple(bg) if bg else None, pad_x, pad_y,
           tuple(border) if border else None, radius)
    s = _shape_cache.get(key)
    if s is not None:
        return s
    t = text(label, role, size, fg)
    h = cap_box_height(role, size) + 2 * pad_y
    w = t.get_width() + 2 * pad_x
    r = h // 2 if radius < 0 else radius
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    if bg is not None:
        s.blit(rounded(w, h, r, bg, border, 1 if border else 0), (0, 0))
    blit_text_centered_v(s, t, pad_x, 0, h, role, size)
    return _shape_cache.put(key, finish(s))


def cap_box_height(role: str, size: int) -> int:
    """A text box height that hugs the visible glyphs (caps plus a little)."""
    return cap_height(role, size) + max(4, int(round(size * 0.55)))


def blit_text_centered_v(dest: pygame.Surface, t: pygame.Surface, x: int, top: int, h: int,
                         role: str, size: int) -> None:
    """Blit t so that its cap height is vertically centered in [top, top + h)."""
    f = font(role, size)
    cap = cap_height(role, size)
    # Baseline sits at ascent from the surface top; caps span baseline-cap..baseline.
    y = top + (h - cap) // 2 - (f.get_ascent() - cap)
    dest.blit(t, (x, y))


def text_y_for_cap_top(cap_top: int, role: str, size: int) -> int:
    """Surface y so that the top of capitals lands at cap_top."""
    f = font(role, size)
    return cap_top - (f.get_ascent() - cap_height(role, size))


def text_y_for_baseline(baseline: int, role: str, size: int) -> int:
    return baseline - font(role, size).get_ascent()


# --- Misc ----------------------------------------------------------------------

def clock_text(t=None) -> str:
    if t is None:
        t = time.localtime()
    h = t.tm_hour
    m = t.tm_min
    suffix = "AM" if h < 12 else "PM"
    h = h % 12
    if h == 0:
        h = 12
    return "%d:%02d %s" % (h, m, suffix)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


class Tween(object):
    """A float that eases toward a target over duration_ms, driven by step(dt)."""

    def __init__(self, value: float = 0.0, duration_ms: float = 120.0):
        self.value = float(value)
        self.duration = float(duration_ms)
        self._from = self.value
        self._to = self.value
        self._t = 1.0

    @property
    def target(self) -> float:
        return self._to

    @property
    def active(self) -> bool:
        return self._t < 1.0

    def set(self, value: float) -> None:
        self.value = float(value)
        self._from = self.value
        self._to = self.value
        self._t = 1.0

    def to(self, value: float, animate: bool = True) -> None:
        value = float(value)
        if not animate or self.duration <= 0:
            self.set(value)
            return
        if value == self._to and self.active:
            return
        if value == self.value:
            self.set(value)
            return
        self._from = self.value
        self._to = value
        self._t = 0.0

    def step(self, dt_ms: float) -> bool:
        """Advance; True if the value changed (so a redraw is needed)."""
        if self._t >= 1.0:
            return False
        self._t = min(1.0, self._t + dt_ms / self.duration)
        self.value = self._from + (self._to - self._from) * ease_out_cubic(self._t)
        if self._t >= 1.0:
            self.value = self._to
        return True


def clear_caches() -> None:
    _text_cache.clear()
    _shape_cache.clear()
    _layout_cache.clear()


def fade_bottom(w: int, h: int, color: tuple = GROUND) -> pygame.Surface:
    """Vertical gradient from transparent to color, for the edge of a scrolled
    area so clipped tiles fade out instead of being cut mid-glyph."""
    key = ("fade", w, h, tuple(color))
    s = _shape_cache.get(key)
    if s is not None:
        return s
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for y in range(h):
        a = int(round(255 * ((y + 1) / float(h)) ** 1.4))
        s.fill(tuple(color) + (a,), (0, y, w, 1))
    return _shape_cache.put(key, finish(s))
