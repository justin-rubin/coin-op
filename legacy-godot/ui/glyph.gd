class_name CoinGlyph
extends Control
## A controller button glyph: a circle with a letter ("A"), or a pill for longer
## names ("START"). Drawn in _draw, no textures.

enum Look { OUTLINE, FILLED, DASHED }

var text: String = ""
var look: int = Look.OUTLINE
var color: Color = Color("#9A9DA6")
var text_color: Color = Color("#C9CBD1")
var diameter: float = 24.0
var font_size: int = 12


func _init(p_text: String = "", p_diameter: float = 24.0, p_look: int = Look.OUTLINE,
		p_color: Color = Color("#9A9DA6"), p_text_color: Color = Color("#C9CBD1")) -> void:
	text = p_text
	diameter = p_diameter
	look = p_look
	color = p_color
	text_color = p_text_color
	if text.length() <= 1:
		font_size = int(round(diameter * 0.5))
	else:
		font_size = int(round(diameter * 0.42))
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_update_size()


func _update_size() -> void:
	var w := diameter
	if text.length() > 1:
		var font: Font = CoinTheme.body_semibold()
		w = font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x + diameter * 0.9
	custom_minimum_size = Vector2(maxf(w, diameter), diameter)
	size = custom_minimum_size


func _draw() -> void:
	var w := size.x
	var h := size.y
	var r := h / 2.0
	if w <= h + 0.5:
		var c := Vector2(w / 2.0, h / 2.0)
		match look:
			Look.FILLED:
				draw_circle(c, r, color)
			Look.DASHED:
				var segs := 14
				var step := TAU / float(segs)
				for i in segs:
					var a := float(i) * step
					draw_arc(c, r - 1.0, a, a + step * 0.55, 6, color, 2.0, true)
			_:
				draw_arc(c, r - 1.0, 0.0, TAU, 48, color, 2.0, true)
	else:
		var sb := StyleBoxFlat.new()
		sb.set_corner_radius_all(int(r))
		sb.anti_aliasing = true
		if look == Look.FILLED:
			sb.bg_color = color
		else:
			sb.draw_center = false
			sb.border_color = color
			sb.set_border_width_all(2)
		draw_style_box(sb, Rect2(Vector2.ZERO, size))
	if text == "":
		return
	var font: Font = CoinTheme.body_semibold()
	var ts := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
	var asc := font.get_ascent(font_size)
	var desc := font.get_descent(font_size)
	var pos := Vector2((w - ts.x) / 2.0, (h - (asc + desc)) / 2.0 + asc)
	draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, text_color)
