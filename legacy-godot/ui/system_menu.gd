extends CoinScreen
## Modal system menu over a dimmed screen (opened with SELECT from anywhere).

const ITEMS := ["Resume", "Reload library", "Quit to EmulationStation"]

var _focus: int = 0
var _items: Array = []   # PanelContainer per item


func _init() -> void:
	is_overlay = true


func _ready() -> void:
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.62)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dim.position = Vector2.ZERO
	dim.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H)
	add_child(dim)

	var panel := PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel",
			CoinTheme.with_margins(CoinTheme.box(CoinTheme.SURFACE, 14, CoinTheme.RAISED, 1), 24, 22))
	panel.position = Vector2(CoinTheme.SCREEN_W / 2.0 - 220.0, 170.0)
	panel.size = Vector2(440, 0)
	panel.custom_minimum_size = Vector2(440, 0)
	add_child(panel)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	panel.add_child(v)

	v.add_child(CoinTheme.make_label("System", CoinTheme.heading_font(), 32, CoinTheme.TEXT))
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 6)
	v.add_child(spacer)

	for text in ITEMS:
		var item := PanelContainer.new()
		item.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var l := CoinTheme.make_label(text, CoinTheme.body_semibold(), 18, CoinTheme.TEXT)
		l.name = "Text"
		item.add_child(l)
		v.add_child(item)
		_items.append(item)

	var spacer2 := Control.new()
	spacer2.custom_minimum_size = Vector2(0, 8)
	v.add_child(spacer2)

	var hints := HBoxContainer.new()
	hints.add_theme_constant_override("separation", 8)
	v.add_child(hints)
	for pair in [["coin_accept", "Choose"], ["coin_back", "Close"]]:
		var action: String = pair[0]
		var g := CoinGlyph.new(CoinTheme.glyph_for(action), 22.0, CoinGlyph.Look.OUTLINE, CoinTheme.MUTED, CoinTheme.SECONDARY)
		g.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		hints.add_child(g)
		var hl := CoinTheme.make_label(str(pair[1]), CoinTheme.body_font(), 14, CoinTheme.SECONDARY)
		hl.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		hl.custom_minimum_size = Vector2(70, 0)
		hints.add_child(hl)

	_style()


func _style() -> void:
	for i in _items.size():
		var item: PanelContainer = _items[i]
		var on := i == _focus
		var sb := CoinTheme.with_margins(CoinTheme.box(CoinTheme.ACCENT if on else CoinTheme.RAISED, 10), 16, 12)
		item.add_theme_stylebox_override("panel", sb)
		var l := item.get_node("Text") as Label
		l.add_theme_color_override("font_color", CoinTheme.GROUND if on else CoinTheme.TEXT)


func _choose() -> void:
	match _focus:
		0:
			main.pop(false)
		1:
			main.pop(false)
			Library.reload()
			main.request_refresh()
		2:
			# In the loop this quits the app; in dev mode Launcher prints and
			# emits dev_launch (Main shows a toast), so just close the menu.
			Launcher.quit_to_emulationstation()
			main.pop(false)


func on_action(action: String) -> bool:
	match action:
		"coin_up":
			_focus = posmod(_focus - 1, ITEMS.size())
			_style()
		"coin_down":
			_focus = posmod(_focus + 1, ITEMS.size())
			_style()
		"coin_accept", "coin_start":
			_choose()
		"coin_back", "coin_select":
			main.pop(false)
		_:
			return true   # modal: swallow everything else
	return true
