extends SceneTree
## Headless tests for the library parsers and loader.
## Run: godot --headless --path godot -s res://tests/run_tests.gd -- --coinop-home=fixtures/home
## Exits 1 if any test fails.

const LibraryLoader := preload("res://scripts/library/library_loader.gd")
const GamelistParser := preload("res://scripts/library/gamelist_parser.gd")
const EsSystemsParser := preload("res://scripts/library/es_systems_parser.gd")
const XmlText := preload("res://scripts/library/xml_text.gd")

const DEFAULT_HOME: String = "fixtures/home"
const TEST_STATS_PATH: String = "user://coinop_test_stats.json"

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	var home: String = LibraryLoader.home_from_args(OS.get_cmdline_user_args())
	if home.is_empty():
		home = DEFAULT_HOME
	var loader: LibraryLoader = LibraryLoader.new(home, true, "")
	loader.load_all()
	print("Library home: %s" % loader.home)

	_test_parsers()
	_test_systems(loader)
	_test_games(loader)
	_test_queries(loader)
	_test_stats_overlay(loader.home)

	print("%d passed, %d failed" % [_passed, _failed])
	quit(1 if _failed > 0 else 0)


func _check(test_name: String, ok: bool, detail: String = "") -> void:
	if ok:
		_passed += 1
		print("PASS  %s" % test_name)
	else:
		_failed += 1
		if detail.is_empty():
			print("FAIL  %s" % test_name)
		else:
			print("FAIL  %s  (%s)" % [test_name, detail])


func _find(loader: LibraryLoader, id: String) -> CoinGame:
	return loader.game_by_id(id)


# --- Pure parser functions ---------------------------------------------------

func _test_parsers() -> void:
	var cases: Dictionary = {
		"1-4": Vector2i(1, 4),
		"1–4": Vector2i(1, 4),
		"2": Vector2i(2, 2),
		"": Vector2i(1, 1),
		"1-2 alternating": Vector2i(1, 2),
		"1-3": Vector2i(1, 3),
		"unknown": Vector2i(1, 1),
	}
	for raw: String in cases.keys():
		var got: Vector2i = GamelistParser.parse_players(raw)
		_check("players \"%s\"" % raw, got == cases[raw], "got %s" % got)

	_check("year 19890101T000000", GamelistParser.parse_year("19890101T000000") == 1989)
	_check("year 1989", GamelistParser.parse_year("1989") == 1989)
	_check("year empty", GamelistParser.parse_year("") == 0)
	_check("year garbage", GamelistParser.parse_year("not-a-date-time") == 0)

	var expected: int = Time.get_unix_time_from_datetime_string("2026-11-21T20:30:00")
	var got_time: int = GamelistParser.parse_datetime("20261121T203000")
	_check("lastplayed 20261121T203000", got_time == expected and got_time > 0, "got %d want %d" % [got_time, expected])
	_check("lastplayed not-a-date-time", GamelistParser.parse_datetime("not-a-date-time") == 0)
	_check("lastplayed empty", GamelistParser.parse_datetime("") == 0)

	_check("entities", XmlText.clean("  Tom &amp; Jerry &lt;3 &#65;&#x42; ") == "Tom & Jerry <3 AB")
	_check("extensions", EsSystemsParser.parse_extensions(".zip .7z .ZIP") == PackedStringArray([".zip", ".7z"]))
	_check("resolve ./", GamelistParser.resolve_path("./tmnt.zip", "/r/arcade", "/h") == "/r/arcade/tmnt.zip")
	_check("resolve ~/", GamelistParser.resolve_path("~/x/y.zip", "/r/arcade", "/h") == "/h/x/y.zip")
	_check("resolve absolute", GamelistParser.resolve_path("/a/b.zip", "/r/arcade", "/h") == "/a/b.zip")
	_check("home arg =", LibraryLoader.home_from_args(PackedStringArray(["--x", "--coinop-home=/tmp/h"])) == "/tmp/h")
	_check("home arg split", LibraryLoader.home_from_args(PackedStringArray(["--coinop-home", "/tmp/h2"])) == "/tmp/h2")
	_check("home arg absent", LibraryLoader.home_from_args(PackedStringArray(["--verbose"])) == "")


# --- es_systems.cfg ------------------------------------------------------------

func _test_systems(loader: LibraryLoader) -> void:
	var systems: Array[Dictionary] = loader.systems()
	_check("system count is 2", systems.size() == 2, "got %d" % systems.size())
	var arcade: Dictionary = loader.system_info("arcade")
	_check("arcade system present", not arcade.is_empty())
	if arcade.is_empty():
		return
	_check("arcade path expanded", str(arcade["path"]) == loader.home.path_join("RetroPie/roms/arcade"), str(arcade["path"]))
	_check("arcade extensions", arcade["extensions"] == PackedStringArray([".zip", ".7z"]), str(arcade["extensions"]))
	_check("arcade command", str(arcade["command"]) == "/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ arcade %ROM%")
	_check("arcade fullname", str(arcade["fullname"]) == "Arcade")
	_check("unknown system is empty", loader.system_info("nope").is_empty())


# --- Games -----------------------------------------------------------------------

func _test_games(loader: LibraryLoader) -> void:
	var games: Array[CoinGame] = loader.all_games()
	# 16 arcade entries + 1942.ZIP with no entry + 2 nes. missing.zip and the duplicate are dropped.
	_check("game count is 19", games.size() == 19, "got %d" % games.size())

	var sorted: bool = true
	for i: int in range(1, games.size()):
		if games[i - 1].name.naturalnocasecmp_to(games[i].name) > 0:
			sorted = false
	_check("all_games sorted by name", sorted)

	var tmnt: CoinGame = _find(loader, "arcade/tmnt.zip")
	_check("tmnt present", tmnt != null)
	if tmnt != null:
		_check("tmnt name", tmnt.name == "Teenage Mutant Ninja Turtles")
		_check("tmnt rom_path absolute", tmnt.rom_path == loader.home.path_join("RetroPie/roms/arcade/tmnt.zip"), tmnt.rom_path)
		_check("tmnt year", tmnt.year == 1989)
		_check("tmnt players 1-4", tmnt.players_min == 1 and tmnt.players_max == 4)
		_check("tmnt players_label", tmnt.players_label() == "1–4P", tmnt.players_label())
		_check("tmnt meta_line", tmnt.meta_line() == "1989 · Konami · Beat 'em up", tmnt.meta_line())
		_check("tmnt missing art is empty", tmnt.image_path == "" and tmnt.marquee_path == "" and tmnt.video_path == "")
		_check("tmnt stats from gamelist", tmnt.playcount == 14 and tmnt.favorite and tmnt.lastplayed > 0)
		_check("tmnt rating", is_equal_approx(tmnt.rating, 0.9))
		_check("color stable", tmnt.color == CoinGame.color_for_name("Teenage Mutant Ninja Turtles"))
		var in_palette: bool = false
		for hex: String in CoinGame.TILE_COLORS:
			if Color(hex) == tmnt.color:
				in_palette = true
		_check("color from palette", in_palette)

	var simpsons: CoinGame = _find(loader, "arcade/simpsons.zip")
	_check("en dash players", simpsons != null and simpsons.players_max == 4 and simpsons.players_min == 1)

	var unlisted: CoinGame = _find(loader, "arcade/1942.ZIP")
	_check("ROM without gamelist entry appears", unlisted != null)
	if unlisted != null:
		_check("unlisted named from stem", unlisted.name == "1942", unlisted.name)
		_check("unlisted defaults", unlisted.players_min == 1 and unlisted.players_max == 1 and unlisted.year == 0)
		_check("unlisted meta_line empty", unlisted.meta_line() == "")

	_check("entry with missing ROM dropped", _find(loader, "arcade/missing.zip") == null)
	_check("non-ROM file ignored", _find(loader, "arcade/readme.txt") == null)
	var digdug: CoinGame = _find(loader, "arcade/digdug.zip")
	_check("duplicate entry: first wins", digdug != null and digdug.name == "Dig Dug")
	_check("missing players tag defaults to 1", digdug != null and digdug.players_label() == "1P")

	var captaven: CoinGame = _find(loader, "arcade/captaven.zip")
	_check("&amp; decoded", captaven != null and captaven.desc.find("Hawkeye & Vision") != -1)

	var sf2: CoinGame = _find(loader, "arcade/sf2.zip")
	_check("~/ gamelist path resolved", sf2 != null and sf2.players_label() == "1–2P")

	var galaga: CoinGame = _find(loader, "arcade/galaga.zip")
	_check("galaga 1P", galaga != null and galaga.players_label() == "1P")
	_check("meta_line publisher fallback", galaga != null and galaga.meta_line() == "1981 · Namco · Shooter")

	var mspacman: CoinGame = _find(loader, "arcade/mspacman.zip")
	_check("empty players tag", mspacman != null and mspacman.players_min == 1 and mspacman.players_max == 1)

	var smb: CoinGame = _find(loader, "nes/smb.nes")
	_check("nes alternating players", smb != null and smb.players_min == 1 and smb.players_max == 2)
	_check("nes year", smb != null and smb.year == 1985)

	var two := CoinGame.new()
	two.players_min = 2
	two.players_max = 2
	_check("players_label 2P", two.players_label() == "2P")


# --- Queries -----------------------------------------------------------------

func _test_queries(loader: LibraryLoader) -> void:
	var four: Array[CoinGame] = loader.games_for_players(4)
	_check("games_for_players(4) count is 6", four.size() == 6, "got %d" % four.size())
	_check("games_for_players(4) most played first", not four.is_empty() and four[0].id == "arcade/tmnt.zip")
	var ordered: bool = true
	for i: int in range(1, four.size()):
		if four[i - 1].playcount < four[i].playcount:
			ordered = false
	_check("games_for_players(4) ordered by playcount", ordered)
	_check("games_for_players(3) count is 9", loader.games_for_players(3).size() == 9)
	_check("games_for_players(1) is everything", loader.games_for_players(1).size() == loader.all_games().size())

	var feat: CoinGame = loader.featured()
	_check("featured is 3+ players", feat != null and feat.players_max >= 3)
	_check("featured is most played 3+", feat != null and feat.id == "arcade/tmnt.zip")

	var recent: Array[CoinGame] = loader.recently_played(3)
	_check("recently_played limit", recent.size() == 3)
	_check("recently_played newest first", not recent.is_empty() and recent[0].id == "arcade/tmnt.zip")
	_check("recently_played all", loader.recently_played().size() == 8, "got %d" % loader.recently_played().size())

	_check("favorites count is 3", loader.favorites().size() == 3)
	var queue: Array[CoinGame] = loader.attract_queue()
	_check("attract_queue has every game", queue.size() == loader.all_games().size())

	var empty: LibraryLoader = LibraryLoader.new("fixtures/does-not-exist", true, "")
	empty.load_all()
	_check("empty library featured is null", empty.featured() == null and empty.all_games().is_empty())


# --- Stats overlay -----------------------------------------------------------

func _test_stats_overlay(home: String) -> void:
	if FileAccess.file_exists(TEST_STATS_PATH):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(TEST_STATS_PATH))

	var first: LibraryLoader = LibraryLoader.new(home, true, TEST_STATS_PATH)
	first.load_all()
	var dig: CoinGame = first.game_by_id("arcade/digdug.zip")
	var tmnt: CoinGame = first.game_by_id("arcade/tmnt.zip")
	if dig == null or tmnt == null:
		_check("stats overlay setup", false, "fixture games missing")
		return
	first.record_play(dig)
	first.record_play(dig)
	first.set_favorite(dig, true)
	first.set_favorite(tmnt, false)
	_check("record_play updates game", dig.playcount == 2 and dig.lastplayed > 0)
	_check("stats file written", FileAccess.file_exists(TEST_STATS_PATH))

	var second: LibraryLoader = LibraryLoader.new(home, true, TEST_STATS_PATH)
	second.load_all()
	var dig2: CoinGame = second.game_by_id("arcade/digdug.zip")
	var tmnt2: CoinGame = second.game_by_id("arcade/tmnt.zip")
	_check("overlay playcount wins", dig2 != null and dig2.playcount == 2)
	_check("overlay favorite wins", dig2 != null and dig2.favorite)
	_check("overlay can clear gamelist favorite", tmnt2 != null and not tmnt2.favorite)
	_check("overlay keeps gamelist playcount", tmnt2 != null and tmnt2.playcount == 14)
	_check("recently_played sees overlay", not second.recently_played(1).is_empty() and second.recently_played(1)[0].id == "arcade/digdug.zip")

	DirAccess.remove_absolute(ProjectSettings.globalize_path(TEST_STATS_PATH))
