"""The game library: EmulationStation's es_systems.cfg and gamelists, ROMs on disk,
and the COIN·OP stats overlay (play counts, last played, favorites).

COIN·OP never writes EmulationStation's files; stats live in their own JSON file.
"""

from __future__ import annotations

import json
import logging
import os
import random
import re
import sys
import tempfile
import time
from typing import Optional

from coinop.library import categories, es_systems, gamelist
from coinop.library.game import Game

log = logging.getLogger("coinop.library")

HOME_ARG = "--coinop-home"
HOME_ENV = "COINOP_HOME"
SYSTEM_ETC_DIR = "/etc/emulationstation"
STATS_REL_PATH = os.path.join(".config", "coinop", "stats.json")

_NATURAL = re.compile(r"(\d+)")


# --- Home resolution ---------------------------------------------------------

def _unquote(s: str) -> str:
    t = (s or "").strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in ("'", '"'):
        t = t[1:-1]
    return t


def _strip_trailing_slash(p: str) -> str:
    while len(p) > 1 and p.endswith("/"):
        p = p[:-1]
    return p


def real_home(environ: dict = None) -> str:
    env = os.environ if environ is None else environ
    h = env.get("HOME", "") or env.get("USERPROFILE", "")
    if not h:
        h = os.path.expanduser("~")
    return _strip_trailing_slash(h)


def absolutize(path: str, environ: dict = None) -> str:
    """Absolute paths normalized, "~" expanded against the real home, anything else
    relative to the current directory."""
    p = _unquote(path)
    if p == "~":
        return real_home(environ)
    if p.startswith("~/"):
        p = os.path.join(real_home(environ), p[2:])
    return _strip_trailing_slash(os.path.abspath(p))


def home_from_args(argv: list) -> str:
    """Path from "--coinop-home=<path>" or "--coinop-home <path>", "" if absent."""
    prefix = HOME_ARG + "="
    args = list(argv or [])
    for i, arg in enumerate(args):
        if arg.startswith(prefix):
            return _unquote(arg[len(prefix):])
        if arg == HOME_ARG and i + 1 < len(args):
            return _unquote(args[i + 1])
    return ""


def resolve_home(argv: list, environ: dict) -> tuple:
    """(home_path, override_active). Order: --coinop-home, env COINOP_HOME, real home."""
    env = os.environ if environ is None else environ
    from_args = home_from_args(argv)
    if from_args:
        return (absolutize(from_args, env), True)
    from_env = (env.get(HOME_ENV, "") or "").strip()
    if from_env:
        return (absolutize(from_env, env), True)
    return (real_home(env), False)


# --- Sorting -----------------------------------------------------------------

def natural_key(text: str) -> tuple:
    """Case-insensitive natural order: "Game 2" < "Game 10"; numbers before letters."""
    parts = []
    for piece in _NATURAL.split((text or "").lower()):
        if not piece:
            continue
        if piece.isdigit():
            parts.append((0, int(piece), piece))
        else:
            parts.append((1, 0, piece))
    return tuple(parts)


def _name_key(game: Game) -> tuple:
    return (natural_key(game.name), game.id)


def _most_played_key(game: Game) -> tuple:
    return (-game.playcount, -game.lastplayed, _name_key(game))


def _recent_key(game: Game) -> tuple:
    return (-game.lastplayed, _name_key(game))


# --- Value coercion for the stats file ----------------------------------------

def _to_int(v) -> int:
    if isinstance(v, bool):
        return 1 if v else 0
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v) if v == v and v not in (float("inf"), float("-inf")) else 0
    if isinstance(v, str):
        s = v.strip()
        try:
            return int(s)
        except ValueError:
            try:
                return int(float(s))
            except (ValueError, OverflowError):
                return 0
    return 0


def _to_bool(v) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes")
    return False


# --- Library -----------------------------------------------------------------

# es_systems entries that hold tools, not games: RetroPie's own menu (Audio,
# Bluetooth, WiFi, RetroPie Setup, ...). Those stay reachable through
# "Quit to EmulationStation".
TOOL_SYSTEMS = frozenset(["retropie"])

class _KnownIds(object):
    """`in` over the library's ids plus one system's hidden ids, for scan_roms."""

    def __init__(self, by_id: dict, hidden: set):
        self.by_id = by_id
        self.hidden = hidden

    def __contains__(self, game_id) -> bool:
        return game_id in self.by_id or game_id in self.hidden


class Library:
    def __init__(self, home: str = None, override_active: bool = None, stats_path: str = None):
        if home is None:
            resolved_home, resolved_override = resolve_home(sys.argv, os.environ)
            self.home = resolved_home
            self.override_active = resolved_override if override_active is None else bool(override_active)
        else:
            self.home = absolutize(home)
            if override_active is None:
                # An explicit home that is not the real home behaves like --coinop-home.
                override_active = self.home != absolutize(real_home())
            self.override_active = bool(override_active)
        if stats_path is None:
            base = self.home if self.override_active else real_home()
            stats_path = os.path.join(base, STATS_REL_PATH)
        elif stats_path:
            stats_path = absolutize(stats_path)
        self.stats_path = stats_path

        self._systems = []
        self._system_by_name = {}
        self._games = []
        self._game_by_id = {}
        self._stats = {}
        self.reload()

    # --- Where ES keeps its files ---

    def etc_dir(self) -> str:
        if self.override_active:
            return os.path.join(self.home, "etc", "emulationstation")
        return SYSTEM_ETC_DIR

    def user_es_dir(self) -> str:
        return os.path.join(self.home, ".emulationstation")

    def es_systems_path(self) -> str:
        user_cfg = os.path.join(self.user_es_dir(), "es_systems.cfg")
        if os.path.isfile(user_cfg):
            return user_cfg
        return os.path.join(self.etc_dir(), "es_systems.cfg")

    def gamelist_path(self, system_name: str, rom_dir: str) -> str:
        candidates = [
            os.path.join(rom_dir, "gamelist.xml"),
            os.path.join(self.user_es_dir(), "gamelists", system_name, "gamelist.xml"),
            os.path.join(self.etc_dir(), "gamelists", system_name, "gamelist.xml"),
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
        return ""

    # --- Loading ---

    def reload(self) -> None:
        cfg = self.es_systems_path()
        self._systems = es_systems.parse(cfg, self.home)
        if not self._systems:
            log.warning("no systems found in %s", cfg)
        self._system_by_name = {s["name"]: s for s in self._systems}

        self._games = []
        self._game_by_id = {}
        for sys_info in self._systems:
            name = sys_info["name"]
            if name in TOOL_SYSTEMS:
                continue
            rom_dir = sys_info["path"]
            list_path = self.gamelist_path(name, rom_dir)
            hidden_ids = set()
            if list_path:
                for game in gamelist.parse(list_path, name, rom_dir, self.home):
                    if game.hidden:
                        hidden_ids.add(game.id)
                    else:
                        self._add_game(game)
            # Hidden entries count as known so the disk scan does not re-add them.
            known = _KnownIds(self._game_by_id, hidden_ids)
            for game in gamelist.scan_roms(name, rom_dir, sys_info["extensions"], known):
                self._add_game(game)

        self._load_stats()
        for game in self._games:
            self._apply_stats(game)
        self._games.sort(key=_name_key)
        log.info("library home %s: %d systems, %d games", self.home, len(self._systems), len(self._games))

    def _add_game(self, game: Game) -> None:
        if game.id in self._game_by_id:
            return
        self._game_by_id[game.id] = game
        self._games.append(game)

    # --- Queries ---

    def systems(self) -> list:
        return list(self._systems)

    def system_info(self, name: str) -> dict:
        return self._system_by_name.get(name, {})

    def game_by_id(self, game_id: str) -> Optional[Game]:
        return self._game_by_id.get(game_id)

    def all_games(self) -> list:
        return list(self._games)

    def games_for_players(self, n: int) -> list:
        return sorted((g for g in self._games if g.players_max >= n), key=_most_played_key)

    def recently_played(self, limit: int = 12) -> list:
        out = sorted((g for g in self._games if g.lastplayed > 0), key=_recent_key)
        if limit is not None and limit >= 0:
            out = out[:limit]
        return out

    def favorites(self) -> list:
        return [g for g in self._games if g.favorite]

    def by_category(self) -> list:
        """[(category, games)] in categories.order(), empty categories left out,
        games by name. Every game lands in exactly one category."""
        groups = {}
        for g in self._games:
            groups.setdefault(categories.category_for(g.genre), []).append(g)
        return [(name, groups[name]) for name in categories.order() if name in groups]

    def by_system(self) -> list:
        """[(system fullname, games)] in es_systems.cfg order, empty systems left out."""
        groups = {}
        for g in self._games:
            groups.setdefault(g.system, []).append(g)
        out = []
        for s in self._systems:
            if s["name"] in groups:
                out.append((s["fullname"] or s["name"], groups[s["name"]]))
        return out

    def featured(self):
        if not self._games:
            return None
        group = self.games_for_players(3)
        if group:
            return group[0]
        return sorted(self._games, key=_most_played_key)[0]

    def home_focus(self):
        """The game Home opens on: the most recently played one (first in
        Continue playing), else the featured pick. COIN·OP restarts after every
        game on the Pi, so this is also where you land when you quit a game."""
        recent = self.recently_played(limit=1)
        if recent:
            return recent[0]
        return self.featured()

    def attract_queue(self) -> list:
        with_art = [g for g in self._games if g.image_path]
        without_art = [g for g in self._games if not g.image_path]
        random.shuffle(with_art)
        random.shuffle(without_art)
        return with_art + without_art

    # --- Stats overlay ---

    def set_favorite(self, game, value: bool) -> None:
        if game is None:
            return
        for target in self._targets(game):
            target.favorite = bool(value)
        self._remember(game)
        self.save_stats()

    def record_play(self, game) -> None:
        if game is None:
            return
        now = int(time.time())
        count = game.playcount + 1
        for target in self._targets(game):
            target.playcount = count
            target.lastplayed = now
        self._remember(game)
        self.save_stats()

    def _targets(self, game) -> list:
        """The passed object plus the library's own instance with the same id."""
        out = [game]
        own = self._game_by_id.get(game.id)
        if own is not None and own is not game:
            out.append(own)
        return out

    def _remember(self, game) -> None:
        self._stats[game.id] = {
            "playcount": int(game.playcount),
            "lastplayed": int(game.lastplayed),
            "favorite": bool(game.favorite),
        }

    def _load_stats(self) -> None:
        self._stats = {}
        if not self.stats_path or not os.path.isfile(self.stats_path):
            return
        try:
            with open(self.stats_path, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            log.warning("cannot read stats %s: %s", self.stats_path, e)
            return
        if not text.strip():
            return
        try:
            data = json.loads(text)
        except ValueError as e:
            log.warning("ignoring unreadable stats %s: %s", self.stats_path, e)
            return
        if not isinstance(data, dict):
            log.warning("ignoring unreadable stats %s: not an object", self.stats_path)
            return
        for key, entry in data.items():
            if isinstance(entry, dict):
                self._stats[str(key)] = entry

    def _apply_stats(self, game: Game) -> None:
        """Overlay values win over gamelist values, field by field, once present."""
        entry = self._stats.get(game.id)
        if not entry:
            return
        if "playcount" in entry:
            game.playcount = max(_to_int(entry["playcount"]), 0)
        if "lastplayed" in entry:
            game.lastplayed = max(_to_int(entry["lastplayed"]), 0)
        if "favorite" in entry:
            game.favorite = _to_bool(entry["favorite"])

    def save_stats(self) -> None:
        """Atomic write (temp file in the same directory, then os.replace)."""
        if not self.stats_path:
            return
        directory = os.path.dirname(self.stats_path) or "."
        tmp_path = ""
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(prefix=".stats-", suffix=".tmp", dir=directory)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._stats, f, indent=2, sort_keys=True)
                f.write("\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.stats_path)
            tmp_path = ""
        except OSError as e:
            log.warning("cannot write stats %s: %s", self.stats_path, e)
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
