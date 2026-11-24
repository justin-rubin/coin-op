extends RefCounted
## Parser for EmulationStation's es_systems.cfg.
## Used through preload(); all functions are static.

const XmlText := preload("res://scripts/library/xml_text.gd")


## Returns one Dictionary per <system>:
## {name, fullname, path, extensions: PackedStringArray, command}
## path is absolute ("~" expanded against home). Systems without a name or path are skipped.
## Duplicate system names: the first one wins.
static func parse(cfg_path: String, home: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	if not FileAccess.file_exists(cfg_path):
		return result
	var parser := XMLParser.new()
	if parser.open(cfg_path) != OK:
		push_warning("COIN·OP: cannot open %s" % cfg_path)
		return result

	var seen: Dictionary = {}
	var in_system: bool = false
	var depth: int = 0           # element depth inside the current <system>
	var field: String = ""
	var text: String = ""
	var current: Dictionary = {}

	while parser.read() == OK:
		var node_type: XMLParser.NodeType = parser.get_node_type()
		if node_type == XMLParser.NODE_ELEMENT:
			var tag: String = parser.get_node_name()
			if not in_system:
				if tag == "system":
					if parser.is_empty():
						continue
					in_system = true
					depth = 0
					current = {}
				continue
			depth += 1
			if depth == 1:
				field = tag
				text = ""
				if parser.is_empty():
					_store_field(current, field, "")
					field = ""
					depth -= 1
			elif parser.is_empty():
				depth -= 1
		elif node_type == XMLParser.NODE_TEXT or node_type == XMLParser.NODE_CDATA:
			if in_system and depth == 1 and not field.is_empty():
				text += parser.get_node_data()
		elif node_type == XMLParser.NODE_ELEMENT_END:
			if not in_system:
				continue
			var end_tag: String = parser.get_node_name()
			if depth == 0 and end_tag == "system":
				in_system = false
				var sys: Dictionary = _finish_system(current, home)
				if not sys.is_empty() and not seen.has(sys["name"]):
					seen[sys["name"]] = true
					result.append(sys)
				current = {}
				continue
			if depth == 1 and not field.is_empty():
				_store_field(current, field, XmlText.clean(text))
				field = ""
				text = ""
			depth = maxi(depth - 1, 0)
	return result


## Keeps the first occurrence of each field (ES allows several <command> entries).
static func _store_field(current: Dictionary, field: String, value: String) -> void:
	if current.has(field):
		return
	current[field] = value


static func _finish_system(raw: Dictionary, home: String) -> Dictionary:
	var sys_name: String = str(raw.get("name", "")).strip_edges()
	var raw_path: String = str(raw.get("path", "")).strip_edges()
	if sys_name.is_empty() or raw_path.is_empty():
		return {}
	var fullname: String = str(raw.get("fullname", "")).strip_edges()
	if fullname.is_empty():
		fullname = sys_name
	return {
		"name": sys_name,
		"fullname": fullname,
		"path": expand_path(raw_path, home),
		"extensions": parse_extensions(str(raw.get("extension", ""))),
		"command": str(raw.get("command", "")).strip_edges(),
	}


## "~/x" -> "<home>/x"; "~" -> home; anything else unchanged. Trailing slash removed.
static func expand_path(raw: String, home: String) -> String:
	var p: String = raw.strip_edges()
	if p == "~":
		p = home
	elif p.begins_with("~/"):
		p = home.path_join(p.substr(2))
	while p.length() > 1 and p.ends_with("/"):
		p = p.substr(0, p.length() - 1)
	return p


## ".zip .7z .ZIP" -> [".zip", ".7z"]: lowercased, leading dot, de-duplicated.
static func parse_extensions(raw: String) -> PackedStringArray:
	var out: PackedStringArray = PackedStringArray()
	var normalized: String = raw.replace(",", " ").replace("\t", " ").replace("\n", " ")
	for piece: String in normalized.split(" ", false):
		var ext: String = piece.strip_edges().to_lower()
		if ext.is_empty():
			continue
		if not ext.begins_with("."):
			ext = "." + ext
		if not out.has(ext):
			out.append(ext)
	return out
