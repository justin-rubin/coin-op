class_name CoinHintBar
extends Control
## Footer: 52 px, border-top, optional tip on the left, button hints on the right.

var _tip: Label
var _row: HBoxContainer


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	position = Vector2(0, CoinTheme.SCREEN_H - CoinTheme.FOOTER_H)
	size = Vector2(CoinTheme.SCREEN_W, CoinTheme.FOOTER_H)

	var line := ColorRect.new()
	line.color = CoinTheme.RAISED
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.position = Vector2.ZERO
	line.size = Vector2(CoinTheme.SCREEN_W, 1)
	add_child(line)

	_tip = CoinTheme.make_label("", CoinTheme.body_font(), 14, CoinTheme.MUTED)
	_tip.position = Vector2(CoinTheme.PAD_X, 0)
	_tip.size = Vector2(700, CoinTheme.FOOTER_H)
	_tip.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	add_child(_tip)

	_row = HBoxContainer.new()
	_row.add_theme_constant_override("separation", 22)
	CoinTheme.place(_row, 1.0, 0.0, 1.0, 1.0, -CoinTheme.PAD_X, 0.0, -CoinTheme.PAD_X, 0.0)
	_row.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	add_child(_row)


func set_tip(text: String) -> void:
	_tip.text = text


## hints: [[action, label], ...], e.g. [["coin_accept", "Play"]].
func set_hints(hints: Array) -> void:
	CoinTheme.clear(_row)
	for h in hints:
		var action: String = h[0]
		var text: String = h[1]
		var item := HBoxContainer.new()
		item.add_theme_constant_override("separation", 8)
		item.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var g := CoinGlyph.new(CoinTheme.glyph_for(action), 24.0, CoinGlyph.Look.OUTLINE, CoinTheme.MUTED, CoinTheme.SECONDARY)
		g.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		item.add_child(g)
		var l := CoinTheme.make_label(text, CoinTheme.body_font(), 14, CoinTheme.SECONDARY)
		l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		item.add_child(l)
		_row.add_child(item)
