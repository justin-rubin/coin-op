extends RefCounted
## Parser for EmulationStation gamelist.xml files, plus the disk scan for ROMs
## that have no gamelist entry. Used through preload(); all functions are static.

const XmlText := preload("res://scripts/library/xml_text.gd")

const MAX_SCAN_DEPTH: int = 4


## Parses one gamelist.xml. Entries whose ROM is missing on disk are dropped (as ES does).
## Duplicate entries for the same ROM: the first one wins.
static func parse(xml_path: String, system_name: String, rom_dir: String, home: String) -> Array[CoinGame]:
	var result: Array[CoinGame] = []
	var seen: Dictionary = {}
	for raw: Dictionary in read_entries(xml_path):
		var game: CoinGame = build_game(raw, system_name, rom_dir, home)
		if game == null or seen.has(game.id):
			continue
		seen[game.id] = true
		result.append(game)
	return result


## Reads every <game> element into a Dictionary of field name -> cleaned text.
## Attributes on <game> (id, source) are ignored. <folder> elements are skipped.
static func read_entries(xml_path: String) -> Array[Dictionary]:
	var entries: Array[Dictionary] = []
	if not FileAccess.file_exists(xml_path):
		return entries
	var parser := XMLParser.new()
	if parser.open(xml_path) != OK:
		push_warning("COIN·OP: cannot open %s" % xml_path)
		return entries

	var in_game: bool = false
	var depth: int = 0           # element depth inside the current <game>
	var field: String = ""
	var text: String = ""
	var current: Dictionary = {}

	# A read error part way through (malformed file) keeps what was parsed so far.
	while parser.read() == OK:
		var node_type: XMLParser.NodeType = parser.get_node_type()
		if node_type == XMLParser.NODE_ELEMENT:
			var tag: String = parser.get_node_name()
			if not in_game:
				if tag == "game" and not parser.is_empty():
					in_game = true
					depth = 0
					current = {}
				continue
			depth += 1
			if depth == 1:
				field = tag
				text = ""
				if parser.is_empty():
					if not current.has(field):
						current[field] = ""
					field = ""
					depth -= 1
			elif parser.is_empty():
				depth -= 1
		elif node_type == XMLParser.NODE_TEXT or node_type == XMLParser.NODE_CDATA:
			if in_game and depth == 1 and not field.is_empty():
				text += parser.get_node_data()
		elif node_type == XMLParser.NODE_ELEMENT_END:
			if not in_game:
				continue
			var end_tag: String = parser.get_node_name()
			if depth == 0 and end_tag == "game":
				in_game = false
				entries.append(current)
				current = {}
				continue
			if depth == 1 and not field.is_empty():
				if not current.has(field):
					current[field] = XmlText.clean(text)
				field = ""
				text = ""
			depth = maxi(depth - 1, 0)
	return entries


## Turns one raw entry into a CoinGame, or null if it has no path or the ROM is missing.
static func build_game(raw: Dictionary, system_name: String, rom_dir: String, home: String) -> CoinGame:
	var raw_path: String = str(raw.get("path", ""))
	if raw_path.is_empty():
		return null
	var rom_path: String = resolve_path(raw_path, rom_dir, home)
	if not FileAccess.file_exists(rom_path) and not DirAccess.dir_exists_absolute(rom_path):
		return null

	var game := CoinGame.new()
	game.system = system_name
	game.rom_path = rom_path
	game.id = make_id(system_name, rom_dir, rom_path)
	var title: String = str(raw.get("name", ""))
	if title.is_empty():
		title = rom_path.get_file().get_basename()
	game.name = title
	game.desc = str(raw.get("desc", ""))
	game.image_path = existing_file(str(raw.get("image", "")), rom_dir, home)
	if game.image_path.is_empty():
		game.image_path = existing_file(str(raw.get("thumbnail", "")), rom_dir, home)
	game.marquee_path = existing_file(str(raw.get("marquee", "")), rom_dir, home)
	game.video_path = existing_file(str(raw.get("video", "")), rom_dir, home)
	game.year = parse_year(str(raw.get("releasedate", "")))
	game.developer = str(raw.get("developer", ""))
	game.publisher = str(raw.get("publisher", ""))
	game.genre = str(raw.get("genre", ""))
	var players: Vector2i = parse_players(str(raw.get("players", "")))
	game.players_min = players.x
	game.players_max = players.y
	game.rating = parse_rating(str(raw.get("rating", "")))
	game.playcount = parse_count(str(raw.get("playcount", "")))
	game.lastplayed = parse_datetime(str(raw.get("lastplayed", "")))
	game.favorite = parse_bool(str(raw.get("favorite", "")))
	return game


## ROM files under rom_dir matching the system extensions (case-insensitive) whose id
## is not a key of known_ids (known_ids is not modified). Named from the file stem. Hidden files and folders are skipped.
static func scan_roms(system_name: String, rom_dir: String, extensions: PackedStringArray, known_ids: Dictionary) -> Array[CoinGame]:
	var result: Array[CoinGame] = []
	if rom_dir.is_empty() or not DirAccess.dir_exists_absolute(rom_dir):
		return result
	var files: PackedStringArray = PackedStringArray()
	_collect_files(rom_dir, extensions, 0, files)
	files.sort()
	for rom_path: String in files:
		var id: String = make_id(system_name, rom_dir, rom_path)
		if known_ids.has(id):
			continue
		var game := CoinGame.new()
		game.system = system_name
		game.rom_path = rom_path
		game.id = id
		game.name = rom_path.get_file().get_basename()
		result.append(game)
	return result


static func _collect_files(dir_path: String, extensions: PackedStringArray, depth: int, out: PackedStringArray) -> void:
	var dir := DirAccess.open(dir_path)
	if dir == null:
		return
	dir.include_hidden = false
	dir.include_navigational = false
	for file_name: String in dir.get_files():
		if file_name.begins_with("."):
			continue
		if matches_extension(file_name, extensions):
			out.append(dir_path.path_join(file_name))
	if depth >= MAX_SCAN_DEPTH:
		return
	for sub: String in dir.get_directories():
		if sub.begins_with("."):
			continue
		_collect_files(dir_path.path_join(sub), extensions, depth + 1, out)


static func matches_extension(file_name: String, extensions: PackedStringArray) -> bool:
	var lower: String = file_name.to_lower()
	for ext: String in extensions:
		if not ext.is_empty() and lower.ends_with(ext.to_lower()):
			return true
	return false


## "<system>/<path relative to the ROM dir>", which is just the file name for flat ROM dirs.
static func make_id(system_name: String, rom_dir: String, rom_path: String) -> String:
	var prefix: String = rom_dir
	if not prefix.ends_with("/"):
		prefix += "/"
	var rel: String = rom_path
	if rom_path.begins_with(prefix):
		rel = rom_path.substr(prefix.length())
	else:
		rel = rom_path.get_file()
	return system_name + "/" + rel


## "./x" and bare relative paths -> rom_dir/x, "~/x" -> home/x, absolute paths unchanged.
static func resolve_path(raw: String, rom_dir: String, home: String) -> String:
	var p: String = raw.strip_edges()
	if p.is_empty():
		return ""
	if p == "~":
		return home
	if p.begins_with("~/"):
		return home.path_join(p.substr(2)).simplify_path()
	if p.begins_with("/"):
		return p.simplify_path()
	if p.begins_with("./"):
		p = p.substr(2)
	return rom_dir.path_join(p).simplify_path()


## Resolved path if the file exists, else "".
static func existing_file(raw: String, rom_dir: String, home: String) -> String:
	var p: String = resolve_path(raw, rom_dir, home)
	if p.is_empty() or not FileAccess.file_exists(p):
		return ""
	return p


## "1-4", "1–4", "2", "", "1-2 alternating" -> Vector2i(min, max). Default (1, 1).
static func parse_players(raw: String) -> Vector2i:
	var regex := RegEx.new()
	regex.compile("\\d+")
	var numbers: Array[int] = []
	for m: RegExMatch in regex.search_all(raw):
		numbers.append(m.get_string().to_int())
	if numbers.is_empty():
		return Vector2i(1, 1)
	var lo: int = numbers[0]
	var hi: int = numbers[numbers.size() - 1]
	if hi < lo:
		var t: int = lo
		lo = hi
		hi = t
	lo = clampi(lo, 1, 16)
	hi = clampi(hi, lo, 16)
	return Vector2i(lo, hi)


## "19890101T000000" (or "1989", "1989-01-01") -> 1989. 0 if unknown.
static func parse_year(raw: String) -> int:
	var s: String = raw.strip_edges()
	if s.length() < 4:
		return 0
	var head: String = s.substr(0, 4)
	if not head.is_valid_int():
		return 0
	var y: int = head.to_int()
	if y < 1900 or y > 2999:
		return 0
	return y


## "20261115T193000" -> unix seconds (read as UTC). "" or "not-a-date-time" -> 0.
static func parse_datetime(raw: String) -> int:
	var s: String = raw.strip_edges()
	if s.length() < 8:
		return 0
	var date_part: String = s.substr(0, 8)
	if not date_part.is_valid_int():
		return 0
	var iso: String = "%s-%s-%sT" % [s.substr(0, 4), s.substr(4, 2), s.substr(6, 2)]
	var time_part: String = "000000"
	if s.length() >= 15 and s[8] == "T" and s.substr(9, 6).is_valid_int():
		time_part = s.substr(9, 6)
	iso += "%s:%s:%s" % [time_part.substr(0, 2), time_part.substr(2, 2), time_part.substr(4, 2)]
	var unix: int = Time.get_unix_time_from_datetime_string(iso)
	return maxi(unix, 0)


static func parse_rating(raw: String) -> float:
	var s: String = raw.strip_edges()
	if not s.is_valid_float():
		return 0.0
	return clampf(s.to_float(), 0.0, 1.0)


static func parse_count(raw: String) -> int:
	var s: String = raw.strip_edges()
	if not s.is_valid_int():
		return 0
	return maxi(s.to_int(), 0)


static func parse_bool(raw: String) -> bool:
	var s: String = raw.strip_edges().to_lower()
	return s == "true" or s == "1" or s == "yes"
