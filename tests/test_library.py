from __future__ import annotations

import calendar
import json
import logging
import os

import pytest

from coinop.library import es_systems, gamelist, xmltext
from coinop.library.game import TILE_RGB, Game, color_for_name
from coinop.library.loader import Library, home_from_args, natural_key, resolve_home

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE_HOME = os.path.join(ROOT, "fixtures", "home")


@pytest.fixture(scope="module")
def lib():
    return Library(FIXTURE_HOME, True, "")


def _write_home(tmp_path, arcade_gamelist, roms=("a.zip",)):
    """Minimal home with one arcade system, for malformed-input tests."""
    home = tmp_path / "home"
    etc = home / "etc" / "emulationstation"
    etc.mkdir(parents=True)
    (etc / "es_systems.cfg").write_text(
        "<systemList><system><name>arcade</name><path>~/roms/arcade</path>"
        "<extension>.zip</extension><command>run %ROM%</command></system></systemList>",
        encoding="utf-8",
    )
    rom_dir = home / "roms" / "arcade"
    rom_dir.mkdir(parents=True)
    for r in roms:
        (rom_dir / r).write_bytes(b"")
    if arcade_gamelist is not None:
        (rom_dir / "gamelist.xml").write_bytes(arcade_gamelist)
    return str(home)


# --- Pure parsing -------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("1-4", (1, 4)),
    ("1–4", (1, 4)),
    ("2", (2, 2)),
    ("", (1, 1)),
    ("1-2 alternating", (1, 2)),
    ("1-3", (1, 3)),
    ("unknown", (1, 1)),
    ("4-2", (2, 4)),
    ("0", (1, 1)),
])
def test_parse_players(raw, expected):
    assert gamelist.parse_players(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("19890101T000000", 1989),
    ("1989", 1989),
    ("1989-01-01", 1989),
    ("", 0),
    ("not-a-date-time", 0),
    ("0000", 0),
    ("89", 0),
])
def test_parse_year(raw, expected):
    assert gamelist.parse_year(raw) == expected


def test_parse_datetime():
    want = calendar.timegm((2026, 11, 21, 20, 30, 0, 0, 0, 0))
    assert gamelist.parse_datetime("20261121T203000") == want
    assert gamelist.parse_datetime("20261121") == calendar.timegm((2026, 11, 21, 0, 0, 0, 0, 0, 0))
    assert gamelist.parse_datetime("not-a-date-time") == 0
    assert gamelist.parse_datetime("") == 0
    assert gamelist.parse_datetime("20261340T000000") == 0


def test_parse_scalars():
    assert gamelist.parse_rating("0.9") == pytest.approx(0.9)
    assert gamelist.parse_rating("7") == 1.0
    assert gamelist.parse_rating("nan") == 0.0
    assert gamelist.parse_rating("x") == 0.0
    assert gamelist.parse_count("14") == 14
    assert gamelist.parse_count("-3") == 0
    assert gamelist.parse_count("1_000") == 0
    assert gamelist.parse_bool("true") and gamelist.parse_bool("1") and gamelist.parse_bool(" Yes ")
    assert not gamelist.parse_bool("false") and not gamelist.parse_bool("")


def test_entities():
    assert xmltext.clean("  Tom &amp; Jerry &lt;3 &#65;&#x42; ") == "Tom & Jerry <3 AB"
    assert xmltext.clean("a &bogus; b") == "a &bogus; b"


def test_extensions():
    assert es_systems.parse_extensions(".zip .7z .ZIP") == [".zip", ".7z"]
    assert es_systems.parse_extensions("nes,NES  .fds") == [".nes", ".fds"]


def test_resolve_path():
    assert gamelist.resolve_path("./tmnt.zip", "/r/arcade", "/h") == "/r/arcade/tmnt.zip"
    assert gamelist.resolve_path("tmnt.zip", "/r/arcade", "/h") == "/r/arcade/tmnt.zip"
    assert gamelist.resolve_path("~/x/y.zip", "/r/arcade", "/h") == "/h/x/y.zip"
    assert gamelist.resolve_path("/a/b.zip", "/r/arcade", "/h") == "/a/b.zip"
    assert gamelist.resolve_path("./sub/../c.zip", "/r/arcade", "/h") == "/r/arcade/c.zip"
    assert gamelist.resolve_path("", "/r/arcade", "/h") == ""


def test_home_args_and_env(tmp_path, monkeypatch):
    assert home_from_args(["--x", "--coinop-home=/tmp/h"]) == "/tmp/h"
    assert home_from_args(["--coinop-home", "/tmp/h2"]) == "/tmp/h2"
    assert home_from_args(["--verbose"]) == ""

    env = {"HOME": "/home/pi", "COINOP_HOME": "/tmp/envhome"}
    assert resolve_home(["prog", "--coinop-home=/tmp/arg"], env) == ("/tmp/arg", True)
    assert resolve_home(["prog"], env) == ("/tmp/envhome", True)
    assert resolve_home(["prog"], {"HOME": "/home/pi/"}) == ("/home/pi", False)

    monkeypatch.chdir(tmp_path)
    home, override = resolve_home(["--coinop-home", "rel/home"], {"HOME": "/home/pi"})
    assert home == os.path.join(str(tmp_path), "rel", "home") and override
    assert resolve_home(["--coinop-home=~/x"], {"HOME": "/home/pi"}) == ("/home/pi/x", True)


# --- Game ---------------------------------------------------------------------

def test_game_labels_and_color():
    g = Game(id="a/b.zip", system="a", rom_path="/b.zip", name="B")
    assert g.players_label() == "1P" and g.meta_line() == ""
    g.players_min, g.players_max = 2, 2
    assert g.players_label() == "2P"
    g.players_min, g.players_max = 1, 4
    assert g.players_label() == "1–4P"
    g.year, g.publisher, g.genre = 1981, "Namco", "Shooter"
    assert g.meta_line() == "1981 · Namco · Shooter"
    assert g.color in TILE_RGB
    assert color_for_name("  Galaga ") == color_for_name("galaga")


# --- Fixture library -----------------------------------------------------------

def test_override_reads_home_etc(lib):
    assert lib.override_active
    assert lib.etc_dir() == os.path.join(FIXTURE_HOME, "etc", "emulationstation")
    assert lib.es_systems_path() == os.path.join(FIXTURE_HOME, "etc", "emulationstation", "es_systems.cfg")


def test_systems(lib):
    systems = lib.systems()
    assert [s["name"] for s in systems] == ["arcade", "nes"]
    arcade = lib.system_info("arcade")
    assert arcade["path"] == os.path.join(FIXTURE_HOME, "RetroPie", "roms", "arcade")
    assert arcade["extensions"] == [".zip", ".7z"]
    assert arcade["command"] == "/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ arcade %ROM%"
    assert arcade["fullname"] == "Arcade"
    assert lib.system_info("nope") == {}


def test_game_count_and_sort(lib):
    games = lib.all_games()
    assert len(games) == 19
    keys = [natural_key(g.name) for g in games]
    assert keys == sorted(keys)
    assert natural_key("Game 2") < natural_key("game 10")


def test_tmnt(lib):
    tmnt = lib.game_by_id("arcade/tmnt.zip")
    assert tmnt.name == "Teenage Mutant Ninja Turtles"
    assert tmnt.rom_path == os.path.join(FIXTURE_HOME, "RetroPie", "roms", "arcade", "tmnt.zip")
    assert tmnt.year == 1989
    assert (tmnt.players_min, tmnt.players_max) == (1, 4)
    assert tmnt.players_label() == "1–4P"
    assert tmnt.meta_line() == "1989 · Konami · Beat 'em up"
    assert tmnt.image_path == "" and tmnt.marquee_path == "" and tmnt.video_path == ""
    assert tmnt.playcount == 14 and tmnt.favorite and tmnt.lastplayed > 0
    assert tmnt.rating == pytest.approx(0.9)


def test_fixture_edge_cases(lib):
    simpsons = lib.game_by_id("arcade/simpsons.zip")
    assert (simpsons.players_min, simpsons.players_max) == (1, 4)

    unlisted = lib.game_by_id("arcade/1942.ZIP")
    assert unlisted is not None and unlisted.name == "1942"
    assert (unlisted.players_min, unlisted.players_max, unlisted.year) == (1, 1, 0)
    assert unlisted.meta_line() == ""

    assert lib.game_by_id("arcade/missing.zip") is None
    assert lib.game_by_id("arcade/readme.txt") is None
    assert lib.game_by_id("arcade/images") is None

    digdug = lib.game_by_id("arcade/digdug.zip")
    assert digdug.name == "Dig Dug" and digdug.players_label() == "1P"

    assert "Hawkeye & Vision" in lib.game_by_id("arcade/captaven.zip").desc
    assert lib.game_by_id("arcade/sf2.zip").players_label() == "1–2P"
    galaga = lib.game_by_id("arcade/galaga.zip")
    assert galaga.players_label() == "1P" and galaga.meta_line() == "1981 · Namco · Shooter"
    mspacman = lib.game_by_id("arcade/mspacman.zip")
    assert (mspacman.players_min, mspacman.players_max) == (1, 1)
    smb = lib.game_by_id("nes/smb.nes")
    assert (smb.players_min, smb.players_max) == (1, 2) and smb.year == 1985


def test_queries(lib):
    four = lib.games_for_players(4)
    assert len(four) == 6
    assert four[0].id == "arcade/tmnt.zip"
    assert all(four[i - 1].playcount >= four[i].playcount for i in range(1, len(four)))
    assert len(lib.games_for_players(3)) == 9
    assert len(lib.games_for_players(1)) == 19

    feat = lib.featured()
    assert feat.name == "Teenage Mutant Ninja Turtles"

    recent = lib.recently_played(3)
    assert len(recent) == 3 and recent[0].id == "arcade/tmnt.zip"
    assert len(lib.recently_played()) == 8
    assert len(lib.favorites()) == 3

    queue = lib.attract_queue()
    assert sorted(g.id for g in queue) == sorted(g.id for g in lib.all_games())


def test_empty_library(tmp_path):
    empty = Library(str(tmp_path / "nothing"), True, "")
    assert empty.all_games() == [] and empty.featured() is None and empty.systems() == []


# --- Stats overlay ----------------------------------------------------------------

def test_default_stats_path_under_override_home(tmp_path):
    home = tmp_path / "h"
    home.mkdir()
    lib = Library(str(home), True)
    assert lib.stats_path == os.path.join(str(home), ".config", "coinop", "stats.json")


def test_stats_round_trip(tmp_path):
    stats = str(tmp_path / "deep" / "dir" / "stats.json")
    first = Library(FIXTURE_HOME, True, stats)
    dig = first.game_by_id("arcade/digdug.zip")
    tmnt = first.game_by_id("arcade/tmnt.zip")
    first.record_play(dig)
    first.record_play(dig)
    first.set_favorite(dig, True)
    first.set_favorite(tmnt, False)
    assert dig.playcount == 2 and dig.lastplayed > 0
    assert os.path.isfile(stats)
    assert [n for n in os.listdir(os.path.dirname(stats)) if n != "stats.json"] == []

    with open(stats, encoding="utf-8") as f:
        data = json.load(f)
    assert data["arcade/digdug.zip"] == {"playcount": 2, "lastplayed": dig.lastplayed, "favorite": True}

    second = Library(FIXTURE_HOME, True, stats)
    dig2 = second.game_by_id("arcade/digdug.zip")
    tmnt2 = second.game_by_id("arcade/tmnt.zip")
    assert dig2.playcount == 2 and dig2.favorite
    assert not tmnt2.favorite
    assert tmnt2.playcount == 14
    assert second.recently_played(1)[0].id == "arcade/digdug.zip"
    assert len(second.favorites()) == 3  # tmnt removed, digdug added


def test_stats_overlay_field_by_field(tmp_path):
    stats = tmp_path / "stats.json"
    stats.write_text(json.dumps({"arcade/tmnt.zip": {"favorite": False}, "arcade/galaga.zip": {"playcount": "40"}}))
    lib = Library(FIXTURE_HOME, True, str(stats))
    tmnt = lib.game_by_id("arcade/tmnt.zip")
    assert not tmnt.favorite and tmnt.playcount == 14 and tmnt.lastplayed > 0
    assert lib.game_by_id("arcade/galaga.zip").playcount == 40
    assert lib.featured().id == "arcade/tmnt.zip"


def test_record_play_on_copy_updates_library_instance(tmp_path):
    lib = Library(FIXTURE_HOME, True, str(tmp_path / "s.json"))
    own = lib.game_by_id("arcade/xmen.zip")
    copy = Game(**own.__dict__)
    lib.record_play(copy)
    assert own.playcount == 5 and copy.playcount == 5


def test_corrupt_stats_ignored(tmp_path, caplog):
    stats = tmp_path / "stats.json"
    stats.write_text("{not json")
    with caplog.at_level(logging.WARNING, logger="coinop.library"):
        lib = Library(FIXTURE_HOME, True, str(stats))
    assert len(lib.all_games()) == 19
    assert any("stats" in r.getMessage() for r in caplog.records)


# --- Data layout ------------------------------------------------------------------

def test_user_gamelist_dir_and_unlisted(tmp_path):
    home = _write_home(tmp_path, None, roms=("a.zip", "B.ZIP", ".hidden.zip", "notes.txt"))
    gl_dir = os.path.join(home, ".emulationstation", "gamelists", "arcade")
    os.makedirs(gl_dir)
    with open(os.path.join(gl_dir, "gamelist.xml"), "w") as f:
        f.write("<gameList><game><path>./a.zip</path><name>Alpha</name>"
                "<thumbnail>./thumb.png</thumbnail><image>./nope.png</image></game></gameList>")
    open(os.path.join(home, "roms", "arcade", "thumb.png"), "wb").close()
    lib = Library(home, True, "")
    ids = sorted(g.id for g in lib.all_games())
    assert ids == ["arcade/B.ZIP", "arcade/a.zip"]
    alpha = lib.game_by_id("arcade/a.zip")
    assert alpha.name == "Alpha"
    assert alpha.image_path == os.path.join(home, "roms", "arcade", "thumb.png")
    assert lib.game_by_id("arcade/B.ZIP").name == "B"


def test_user_es_systems_preferred(tmp_path):
    home = _write_home(tmp_path, None)
    user = os.path.join(home, ".emulationstation")
    os.makedirs(user)
    with open(os.path.join(user, "es_systems.cfg"), "w") as f:
        f.write("<systemList><system><name>mine</name><path>~/roms/arcade</path>"
                "<extension>.zip</extension></system></systemList>")
    lib = Library(home, True, "")
    assert [s["name"] for s in lib.systems()] == ["mine"]
    assert lib.all_games()[0].id == "mine/a.zip"


def test_subdirectory_rom_id(tmp_path):
    home = _write_home(tmp_path, None)
    sub = os.path.join(home, "roms", "arcade", "hacks")
    os.makedirs(sub)
    open(os.path.join(sub, "z.zip"), "wb").close()
    lib = Library(home, True, "")
    assert lib.game_by_id("arcade/hacks/z.zip") is not None


# --- Malformed XML ----------------------------------------------------------------

def test_malformed_bare_ampersand_recovers(tmp_path, caplog):
    xml = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<gameList><game><path>./a.zip</path>"
           "<name>Tom & Jerry &eacute;&nbsp;x</name><desc>R&D &amp; more &bogus;</desc>"
           "<players>1-2</players></game></gameList>").encode("utf-8")
    home = _write_home(tmp_path, xml)
    with caplog.at_level(logging.WARNING, logger="coinop.library"):
        lib = Library(home, True, "")
    game = lib.game_by_id("arcade/a.zip")
    assert game.name == "Tom & Jerry é x"
    assert game.desc == "R&D & more &bogus;"
    assert game.players_max == 2
    assert any("recovered" in r.getMessage() for r in caplog.records)


def test_unrecoverable_gamelist_skipped(tmp_path, caplog):
    home = _write_home(tmp_path, b"<gameList><game><path>./a.zip</path><name>A</game>")
    with caplog.at_level(logging.WARNING, logger="coinop.library"):
        lib = Library(home, True, "")
    # The gamelist is skipped, but the ROM still shows up from the disk scan.
    assert [g.id for g in lib.all_games()] == ["arcade/a.zip"]
    assert lib.all_games()[0].name == "a"
    assert any("skipping" in r.getMessage() for r in caplog.records)


def test_hidden_entries_left_out_and_not_rescanned(tmp_path):
    xml = (b"<gameList>"
           b"<game><path>./a.zip</path><name>Shown</name></game>"
           b"<game><path>./b.zip</path><name>Hidden</name><hidden>true</hidden></game>"
           b"</gameList>")
    home = _write_home(tmp_path, xml, roms=("a.zip", "b.zip", "c.zip"))
    lib = Library(home, True, "")
    names = sorted(g.name for g in lib.all_games())
    # b.zip is hidden in the gamelist; c.zip is unlisted and still found by the scan.
    assert names == ["Shown", "c"]


def test_retropie_tools_menu_is_not_games(tmp_path):
    home = tmp_path / "home"
    etc = home / "etc" / "emulationstation"
    etc.mkdir(parents=True)
    (etc / "es_systems.cfg").write_text(
        "<systemList>"
        "<system><name>retropie</name><path>~/roms/retropie</path><extension>.rp .sh</extension>"
        "<command>sudo /home/pi/RetroPie-Setup/retropie_packages.sh retropiemenu launch %ROM%</command></system>"
        "<system><name>nes</name><path>~/roms/nes</path><extension>.nes</extension>"
        "<command>run %ROM%</command></system>"
        "</systemList>", encoding="utf-8")
    for sysname, rom in (("retropie", "wifi.rp"), ("nes", "game.nes")):
        d = home / "roms" / sysname
        d.mkdir(parents=True)
        (d / rom).write_bytes(b"")
    lib = Library(str(home), True, "")
    assert [g.id for g in lib.all_games()] == ["nes/game.nes"]


def test_fixture_untouched_by_tests():
    assert not os.path.exists(os.path.join(FIXTURE_HOME, ".config"))


@pytest.mark.parametrize("genre,expected", [
    ("Beat 'em up", "Beat 'em ups"),
    ("Beat'em Up", "Beat 'em ups"),
    ("Fighting / Versus", "Fighting"),
    ("Platform / Run & Jump", "Platformers"),
    ("Run and gun", "Shooters"),
    ("Sports / Basketball", "Sports"),
    ("Puzzle", "Puzzle & party"),
    ("Compilation", "Compilations"),
    ("Action", "Action"),
    ("Maze", "Action"),
    ("", "More games"),
    ("Something odd", "More games"),
])
def test_category_for(genre, expected):
    from coinop.library.categories import category_for
    assert category_for(genre) == expected


def test_by_category_and_system_cover_every_game_once(lib):
    from coinop.library.categories import order
    ids = sorted(g.id for g in lib.all_games())
    cats = lib.by_category()
    assert [c for c, _ in cats] == [c for c in order() if c in dict(cats)]
    assert all(games for _, games in cats)
    assert sorted(g.id for _, games in cats for g in games) == ids
    systems = lib.by_system()
    assert sorted(g.id for _, games in systems for g in games) == ids
    names = {s["name"]: s["fullname"] for s in lib.systems()}
    assert [t for t, _ in systems] == [names[s["name"]] for s in lib.systems()
                                       if any(g.system == s["name"] for g in lib.all_games())]


def test_home_focus_is_last_played_then_featured(tmp_path):
    lib = Library(FIXTURE_HOME, True, str(tmp_path / "s.json"))
    assert lib.home_focus().id == lib.recently_played(1)[0].id
    lib.record_play(lib.game_by_id("arcade/digdug.zip"))
    assert lib.home_focus().id == "arcade/digdug.zip"
    assert lib.featured().id == "arcade/tmnt.zip"  # featured pick is unchanged
    reopened = Library(FIXTURE_HOME, True, str(tmp_path / "s.json"))
    assert reopened.home_focus().id == "arcade/digdug.zip"  # survives the restart after a game
    for g in lib.all_games():
        g.lastplayed = 0
    assert lib.home_focus().id == lib.featured().id
    assert Library(str(tmp_path / "nothing"), True, "").home_focus() is None
