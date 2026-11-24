class_name CoinGameTile
extends Control
## A game tile: rounded block in game.color, or the scraped image (covered),
## uppercase name, players badge, and an accent focus ring with a small scale-up.
## Art loads lazily: call load_art() when the tile is about to be seen.

const MAX_ART_WIDTH := 640
const FOCUS_SCALE := 1.05

static var _texture_cache: Dictionary = {}

var game: CoinGame
var focused: bool = false
var large: bool = false
var name_size: int = 21

var _bg: Panel
var _art: TextureRect
var _strip: ColorRect
var _name: Label
var _badge: PanelContainer
var _outline: Panel
var _art_loaded: bool = false
var _tween: Tween


## p_large: hero/detail art. The name is drawn big and faded when there is no
## image, and hidden when there is one.
func _init(p_game: CoinGame, p_size: Vector2, p_name_size: int = 21, p_large: bool = false) -> void:
	game = p_game
	large = p_large
	name_size = p_name_size
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = p_size
	size = p_size
	pivot_offset = p_size / 2.0
	_build()


func _build() -> void:
	_bg = Panel.new()
	_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bg.clip_contents = true
	_bg.add_theme_stylebox_override("panel", CoinTheme.box(game.color, 14 if large else 10))
	CoinTheme.fill(_bg)
	add_child(_bg)

	_art = TextureRect.new()
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_art.visible = false
	CoinTheme.fill(_art)
	_bg.add_child(_art)

	var strip_h := float(name_size) * 1.25 + 18.0
	_strip = ColorRect.new()
	_strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_strip.color = Color(CoinTheme.GROUND, 0.85)
	CoinTheme.place(_strip, 0.0, 1.0, 1.0, 1.0, 0.0, -strip_h, 0.0, 0.0)
	_strip.visible = false
	_bg.add_child(_strip)

	_name = CoinTheme.make_label(game.name.to_upper(), CoinTheme.heading_font(), name_size, CoinTheme.GROUND)
	_name.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	if large:
		_name.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_name.max_lines_visible = 3
		_name.add_theme_constant_override("line_spacing", -int(float(name_size) * 0.18))
		_name.add_theme_color_override("font_color", Color(CoinTheme.GROUND, 0.45))
		CoinTheme.place(_name, 0.0, 0.0, 1.0, 1.0, 26.0, 16.0, -26.0, -20.0)
	else:
		_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		CoinTheme.place(_name, 0.0, 1.0, 1.0, 1.0, 12.0, -strip_h, -12.0, -8.0)
	_bg.add_child(_name)

	var badge_size := 13 if large else CoinTheme.SIZE_BADGE
	_badge = CoinTheme.pill(game.players_label(), CoinTheme.GROUND, CoinTheme.TEXT, badge_size, 8.0, 3.0)
	var inset := 14.0 if large else 8.0
	CoinTheme.place(_badge, 1.0, 0.0, 1.0, 0.0, -inset, inset, -inset, inset)
	_badge.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	add_child(_badge)

	_outline = Panel.new()
	_outline.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_outline.add_theme_stylebox_override("panel", CoinTheme.ring(CoinTheme.ACCENT, 14, 3))
	CoinTheme.place(_outline, 0.0, 0.0, 1.0, 1.0, -7.0, -7.0, 7.0, 7.0)
	_outline.visible = false
	add_child(_outline)


## Loads the image once (cached across tiles by path).
func load_art() -> void:
	if _art_loaded:
		return
	_art_loaded = true
	var tex := CoinGameTile.get_texture(game.image_path)
	if tex == null:
		return
	_art.texture = tex
	_art.visible = true
	if large:
		_name.visible = false
	else:
		_strip.visible = true
		_name.add_theme_color_override("font_color", CoinTheme.TEXT)


func set_focused(value: bool) -> void:
	if value == focused:
		return
	focused = value
	_outline.visible = value
	z_index = 1 if value else 0
	var target := Vector2.ONE * (FOCUS_SCALE if value else 1.0)
	if _tween != null and _tween.is_valid():
		_tween.kill()
	if not is_inside_tree():
		scale = target
		return
	_tween = create_tween()
	_tween.tween_property(self, "scale", target, 0.1).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


## Image file -> ImageTexture, cached by absolute path. null when missing.
static func get_texture(path: String) -> Texture2D:
	if path == "":
		return null
	if _texture_cache.has(path):
		return _texture_cache[path]
	var tex: Texture2D = null
	if FileAccess.file_exists(path):
		var img: Image = Image.load_from_file(path)
		if img != null and not img.is_empty():
			if img.get_width() > MAX_ART_WIDTH:
				var h := int(round(float(img.get_height()) * float(MAX_ART_WIDTH) / float(img.get_width())))
				img.resize(MAX_ART_WIDTH, maxi(h, 1), Image.INTERPOLATE_BILINEAR)
			tex = ImageTexture.create_from_image(img)
	_texture_cache[path] = tex
	return tex
