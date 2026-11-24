class_name CoinGame
extends RefCounted
## One game in the library. Built by the gamelist parser and the disk scan.

## Placeholder tile colors, mid-light so dark text reads on them.
const TILE_COLORS: Array[String] = [
	"#E8734A", "#4FA3D9", "#E5C14B", "#7BC47F", "#B58AE0", "#E07A9B",
	"#5CC8C0", "#D9A05B", "#8C93A8", "#E06A6A", "#9CC45A", "#6F9BD9",
]

var id: String            # "<system>/<rom file name>"
var system: String        # "arcade"
var rom_path: String      # absolute path
var name: String:         # setting the name also sets the placeholder color
	set(value):
		name = value
		color = CoinGame.color_for_name(value)
var desc: String
var image_path: String    # absolute, "" if none or file missing
var marquee_path: String
var video_path: String
var year: int             # 0 if unknown
var developer: String
var publisher: String
var genre: String
var players_min: int = 1
var players_max: int = 1
var rating: float         # 0..1
var playcount: int
var lastplayed: int       # unix seconds, 0 if never
var favorite: bool
var color: Color = Color(TILE_COLORS[0])


## Stable placeholder color for a name. String.hash() is deterministic across runs.
static func color_for_name(value: String) -> Color:
	var key: String = value.strip_edges().to_lower()
	var index: int = absi(key.hash()) % TILE_COLORS.size()
	return Color(TILE_COLORS[index])


func players_label() -> String:
	if players_max <= 1:
		return "1P"
	if players_min == players_max:
		return "%dP" % players_max
	return "%d–%dP" % [players_min, players_max]


func meta_line() -> String:
	var parts: PackedStringArray = PackedStringArray()
	if year > 0:
		parts.append(str(year))
	var maker: String = developer.strip_edges()
	if maker.is_empty():
		maker = publisher.strip_edges()
	if not maker.is_empty():
		parts.append(maker)
	var g: String = genre.strip_edges()
	if not g.is_empty():
		parts.append(g)
	return " · ".join(parts)
