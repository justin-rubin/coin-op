extends Control
## Root of main.tscn. Owns the screen stack, routes coin_* actions to the top
## screen, runs the idle timer (Attract after 180 s) and shows dev-launch toasts.

const HomeScreenScript := preload("res://ui/home_screen.gd")
const PlayersScreenScript := preload("res://ui/players_screen.gd")
const DetailScreenScript := preload("res://ui/detail_screen.gd")
const AttractScreenScript := preload("res://ui/attract_screen.gd")
const SystemMenuScript := preload("res://ui/system_menu.gd")

const ACTIONS := [
	"coin_up", "coin_down", "coin_left", "coin_right",
	"coin_accept", "coin_back", "coin_details", "coin_favorite",
	"coin_prev", "coin_next", "coin_start", "coin_select",
]
const DIRECTIONS := ["coin_up", "coin_down", "coin_left", "coin_right"]

const IDLE_SECONDS := 180.0
const REPEAT_DELAY := 0.35
const REPEAT_INTERVAL := 0.09
const TOAST_SECONDS := 4.0

var _stack: Array[CoinScreen] = []
var _layer: Control
var _toast: PanelContainer
var _toast_label: Label
var _toast_tween: Tween
var _idle: float = 0.0
var _held: String = ""
var _held_time: float = 0.0
var _next_repeat: float = 0.0
var _refresh_queued: bool = false


func _ready() -> void:
	var bg := ColorRect.new()
	bg.color = CoinTheme.GROUND
	bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	CoinTheme.fill(bg)
	add_child(bg)

	_layer = Control.new()
	_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	CoinTheme.fill(_layer)
	add_child(_layer)

	_build_toast()

	Library.loaded.connect(request_refresh)
	Launcher.dev_launch.connect(_on_dev_launch)

	push(HomeScreenScript.new())


# --- Stack -------------------------------------------------------------------

func push(screen: CoinScreen) -> void:
	var prev := _top()
	if prev != null and not screen.is_overlay:
		prev.visible = false
	screen.main = self
	screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	screen.set_anchors_preset(Control.PRESET_FULL_RECT)
	screen.position = Vector2.ZERO
	screen.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H)
	_stack.append(screen)
	_layer.add_child(screen)


## Pops the top screen (never the last one) and refreshes what is left.
func pop(refresh_after: bool = true) -> void:
	if _stack.size() <= 1:
		return
	var s: CoinScreen = _stack.pop_back()
	_layer.remove_child(s)
	s.queue_free()
	var top := _top()
	top.visible = true
	if refresh_after:
		request_refresh()


func replace(screen: CoinScreen) -> void:
	if not _stack.is_empty():
		var s: CoinScreen = _stack.pop_back()
		_layer.remove_child(s)
		s.queue_free()
	push(screen)


func open_detail(game: CoinGame) -> void:
	if game == null:
		return
	var d := DetailScreenScript.new()
	d.game = game
	push(d)


## 0 = Home, 1 = Players. Collections and All games are phase 3.
func goto_section(index: int) -> void:
	var top := _top()
	if top != null and top.section == index:
		return
	if index == 1:
		replace(PlayersScreenScript.new())
	else:
		replace(HomeScreenScript.new())


func open_system_menu() -> void:
	var top := _top()
	if top != null and top is SystemMenuScript:
		return
	push(SystemMenuScript.new())


## Coalesced, deferred refresh of every screen on the stack.
func request_refresh() -> void:
	if _refresh_queued:
		return
	_refresh_queued = true
	call_deferred("_flush_refresh")


func _flush_refresh() -> void:
	_refresh_queued = false
	for s in _stack:
		if is_instance_valid(s) and not s.is_queued_for_deletion():
			s.refresh()


func _top() -> CoinScreen:
	if _stack.is_empty():
		return null
	return _stack.back()


# --- Input -------------------------------------------------------------------
# Actions are polled with Input.is_action_just_pressed in _process instead of
# testing each event: analog sticks send a stream of motion events while held,
# which would fire a direction many times. Directions auto-repeat here, the
# same way for keyboard, d-pad and stick.

func _input(event: InputEvent) -> void:
	if event is InputEventKey or event is InputEventJoypadButton:
		if event.is_pressed():
			_idle = 0.0
	elif event is InputEventJoypadMotion:
		if absf((event as InputEventJoypadMotion).axis_value) > 0.5:
			_idle = 0.0


func _unhandled_input(event: InputEvent) -> void:
	# Keep coin_* events from reaching anything else; dispatch happens in _process.
	for action in ACTIONS:
		if InputMap.has_action(action) and event.is_action(action):
			get_viewport().set_input_as_handled()
			return


func _process(delta: float) -> void:
	for action in ACTIONS:
		if not InputMap.has_action(action):
			continue
		if Input.is_action_just_pressed(action):
			var was_attract := _top_is_attract()
			_dispatch(action)
			if DIRECTIONS.has(action) and not was_attract:
				_held = action
				_held_time = 0.0
				_next_repeat = REPEAT_DELAY

	if _held != "":
		if Input.is_action_pressed(_held):
			_held_time += delta
			if _held_time >= _next_repeat:
				_next_repeat += REPEAT_INTERVAL
				_dispatch(_held)
		else:
			_held = ""

	_idle += delta
	if _idle >= IDLE_SECONDS:
		_idle = 0.0
		if not _top_is_attract() and not _stack.is_empty():
			push(AttractScreenScript.new())


func _dispatch(action: String) -> void:
	_idle = 0.0
	var top := _top()
	if top == null:
		return
	if top is AttractScreenScript:
		_held = ""
		pop(false)
		return
	if action == "coin_select" and not (top is SystemMenuScript):
		open_system_menu()
		return
	top.on_action(action)


func _top_is_attract() -> bool:
	var top := _top()
	return top != null and top is AttractScreenScript


# --- Toast -------------------------------------------------------------------

func _build_toast() -> void:
	_toast = PanelContainer.new()
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast.add_theme_stylebox_override("panel",
			CoinTheme.with_margins(CoinTheme.box(CoinTheme.RAISED, 999, CoinTheme.BORDER, 1), 20, 10))
	CoinTheme.place(_toast, 0.5, 1.0, 0.5, 1.0, 0.0, -120.0, 0.0, -120.0)
	_toast.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_toast.visible = false
	add_child(_toast)
	_toast_label = CoinTheme.make_label("", CoinTheme.body_font(), 14, CoinTheme.TEXT)
	_toast_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_toast.add_child(_toast_label)


func show_toast(text: String) -> void:
	_toast_label.text = text
	var font: Font = CoinTheme.body_font()
	var w := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
	_toast_label.custom_minimum_size = Vector2(minf(w + 2.0, 1000.0), 0)
	# Re-center: shrink the panel to its new minimum around the anchor.
	_toast.set_offset(SIDE_LEFT, 0.0)
	_toast.set_offset(SIDE_RIGHT, 0.0)
	_toast.reset_size()
	_toast.visible = true
	_toast.modulate.a = 1.0
	if _toast_tween != null and _toast_tween.is_valid():
		_toast_tween.kill()
	_toast_tween = create_tween()
	_toast_tween.tween_interval(TOAST_SECONDS)
	_toast_tween.tween_property(_toast, "modulate:a", 0.0, 0.3)
	_toast_tween.tween_callback(_toast.hide)


func _on_dev_launch(command: String) -> void:
	if command == "emulationstation":
		show_toast("Dev mode: would quit to EmulationStation")
	else:
		show_toast("Launch: " + command)
