extends RefCounted
## All of the Library's loading and query logic, in a plain class so the headless
## tests can use it without autoloads. The Library autoload wraps one of these.

const EsSystemsParser := preload("res://scripts/library/es_systems_parser.gd")
const GamelistParser := preload("res://scripts/library/gamelist_parser.gd")

const HOME_ARG: String = "--coinop-home"
const HOME_ENV: String = "COINOP_HOME"
const SYSTEM_ETC_DIR: String = "/etc/emulationstation"
const DEFAULT_STATS_PATH: String = "user://stats.json"

var home: String = ""
## True when the home came from --coinop-home or COINOP_HOME. ES's /etc files are then
## read from <home>/etc/emulationstation instead.
var override_active: bool = false
## Where the stats overlay is read from and written to. "" disables persistence.
var stats_path: String = DEFAULT_STATS_PATH

var _systems: Array[Dictionary] = []
var _system_by_name: Dictionary = {}
var _games: Array[CoinGame] = []      # sorted by name
var _game_by_id: Dictionary = {}
var _stats: Dictionary = {}           # id -> {playcount, lastplayed, favorite}


## p_home "" means resolve from the command line / environment (see resolve_home()).
func _init(p_home: String = "", p_override: bool = false, p_stats_path: String = DEFAULT_STATS_PATH) -> void:
	stats_path = p_stats_path
	if p_home.is_empty():
		var resolved: Dictionary = resolve_home()
		home = str(resolved["home"])
		override_active = bool(resolved["override"])
	else:
		home = absolutize(p_home)
		override_active = p_override


# --- Home resolution -------------------------------------------------------

## {home: String, override: bool}. Order: --coinop-home=<path> (user args, then all
## args), env COINOP_HOME, real home.
static func resolve_home() -> Dictionary:
	var from_args: String = home_from_args(OS.get_cmdline_user_args())
	if from_args.is_empty():
		from_args = home_from_args(OS.get_cmdline_args())
	if not from_args.is_empty():
		return {"home": absolutize(from_args), "override": true}
	var from_env: String = OS.get_environment(HOME_ENV).strip_edges()
	if not from_env.is_empty():
		return {"home": absolutize(from_env), "override": true}
	return {"home": real_home(), "override": false}


## Finds "--coinop-home=<path>" (or "--coinop-home <path>") in args. "" if absent.
static func home_from_args(args: PackedStringArray) -> String:
	var prefix: String = HOME_ARG + "="
	for i: int in range(args.size()):
		var arg: String = args[i]
		if arg.begins_with(prefix):
			return _unquote(arg.substr(prefix.length()))
		if arg == HOME_ARG and i + 1 < args.size():
			return _unquote(args[i + 1])
	return ""


static func real_home() -> String:
	var h: String = OS.get_environment("HOME")
	if h.is_empty():
		h = OS.get_environment("USERPROFILE")
	return _strip_trailing_slash(h)


## Absolute paths unchanged, "~" expanded, anything else relative to the project dir.
static func absolutize(path: String) -> String:
	var p: String = _unquote(path)
	if p == "~":
		return real_home()
	if p.begins_with("~/"):
		return _strip_trailing_slash(real_home().path_join(p.substr(2)).simplify_path())
	if p.begins_with("res://") or p.begins_with("user://"):
		return _strip_trailing_slash(ProjectSettings.globalize_path(p))
	if p.is_absolute_path():
		return _strip_trailing_slash(p.simplify_path())
	return _strip_trailing_slash(project_dir().path_join(p).simplify_path())


## The project directory on disk. In an export, the executable's directory.
static func project_dir() -> String:
	var base: String = ProjectSettings.globalize_path("res://")
	if base.is_empty() or base.begins_with("res://"):
		base = OS.get_executable_path().get_base_dir()
	return _strip_trailing_slash(base)


static func _unquote(s: String) -> String:
	var t: String = s.strip_edges()
	if t.length() >= 2 and ((t.begins_with("\"") and t.ends_with("\"")) or (t.begins_with("'") and t.ends_with("'"))):
		t = t.substr(1, t.length() - 2)
	return t


static func _strip_trailing_slash(p: String) -> String:
	var t: String = p
	while t.length() > 1 and t.ends_with("/"):
		t = t.substr(0, t.length() - 1)
	return t


# --- Where ES keeps its files ----------------------------------------------

func etc_dir() -> String:
	if override_active:
		return home.path_join("etc/emulationstation")
	return SYSTEM_ETC_DIR


func user_es_dir() -> String:
	return home.path_join(".emulationstation")


## ~/.emulationstation/es_systems.cfg if present, else <etc>/es_systems.cfg.
func es_systems_path() -> String:
	var user_cfg: String = user_es_dir().path_join("es_systems.cfg")
	if FileAccess.file_exists(user_cfg):
		return user_cfg
	return etc_dir().path_join("es_systems.cfg")


## First existing gamelist for a system, "" if none.
func gamelist_path(system_name: String, rom_dir: String) -> String:
	var candidates: PackedStringArray = PackedStringArray([
		rom_dir.path_join("gamelist.xml"),
		user_es_dir().path_join("gamelists").path_join(system_name).path_join("gamelist.xml"),
		etc_dir().path_join("gamelists").path_join(system_name).path_join("gamelist.xml"),
	])
	for c: String in candidates:
		if FileAccess.file_exists(c):
			return c
	return ""


# --- Loading ----------------------------------------------------------------

func load_all() -> void:
	_systems = EsSystemsParser.parse(es_systems_path(), home)
	_system_by_name = {}
	for sys: Dictionary in _systems:
		_system_by_name[sys["name"]] = sys

	_games = []
	_game_by_id = {}
	for sys: Dictionary in _systems:
		var sys_name: String = str(sys["name"])
		var rom_dir: String = str(sys["path"])
		var list_path: String = gamelist_path(sys_name, rom_dir)
		if not list_path.is_empty():
			for game: CoinGame in GamelistParser.parse(list_path, sys_name, rom_dir, home):
				_add_game(game)
		var extensions: PackedStringArray = sys["extensions"]
		for game: CoinGame in GamelistParser.scan_roms(sys_name, rom_dir, extensions, _game_by_id):
			_add_game(game)

	_load_stats()
	for game: CoinGame in _games:
		_apply_stats(game)
	_games.sort_custom(_by_name)


func _add_game(game: CoinGame) -> void:
	if _game_by_id.has(game.id):
		return
	_game_by_id[game.id] = game
	_games.append(game)


# --- Queries ----------------------------------------------------------------

func systems() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for sys: Dictionary in _systems:
		out.append(sys)
	return out


func system_info(system_name: String) -> Dictionary:
	if _system_by_name.has(system_name):
		return _system_by_name[system_name]
	return {}


func game_by_id(id: String) -> CoinGame:
	if _game_by_id.has(id):
		return _game_by_id[id] as CoinGame
	return null


func all_games() -> Array[CoinGame]:
	var out: Array[CoinGame] = []
	for game: CoinGame in _games:
		out.append(game)
	return out


## players_max >= n, most played first.
func games_for_players(n: int) -> Array[CoinGame]:
	var out: Array[CoinGame] = []
	for game: CoinGame in _games:
		if game.players_max >= n:
			out.append(game)
	out.sort_custom(_by_most_played)
	return out


func recently_played(limit: int = 12) -> Array[CoinGame]:
	var out: Array[CoinGame] = []
	for game: CoinGame in _games:
		if game.lastplayed > 0:
			out.append(game)
	out.sort_custom(_by_recent)
	if limit >= 0 and out.size() > limit:
		out.resize(limit)
	return out


func favorites() -> Array[CoinGame]:
	var out: Array[CoinGame] = []
	for game: CoinGame in _games:
		if game.favorite:
			out.append(game)
	return out


## Most played game with players_max >= 3, else most played, else first. null if empty.
func featured() -> CoinGame:
	if _games.is_empty():
		return null
	var group: Array[CoinGame] = games_for_players(3)
	if not group.is_empty():
		return group[0]
	var everyone: Array[CoinGame] = all_games()
	everyone.sort_custom(_by_most_played)
	return everyone[0]


## Shuffled, games with images first.
func attract_queue() -> Array[CoinGame]:
	var with_art: Array[CoinGame] = []
	var without_art: Array[CoinGame] = []
	for game: CoinGame in _games:
		if game.image_path.is_empty():
			without_art.append(game)
		else:
			with_art.append(game)
	with_art.shuffle()
	without_art.shuffle()
	var out: Array[CoinGame] = []
	out.append_array(with_art)
	out.append_array(without_art)
	return out


# --- Stats overlay ----------------------------------------------------------

func set_favorite(game: CoinGame, value: bool) -> void:
	if game == null:
		return
	for target: CoinGame in _targets(game):
		target.favorite = value
	_remember(game)
	save_stats()


func record_play(game: CoinGame) -> void:
	if game == null:
		return
	var now: int = int(Time.get_unix_time_from_system())
	var count: int = game.playcount + 1
	for target: CoinGame in _targets(game):
		target.playcount = count
		target.lastplayed = now
	_remember(game)
	save_stats()


## The passed object plus the library's own instance with the same id, if different.
func _targets(game: CoinGame) -> Array[CoinGame]:
	var out: Array[CoinGame] = [game]
	var own: CoinGame = game_by_id(game.id)
	if own != null and own != game:
		out.append(own)
	return out


func _remember(game: CoinGame) -> void:
	_stats[game.id] = {
		"playcount": game.playcount,
		"lastplayed": game.lastplayed,
		"favorite": game.favorite,
	}


func _load_stats() -> void:
	_stats = {}
	if stats_path.is_empty() or not FileAccess.file_exists(stats_path):
		return
	var text: String = FileAccess.get_file_as_string(stats_path)
	if text.strip_edges().is_empty():
		return
	var data: Variant = JSON.parse_string(text)
	if typeof(data) != TYPE_DICTIONARY:
		push_warning("COIN·OP: ignoring unreadable %s" % stats_path)
		return
	var dict: Dictionary = data
	for key: Variant in dict.keys():
		var entry: Variant = dict[key]
		if typeof(entry) == TYPE_DICTIONARY:
			_stats[str(key)] = entry


## Overlay values win over gamelist values, field by field, once present.
func _apply_stats(game: CoinGame) -> void:
	if not _stats.has(game.id):
		return
	var entry: Dictionary = _stats[game.id]
	if entry.has("playcount"):
		game.playcount = maxi(_to_int(entry["playcount"]), 0)
	if entry.has("lastplayed"):
		game.lastplayed = maxi(_to_int(entry["lastplayed"]), 0)
	if entry.has("favorite"):
		game.favorite = _to_bool(entry["favorite"])


static func _to_int(v: Variant) -> int:
	match typeof(v):
		TYPE_INT:
			return v
		TYPE_FLOAT:
			return int(v)
		TYPE_BOOL:
			return 1 if v else 0
		TYPE_STRING:
			var s: String = v
			return s.to_int()
	return 0


static func _to_bool(v: Variant) -> bool:
	match typeof(v):
		TYPE_BOOL:
			return v
		TYPE_INT, TYPE_FLOAT:
			return v != 0
		TYPE_STRING:
			var s: String = str(v).strip_edges().to_lower()
			return s == "true" or s == "1" or s == "yes"
	return false


func save_stats() -> void:
	if stats_path.is_empty():
		return
	if stats_path.begins_with("user://"):
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(stats_path.get_base_dir()))
	var f := FileAccess.open(stats_path, FileAccess.WRITE)
	if f == null:
		push_warning("COIN·OP: cannot write %s (error %d)" % [stats_path, FileAccess.get_open_error()])
		return
	f.store_string(JSON.stringify(_stats, "\t"))
	f.close()


# --- Sorting (instance methods so they can be passed to sort_custom) -------

func _by_name(a: CoinGame, b: CoinGame) -> bool:
	var c: int = a.name.naturalnocasecmp_to(b.name)
	if c != 0:
		return c < 0
	return a.id < b.id


func _by_most_played(a: CoinGame, b: CoinGame) -> bool:
	if a.playcount != b.playcount:
		return a.playcount > b.playcount
	if a.lastplayed != b.lastplayed:
		return a.lastplayed > b.lastplayed
	return _by_name(a, b)


func _by_recent(a: CoinGame, b: CoinGame) -> bool:
	if a.lastplayed != b.lastplayed:
		return a.lastplayed > b.lastplayed
	return _by_name(a, b)
