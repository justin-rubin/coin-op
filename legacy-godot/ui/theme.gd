class_name CoinTheme
extends RefCounted
## Shared colors, layout constants, fonts and small widget builders for the
## COIN·OP UI. Everything is static; nothing here is instanced.

# Colors (from the mockups, see PLAN.md).
const GROUND := Color("#0D0E12")
const SURFACE := Color("#17191F")
const RAISED := Color("#21242C")
const BORDER := Color("#2A2D36")
const TEXT := Color("#F2EFE8")
const SECONDARY := Color("#C9CBD1")
const MUTED := Color("#9A9DA6")
const ACCENT := Color("#FFB547")
const PLAYER_COLORS := [Color("#E8734A"), Color("#4FA3D9"), Color("#E5C14B"), Color("#7BC47F")]

# Layout, in base-resolution pixels (1280x720).
const SCREEN_W := 1280.0
const SCREEN_H := 720.0
const PAD_X := 48.0
const PAD_TOP := 28.0
const HEADER_H := 44.0
const FOOTER_H := 52.0
const CONTENT_W := 1184.0

# Font sizes.
const SIZE_WORDMARK := 32
const SIZE_NAV := 15
const SIZE_BODY := 16
const SIZE_SMALL := 13
const SIZE_TILE_NAME := 21
const SIZE_BADGE := 11

const HEADING_PATH := "res://ui/fonts/BigShouldersDisplay-ExtraBold.ttf"
const BODY_PATH := "res://ui/fonts/Inter-Regular.ttf"
const BODY_SEMIBOLD_PATH := "res://ui/fonts/Inter-SemiBold.ttf"

static var _font_cache: Dictionary = {}
static var _spaced_cache: Dictionary = {}


# --- Fonts -------------------------------------------------------------------

static func heading_font() -> Font:
	return _font(HEADING_PATH, "", 0.9)


static func body_font() -> Font:
	return _font(BODY_PATH, "", 0.0)


static func body_semibold() -> Font:
	return _font(BODY_SEMIBOLD_PATH, BODY_PATH, 0.45)


## A letter-spaced variation of a font (wordmark, eyebrows).
static func spaced(base: Font, spacing: int) -> Font:
	var key: String = "%d:%d" % [base.get_instance_id(), spacing]
	if _spaced_cache.has(key):
		return _spaced_cache[key]
	var v := FontVariation.new()
	v.base_font = base
	v.set_spacing(TextServer.SPACING_GLYPH, spacing)
	_spaced_cache[key] = v
	return v


static func wordmark_font() -> Font:
	return spaced(heading_font(), 3)


static func _font(path: String, alt_path: String, fallback_embolden: float) -> Font:
	if _font_cache.has(path):
		return _font_cache[path]
	var f: Font = _try_load(path)
	if f == null and alt_path != "":
		var alt: Font = _try_load(alt_path)
		if alt != null:
			var av := FontVariation.new()
			av.base_font = alt
			av.variation_embolden = fallback_embolden
			f = av
	if f == null:
		var fb: Font = ThemeDB.fallback_font
		if fallback_embolden > 0.0:
			var fv := FontVariation.new()
			fv.base_font = fb
			fv.variation_embolden = fallback_embolden
			f = fv
		else:
			f = fb
	_font_cache[path] = f
	return f


static func _try_load(path: String) -> Font:
	if ResourceLoader.exists(path):
		var res: Resource = load(path)
		if res is Font:
			return res as Font
	if FileAccess.file_exists(path):
		var ff := FontFile.new()
		if ff.load_dynamic_font(path) == OK:
			return ff
	return null


# --- Styles ------------------------------------------------------------------

static func box(bg: Color, radius: int = 0, border_color: Color = Color(0, 0, 0, 0), border_width: int = 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(radius)
	if border_width > 0:
		sb.border_color = border_color
		sb.set_border_width_all(border_width)
	sb.anti_aliasing = true
	return sb


## Outline-only box, used for focus rings.
static func ring(color: Color, radius: int, width: int) -> StyleBoxFlat:
	var sb := box(Color(0, 0, 0, 0), radius, color, width)
	sb.draw_center = false
	return sb


static func with_margins(sb: StyleBoxFlat, h: float, v: float) -> StyleBoxFlat:
	sb.content_margin_left = h
	sb.content_margin_right = h
	sb.content_margin_top = v
	sb.content_margin_bottom = v
	return sb


static func button_style(primary: bool, focused: bool) -> StyleBoxFlat:
	var sb: StyleBoxFlat
	if primary:
		sb = box(ACCENT, 10, TEXT, 2 if focused else 0)
	else:
		sb = box(RAISED, 10, ACCENT if focused else BORDER, 2 if focused else 1)
	return with_margins(sb, 18, 10)


# --- Widgets -----------------------------------------------------------------

static func make_label(text: String, font: Font, font_size: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


static func pill(text: String, bg: Color, fg: Color, font_size: int, margin_h: float = 12.0, margin_v: float = 4.0, font: Font = null) -> PanelContainer:
	var pc := PanelContainer.new()
	pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pc.add_theme_stylebox_override("panel", with_margins(box(bg, 999), margin_h, margin_v))
	var l := make_label(text, font if font != null else body_semibold(), font_size, fg)
	l.name = "Text"
	pc.add_child(l)
	return pc


## Glyph letter for an action, from InputSetup.
static func glyph_for(action: String) -> String:
	var g: String = InputSetup.button_glyph(action)
	return g if g != "" else "?"


## A button-looking panel: glyph circle plus label. Text label is the child
## named "Text" of the inner HBox (see set_button_text).
static func action_button(action: String, text: String, primary: bool) -> PanelContainer:
	var pc := PanelContainer.new()
	pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pc.add_theme_stylebox_override("panel", button_style(primary, false))
	var row := HBoxContainer.new()
	row.name = "Row"
	row.add_theme_constant_override("separation", 10)
	pc.add_child(row)
	var g: CoinGlyph
	if primary:
		g = CoinGlyph.new(glyph_for(action), 24.0, CoinGlyph.Look.FILLED, GROUND, ACCENT)
	else:
		g = CoinGlyph.new(glyph_for(action), 24.0, CoinGlyph.Look.OUTLINE, MUTED, TEXT)
	g.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(g)
	var l := make_label(text, body_semibold(), 17, GROUND if primary else TEXT)
	l.name = "Text"
	l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(l)
	return pc


static func set_button_text(button: PanelContainer, text: String) -> void:
	var l := button.get_node_or_null("Row/Text") as Label
	if l != null:
		l.text = text


# --- Layout helpers ----------------------------------------------------------

static func place(c: Control, a_left: float, a_top: float, a_right: float, a_bottom: float,
		o_left: float, o_top: float, o_right: float, o_bottom: float) -> void:
	c.set_anchor(SIDE_LEFT, a_left)
	c.set_anchor(SIDE_TOP, a_top)
	c.set_anchor(SIDE_RIGHT, a_right)
	c.set_anchor(SIDE_BOTTOM, a_bottom)
	c.set_offset(SIDE_LEFT, o_left)
	c.set_offset(SIDE_TOP, o_top)
	c.set_offset(SIDE_RIGHT, o_right)
	c.set_offset(SIDE_BOTTOM, o_bottom)


static func fill(c: Control) -> void:
	place(c, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)


## Remove and free every child right away (so containers relayout this frame).
static func clear(node: Node) -> void:
	for c in node.get_children():
		node.remove_child(c)
		c.queue_free()


static func clock_text() -> String:
	var t: Dictionary = Time.get_time_dict_from_system()
	var h: int = int(t["hour"])
	var m: int = int(t["minute"])
	var suffix := "AM" if h < 12 else "PM"
	h = h % 12
	if h == 0:
		h = 12
	return "%d:%02d %s" % [h, m, suffix]
