"""Parser for EmulationStation gamelist.xml files, plus the disk scan for ROMs that
have no gamelist entry."""

from __future__ import annotations

import calendar
import datetime
import math
import os
import re
from typing import Optional

from coinop.library import xmltext
from coinop.library.game import Game

MAX_SCAN_DEPTH = 4

_DIGITS = re.compile(r"\d+")
_INT = re.compile(r"^[+-]?[0-9]+$")


# --- Field parsing -----------------------------------------------------------

def parse_players(raw: str) -> tuple:
    """"1-4", "1–4", "2", "", "1-2 alternating" -> (min, max). Default (1, 1)."""
    numbers = [int(m) for m in _DIGITS.findall(raw or "")]
    if not numbers:
        return (1, 1)
    lo, hi = numbers[0], numbers[-1]
    if hi < lo:
        lo, hi = hi, lo
    lo = min(max(lo, 1), 16)
    hi = min(max(hi, lo), 16)
    return (lo, hi)


def parse_year(raw: str) -> int:
    """"19890101T000000" (or "1989", "1989-01-01") -> 1989. 0 if unknown."""
    s = (raw or "").strip()
    head = s[:4]
    if not re.match(r"^[0-9]{4}$", head):
        return 0
    year = int(head)
    if year < 1900 or year > 2999:
        return 0
    return year


def parse_datetime(raw: str) -> int:
    """"20261115T193000" -> unix seconds, read as UTC. "" or "not-a-date-time" -> 0."""
    s = (raw or "").strip()
    if len(s) < 8 or not re.match(r"^[0-9]{8}", s):
        return 0
    hh, mm, ss = 0, 0, 0
    if len(s) >= 15 and s[8] == "T" and re.match(r"^[0-9]{6}$", s[9:15]):
        hh, mm, ss = int(s[9:11]), int(s[11:13]), int(s[13:15])
    try:
        dt = datetime.datetime(int(s[0:4]), int(s[4:6]), int(s[6:8]), hh, mm, ss)
    except ValueError:
        return 0
    return max(calendar.timegm(dt.timetuple()), 0)


def parse_rating(raw: str) -> float:
    try:
        value = float((raw or "").strip())
    except ValueError:
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return min(max(value, 0.0), 1.0)


def parse_count(raw: str) -> int:
    s = (raw or "").strip()
    if not _INT.match(s):
        return 0
    return max(int(s), 0)


def parse_bool(raw: str) -> bool:
    return (raw or "").strip().lower() in ("true", "1", "yes")


# --- Paths -------------------------------------------------------------------

def resolve_path(raw: str, rom_dir: str, home: str) -> str:
    """"./x" and bare relative paths -> rom_dir/x, "~/x" -> home/x, absolute unchanged."""
    p = (raw or "").strip()
    if not p:
        return ""
    if p == "~":
        return home
    if p.startswith("~/"):
        return os.path.normpath(os.path.join(home, p[2:]))
    if p.startswith("/"):
        return os.path.normpath(p)
    if p.startswith("./"):
        p = p[2:]
    return os.path.normpath(os.path.join(rom_dir, p))


def existing_file(raw: str, rom_dir: str, home: str) -> str:
    p = resolve_path(raw, rom_dir, home)
    if not p or not os.path.isfile(p):
        return ""
    return p


def make_id(system_name: str, rom_dir: str, rom_path: str) -> str:
    """"<system>/<path relative to the ROM dir>" (the file name for flat ROM dirs)."""
    prefix = rom_dir if rom_dir.endswith("/") else rom_dir + "/"
    if rom_path.startswith(prefix):
        rel = rom_path[len(prefix):]
    else:
        rel = os.path.basename(rom_path)
    return system_name + "/" + rel


def _stem(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


# --- Gamelist ----------------------------------------------------------------

def read_entries(xml_path: str) -> list:
    """Every <game> as {field: cleaned text}. <folder> entries are skipped;
    attributes on <game> are ignored. [] if the file is missing or unreadable."""
    if not os.path.isfile(xml_path):
        return []
    root = xmltext.parse_file(xml_path)
    if root is None:
        return []
    candidates = [root] if root.tag == "game" else root.iter("game")
    return [xmltext.child_fields(el) for el in candidates]


def build_game(raw: dict, system_name: str, rom_dir: str, home: str) -> Optional[Game]:
    """Game for one raw entry, or None if it has no path or the ROM is missing."""
    raw_path = raw.get("path", "")
    if not raw_path:
        return None
    rom_path = resolve_path(raw_path, rom_dir, home)
    if not os.path.exists(rom_path):
        return None
    image = existing_file(raw.get("image", ""), rom_dir, home)
    if not image:
        image = existing_file(raw.get("thumbnail", ""), rom_dir, home)
    players_min, players_max = parse_players(raw.get("players", ""))
    return Game(
        id=make_id(system_name, rom_dir, rom_path),
        system=system_name,
        rom_path=rom_path,
        name=raw.get("name", "") or _stem(rom_path),
        desc=raw.get("desc", ""),
        image_path=image,
        marquee_path=existing_file(raw.get("marquee", ""), rom_dir, home),
        video_path=existing_file(raw.get("video", ""), rom_dir, home),
        year=parse_year(raw.get("releasedate", "")),
        developer=raw.get("developer", ""),
        publisher=raw.get("publisher", ""),
        genre=raw.get("genre", ""),
        players_min=players_min,
        players_max=players_max,
        rating=parse_rating(raw.get("rating", "")),
        playcount=parse_count(raw.get("playcount", "")),
        lastplayed=parse_datetime(raw.get("lastplayed", "")),
        favorite=parse_bool(raw.get("favorite", "")),
        hidden=parse_bool(raw.get("hidden", "")),
    )


def parse(xml_path: str, system_name: str, rom_dir: str, home: str) -> list:
    """Games from one gamelist.xml. Missing ROMs dropped; duplicates: first wins."""
    result = []
    seen = set()
    for raw in read_entries(xml_path):
        game = build_game(raw, system_name, rom_dir, home)
        if game is None or game.id in seen:
            continue
        seen.add(game.id)
        result.append(game)
    return result


# --- Disk scan ---------------------------------------------------------------

def matches_extension(file_name: str, extensions: list) -> bool:
    lower = file_name.lower()
    return any(ext and lower.endswith(ext.lower()) for ext in extensions)


def _collect_files(dir_path: str, extensions: list, depth: int, out: list) -> None:
    try:
        entries = sorted(os.listdir(dir_path))
    except OSError:
        return
    subdirs = []
    for name in entries:
        if name.startswith("."):
            continue
        full = os.path.join(dir_path, name)
        if os.path.isdir(full):
            subdirs.append(full)
        elif os.path.isfile(full) and matches_extension(name, extensions):
            out.append(full)
    if depth >= MAX_SCAN_DEPTH:
        return
    for sub in subdirs:
        _collect_files(sub, extensions, depth + 1, out)


def scan_roms(system_name: str, rom_dir: str, extensions: list, known_ids) -> list:
    """Games for ROM files under rom_dir (extensions matched case-insensitively) whose
    id is not in known_ids. Named from the file stem. Hidden files/folders skipped."""
    if not rom_dir or not os.path.isdir(rom_dir):
        return []
    files = []
    _collect_files(rom_dir, extensions, 0, files)
    files.sort()
    result = []
    for rom_path in files:
        game_id = make_id(system_name, rom_dir, rom_path)
        if game_id in known_ids:
            continue
        result.append(Game(id=game_id, system=system_name, rom_path=rom_path, name=_stem(rom_path)))
    return result
