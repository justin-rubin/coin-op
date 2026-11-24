"""One game in the library."""

from __future__ import annotations

import zlib
from dataclasses import dataclass

TILE_COLORS = (
    "#E8734A", "#4FA3D9", "#E5C14B", "#7BC47F", "#B58AE0", "#E07A9B",
    "#5CC8C0", "#D9A05B", "#8C93A8", "#E06A6A", "#9CC45A", "#6F9BD9",
)


def hex_to_rgb(value: str) -> tuple:
    h = value.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


TILE_RGB = tuple(hex_to_rgb(c) for c in TILE_COLORS)


def color_for_name(name: str) -> tuple:
    """Stable placeholder tile color for a name (crc32 of the trimmed, lowercased name)."""
    key = (name or "").strip().lower().encode("utf-8")
    return TILE_RGB[zlib.crc32(key) % len(TILE_RGB)]


@dataclass
class Game:
    id: str               # "<system>/<path relative to rom dir>", e.g. "arcade/tmnt.zip"
    system: str
    rom_path: str         # absolute
    name: str
    desc: str = ""
    image_path: str = ""  # absolute, "" if none or missing on disk
    marquee_path: str = ""
    video_path: str = ""
    year: int = 0
    developer: str = ""
    publisher: str = ""
    genre: str = ""
    players_min: int = 1
    players_max: int = 1
    rating: float = 0.0   # 0..1
    playcount: int = 0
    lastplayed: int = 0   # unix seconds UTC, 0 if never
    favorite: bool = False
    hidden: bool = False  # <hidden>true</hidden> in the gamelist (as in EmulationStation)

    @property
    def color(self) -> tuple:
        return color_for_name(self.name)

    def players_label(self) -> str:
        if self.players_max <= 1:
            return "1P"
        if self.players_min == self.players_max:
            return "%dP" % self.players_max
        return "%d–%dP" % (self.players_min, self.players_max)

    def meta_line(self) -> str:
        parts = []
        if self.year > 0:
            parts.append(str(self.year))
        maker = self.developer.strip() or self.publisher.strip()
        if maker:
            parts.append(maker)
        genre = self.genre.strip()
        if genre:
            parts.append(genre)
        return " · ".join(parts)
