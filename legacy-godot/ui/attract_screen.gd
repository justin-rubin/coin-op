extends CoinScreen
## Attract mode: full-bleed game art cycling through Library.attract_queue().
## Main pops this screen on any action, so on_action only swallows input.

const CYCLE_SECONDS := 8.0
const FADE_SECONDS := 0.45
const BLINK_ENABLED := true
const BLINK_HALF_PERIOD := 0.6   # 1.2 s full blink
const PANEL_Y := 420.0
const UP_NEXT_X := 776.0
const UP_NEXT_TILE := Vector2(144, 81)

var _queue: Array = []
var _index: int = 0
var _stage: Control
var _bg_color: ColorRect
var _bg_art: TextureRect
var _big_name: Label
var _name: Label
var _meta: Label
var _up_next: HBoxContainer
var _up_next_label: Label
var _press: Label
var _clock: Label
var _fade: Tween


func _ready() -> void:
	_build()
	var cycle := Timer.new()
	cycle.wait_time = CYCLE_SECONDS
	cycle.autostart = true
	cycle.timeout.connect(_advance)
	add_child(cycle)
	var blink := Timer.new()
	blink.wait_time = BLINK_HALF_PERIOD
	blink.autostart = true
	blink.timeout.connect(_blink)
	add_child(blink)
	var clock := Timer.new()
	clock.wait_time = 1.0
	clock.autostart = true
	clock.timeout.connect(_update_clock)
	add_child(clock)
	_update_clock()
	refresh()


func _build() -> void:
	var ground := ColorRect.new()
	ground.color = CoinTheme.GROUND
	ground.mouse_filter = Control.MOUSE_FILTER_IGNORE
	ground.position = Vector2.ZERO
	ground.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H)
	add_child(ground)

	_stage = Control.new()
	_stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.position = Vector2.ZERO
	_stage.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H)
	add_child(_stage)

	_bg_color = ColorRect.new()
	_bg_color.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bg_color.position = Vector2.ZERO
	_bg_color.size = Vector2(CoinTheme.SCREEN_W, PANEL_Y)
	_stage.add_child(_bg_color)

	_bg_art = TextureRect.new()
	_bg_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bg_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg_art.position = Vector2.ZERO
	_bg_art.size = Vector2(CoinTheme.SCREEN_W, PANEL_Y)
	_bg_art.visible = false
	_stage.add_child(_bg_art)

	_big_name = CoinTheme.make_label("", CoinTheme.heading_font(), 150, Color(CoinTheme.GROUND, 0.25))
	_big_name.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_big_name.max_lines_visible = 2
	_big_name.add_theme_constant_override("line_spacing", -30)
	_big_name.position = Vector2(40, 72)
	_big_name.size = Vector2(1200, 330)
	_stage.add_child(_big_name)

	# Bottom panel.
	var panel := ColorRect.new()
	panel.color = CoinTheme.GROUND
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.position = Vector2(0, PANEL_Y)
	panel.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H - PANEL_Y)
	add_child(panel)

	var eyebrow := CoinTheme.make_label("NOW SHOWING", CoinTheme.spaced(CoinTheme.body_semibold(), 3), 13, CoinTheme.ACCENT)
	eyebrow.position = Vector2(CoinTheme.PAD_X, PANEL_Y + 30.0)
	add_child(eyebrow)

	_name = CoinTheme.make_label("", CoinTheme.heading_font(), 64, CoinTheme.TEXT)
	_name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_name.position = Vector2(CoinTheme.PAD_X, PANEL_Y + 50.0)
	_name.size = Vector2(UP_NEXT_X - CoinTheme.PAD_X - 32.0, 80)
	_stage.add_child(_name)

	_meta = CoinTheme.make_label("", CoinTheme.body_font(), 17, CoinTheme.MUTED)
	_meta.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_meta.position = Vector2(CoinTheme.PAD_X, PANEL_Y + 134.0)
	_meta.size = Vector2(UP_NEXT_X - CoinTheme.PAD_X - 32.0, 24)
	_stage.add_child(_meta)

	_press = CoinTheme.make_label("PRESS START", CoinTheme.spaced(CoinTheme.heading_font(), 4), 32, CoinTheme.ACCENT)
	_press.position = Vector2(CoinTheme.PAD_X, PANEL_Y + 196.0)
	add_child(_press)

	_up_next_label = CoinTheme.make_label("Up next", CoinTheme.body_semibold(), 13, CoinTheme.MUTED)
	_up_next_label.position = Vector2(UP_NEXT_X, PANEL_Y + 30.0)
	add_child(_up_next_label)

	_up_next = HBoxContainer.new()
	_up_next.add_theme_constant_override("separation", 12)
	_up_next.position = Vector2(UP_NEXT_X, PANEL_Y + 58.0)
	_stage.add_child(_up_next)

	# Top bar (outside the fading stage).
	var mark := CoinTheme.make_label("COIN·OP", CoinTheme.wordmark_font(), CoinTheme.SIZE_WORDMARK, CoinTheme.TEXT)
	mark.position = Vector2(CoinTheme.PAD_X, CoinTheme.PAD_TOP)
	add_child(mark)

	var clock_pill := PanelContainer.new()
	clock_pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	clock_pill.add_theme_stylebox_override("panel", CoinTheme.with_margins(CoinTheme.box(Color(CoinTheme.GROUND, 0.75), 999), 14, 6))
	CoinTheme.place(clock_pill, 1.0, 0.0, 1.0, 0.0, -CoinTheme.PAD_X, CoinTheme.PAD_TOP + 4.0, -CoinTheme.PAD_X, CoinTheme.PAD_TOP + 4.0)
	clock_pill.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	add_child(clock_pill)
	_clock = CoinTheme.make_label("", CoinTheme.body_semibold(), 15, CoinTheme.TEXT)
	clock_pill.add_child(_clock)


func refresh() -> void:
	_queue = Library.attract_queue()
	_index = 0
	_show(0)


func _show(i: int) -> void:
	CoinTheme.clear(_up_next)
	if _queue.is_empty():
		_bg_color.color = CoinTheme.SURFACE
		_bg_art.visible = false
		_big_name.text = ""
		_name.text = "COIN·OP"
		_meta.text = "No games in the library yet"
		_up_next_label.visible = false
		return
	_index = posmod(i, _queue.size())
	var g: CoinGame = _queue[_index]
	_bg_color.color = g.color
	var tex := CoinGameTile.get_texture(g.image_path)
	_bg_art.texture = tex
	_bg_art.visible = tex != null
	_big_name.text = g.name.to_upper()
	_big_name.add_theme_color_override("font_color", Color(CoinTheme.TEXT, 0.16) if tex != null else Color(CoinTheme.GROUND, 0.25))
	_name.text = g.name
	var meta_text := g.meta_line()
	_meta.text = g.players_label() if meta_text == "" else meta_text + " · " + g.players_label()

	var shown := mini(3, _queue.size() - 1)
	_up_next_label.visible = shown > 0
	for k in shown:
		var ng: CoinGame = _queue[posmod(_index + 1 + k, _queue.size())]
		var t := CoinGameTile.new(ng, UP_NEXT_TILE, 14)
		_up_next.add_child(t)
		t.load_art()


func _advance() -> void:
	if _queue.size() < 2:
		return
	if _fade != null and _fade.is_valid():
		_fade.kill()
	_fade = create_tween()
	_fade.tween_property(_stage, "modulate:a", 0.0, FADE_SECONDS)
	_fade.tween_callback(_show.bind(_index + 1))
	_fade.tween_property(_stage, "modulate:a", 1.0, FADE_SECONDS)


func _blink() -> void:
	if BLINK_ENABLED:
		_press.visible = not _press.visible
	else:
		_press.visible = true


func _update_clock() -> void:
	var t := CoinTheme.clock_text()
	if _clock.text != t:
		_clock.text = t


func on_action(_action: String) -> bool:
	return true
