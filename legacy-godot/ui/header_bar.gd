class_name CoinHeader
extends Control
## Top bar shared by Home and Players: wordmark, section pills, seat squares,
## controller count and clock.

const SECTIONS := ["Home", "Players", "Collections", "All games"]

var _active: int = 0
var _squares: Array = []
var _count_label: Label
var _clock: Label


func _init(active_section: int = 0) -> void:
	_active = active_section
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	position = Vector2(CoinTheme.PAD_X, CoinTheme.PAD_TOP)
	size = Vector2(CoinTheme.CONTENT_W, CoinTheme.HEADER_H)
	_build()


func _ready() -> void:
	InputSetup.controllers_changed.connect(_on_controllers_changed)
	_on_controllers_changed(InputSetup.controller_count())
	var timer := Timer.new()
	timer.wait_time = 1.0
	timer.autostart = true
	timer.timeout.connect(_update_clock)
	add_child(timer)
	_update_clock()


func _build() -> void:
	var left := HBoxContainer.new()
	left.add_theme_constant_override("separation", 28)
	CoinTheme.place(left, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0)
	add_child(left)

	var mark := CoinTheme.make_label("COIN·OP", CoinTheme.wordmark_font(), CoinTheme.SIZE_WORDMARK, CoinTheme.TEXT)
	mark.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	left.add_child(mark)

	var nav := HBoxContainer.new()
	nav.add_theme_constant_override("separation", 4)
	nav.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	left.add_child(nav)
	for i in SECTIONS.size():
		var active := i == _active
		var p := CoinTheme.pill(SECTIONS[i],
				CoinTheme.ACCENT if active else Color(0, 0, 0, 0),
				CoinTheme.GROUND if active else CoinTheme.SECONDARY,
				CoinTheme.SIZE_NAV, 16.0, 6.0)
		p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		nav.add_child(p)

	var right := HBoxContainer.new()
	right.add_theme_constant_override("separation", 16)
	CoinTheme.place(right, 1.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
	right.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	add_child(right)

	var seats := HBoxContainer.new()
	seats.add_theme_constant_override("separation", 6)
	seats.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	right.add_child(seats)
	for i in 4:
		var sq := Panel.new()
		sq.custom_minimum_size = Vector2(22, 22)
		sq.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var seat_color: Color = CoinTheme.PLAYER_COLORS[i]
		sq.add_theme_stylebox_override("panel", CoinTheme.box(seat_color, 5))
		var num := CoinTheme.make_label(str(i + 1), CoinTheme.body_semibold(), 12, CoinTheme.GROUND)
		num.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		num.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		CoinTheme.fill(num)
		sq.add_child(num)
		seats.add_child(sq)
		_squares.append(sq)

	_count_label = CoinTheme.make_label("", CoinTheme.body_font(), 14, CoinTheme.MUTED)
	_count_label.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	right.add_child(_count_label)

	_clock = CoinTheme.make_label("", CoinTheme.body_semibold(), 15, CoinTheme.TEXT)
	_clock.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	right.add_child(_clock)


func _on_controllers_changed(count: int) -> void:
	for i in _squares.size():
		var sq: Panel = _squares[i]
		sq.modulate = Color(1, 1, 1, 1) if i < count else Color(1, 1, 1, 0.25)
	_count_label.text = "%d controller%s" % [count, "" if count == 1 else "s"]


func _update_clock() -> void:
	var t := CoinTheme.clock_text()
	if _clock.text != t:
		_clock.text = t
