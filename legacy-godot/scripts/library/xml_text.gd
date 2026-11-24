extends RefCounted
## Text helpers shared by the XML parsers. Used through preload(); all functions are static.

const NAMED_ENTITIES: Dictionary = {
	"amp": "&",
	"lt": "<",
	"gt": ">",
	"quot": "\"",
	"apos": "'",
	"nbsp": " ",
}


## Trims whitespace and decodes any XML/HTML entities XMLParser left in place.
static func clean(raw: String) -> String:
	var s: String = raw.strip_edges()
	if s.find("&") == -1:
		return s
	return decode_entities(s).strip_edges()


## Decodes &amp; &lt; &gt; &quot; &apos; &nbsp; &#NN; and &#xNN;. Unknown entities stay as written.
static func decode_entities(s: String) -> String:
	var out: String = ""
	var i: int = 0
	var n: int = s.length()
	while i < n:
		var ch: String = s[i]
		if ch != "&":
			out += ch
			i += 1
			continue
		var semi: int = s.find(";", i + 1)
		if semi == -1 or semi - i > 10:
			out += ch
			i += 1
			continue
		var entity: String = s.substr(i + 1, semi - i - 1)
		var decoded: String = _decode_one(entity)
		if decoded.is_empty():
			out += ch
			i += 1
			continue
		out += decoded
		i = semi + 1
	return out


static func _decode_one(entity: String) -> String:
	if entity.is_empty():
		return ""
	if NAMED_ENTITIES.has(entity):
		return str(NAMED_ENTITIES[entity])
	if entity.begins_with("#x") or entity.begins_with("#X"):
		var hex: String = entity.substr(2)
		if hex.is_valid_hex_number(false) and hex.hex_to_int() > 0:
			return String.chr(hex.hex_to_int())
		return ""
	if entity.begins_with("#"):
		var dec: String = entity.substr(1)
		if dec.is_valid_int() and dec.to_int() > 0:
			return String.chr(dec.to_int())
		return ""
	return ""
