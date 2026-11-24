extends CoinScreen
## Game detail: art, title, meta, description, Play / Favorite / Back, the
## cabinet control map and the emulator command line.

const ART_SIZE := Vector2(620, 349)
const COL_X := 704.0
const COL_W := 528.0
const CABINET_BUTTONS := [["A", "B", "C"], ["X", "Y", "Z"]]

## Set by Main before push.
var game: CoinGame = null

var _buttons: Array = []
var _focus: int = 0


class StickIcon extends Control:
	func _draw() -> void:
		var c := size / 2.0
		var r := minf(size.x, size.y) / 2.0 - 2.0
		draw_arc(c, r, 0.0, TAU, 56, CoinTheme.MUTED, 2.0, true)
		draw_circle(c, r * 0.42, CoinTheme.ACCENT)
		# Small direction ticks.
		for i in 4:
			var a := float(i) * TAU / 4.0
			var dir := Vector2(cos(a), sin(a))
			draw_line(c + dir * (r * 0.68), c + dir * (r * 0.84), CoinTheme.MUTED, 2.0, true)


func _ready() -> void:
	_build()


func refresh() -> void:
	if game != null:
		for g in Library.all_games():
			var cg: CoinGame = g
			if cg.id == game.id:
				game = cg
				break
	_build()


func _build() -> void:
	CoinTheme.clear(self)
	_buttons.clear()

	var back := HBoxContainer.new()
	back.add_theme_constant_override("separation", 8)
	back.position = Vector2(CoinTheme.PAD_X, CoinTheme.PAD_TOP)
	back.size = Vector2(300, CoinTheme.HEADER_H)
	add_child(back)
	var back_glyph := CoinGlyph.new(CoinTheme.glyph_for("coin_back"), 22.0, CoinGlyph.Look.OUTLINE, CoinTheme.MUTED, CoinTheme.SECONDARY)
	back_glyph.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	back.add_child(back_glyph)
	var back_label := CoinTheme.make_label("‹ Back", CoinTheme.body_semibold(), 16, CoinTheme.SECONDARY)
	back_label.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	back.add_child(back_label)

	var hints := CoinHintBar.new()
	hints.set_hints([
		["coin_accept", "Select"],
		["coin_favorite", "Favorite"],
		["coin_back", "Back"],
	])
	add_child(hints)

	if game == null:
		var missing := CoinTheme.make_label("This game is no longer in the library.", CoinTheme.body_font(), 18, CoinTheme.SECONDARY)
		missing.position = Vector2(CoinTheme.PAD_X, 120)
		add_child(missing)
		return

	var art := CoinGameTile.new(game, ART_SIZE, 72, true)
	art.position = Vector2(CoinTheme.PAD_X, 92)
	add_child(art)
	art.load_art()

	var col := VBoxContainer.new()
	col.position = Vector2(COL_X, 88)
	col.size = Vector2(COL_W, 520)
	col.add_theme_constant_override("separation", 12)
	add_child(col)

	var title := CoinTheme.make_label(game.name, CoinTheme.heading_font(), 50, CoinTheme.TEXT)
	title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.max_lines_visible = 2
	title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title.add_theme_constant_override("line_spacing", -8)
	col.add_child(title)

	var meta_text := game.meta_line()
	meta_text = game.players_label() if meta_text == "" else meta_text + " · " + game.players_label()
	var meta := CoinTheme.make_label(meta_text, CoinTheme.body_font(), 16, CoinTheme.MUTED)
	meta.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	col.add_child(meta)

	if game.desc.strip_edges() != "":
		var desc := CoinTheme.make_label(game.desc.strip_edges(), CoinTheme.body_font(), 14, CoinTheme.SECONDARY)
		desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		desc.max_lines_visible = 2
		desc.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		col.add_child(desc)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	col.add_child(row)
	var play := CoinTheme.action_button("coin_accept", "Play", true)
	var fav := CoinTheme.action_button("coin_favorite", "Unfavorite" if game.favorite else "Favorite", false)
	var back_btn := CoinTheme.action_button("coin_back", "Back", false)
	for b in [play, fav, back_btn]:
		row.add_child(b)
		_buttons.append(b)
	_focus = clampi(_focus, 0, _buttons.size() - 1)
	_style_buttons()

	col.add_child(_build_controls_panel())

	# Emulator command line, above the footer.
	var cmd_caption := CoinTheme.make_label("Emulator command", CoinTheme.body_semibold(), 13, CoinTheme.MUTED)
	cmd_caption.position = Vector2(CoinTheme.PAD_X, 630)
	add_child(cmd_caption)
	var rom_name := game.rom_path.get_file()
	var rom := CoinTheme.make_label(rom_name, CoinTheme.body_font(), 13, CoinTheme.MUTED)
	rom.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	rom.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	rom.position = Vector2(1232 - 240, 630)
	rom.size = Vector2(240, 20)
	add_child(rom)
	var cmd := CoinTheme.make_label(Launcher.build_command(game), CoinTheme.body_font(), 13, CoinTheme.MUTED)
	cmd.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	cmd.position = Vector2(CoinTheme.PAD_X + 150.0, 630)
	cmd.size = Vector2(1232 - 240 - 24 - (CoinTheme.PAD_X + 150.0), 20)
	add_child(cmd)


func _build_controls_panel() -> PanelContainer:
	var panel := PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel",
			CoinTheme.with_margins(CoinTheme.box(CoinTheme.SURFACE, 14, CoinTheme.RAISED, 1), 20, 16))
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	panel.add_child(v)

	v.add_child(CoinTheme.make_label("Cabinet controls", CoinTheme.body_semibold(), 14, CoinTheme.SECONDARY))

	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 34)
	v.add_child(h)

	var stick_box := VBoxContainer.new()
	stick_box.add_theme_constant_override("separation", 4)
	stick_box.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(stick_box)
	var stick := StickIcon.new()
	stick.custom_minimum_size = Vector2(76, 76)
	stick.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stick_box.add_child(stick)
	var move := CoinTheme.make_label("Move", CoinTheme.body_font(), 12, CoinTheme.TEXT)
	move.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	stick_box.add_child(move)

	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 6)
	h.add_child(grid)
	var roles := _button_roles()
	for line in CABINET_BUTTONS:
		for letter in line:
			var key: String = letter
			var cell := VBoxContainer.new()
			cell.add_theme_constant_override("separation", 2)
			cell.custom_minimum_size = Vector2(72, 0)
			var used := roles.has(key)
			var glyph: CoinGlyph
			if used:
				glyph = CoinGlyph.new(key, 40.0, CoinGlyph.Look.FILLED, CoinTheme.ACCENT, CoinTheme.GROUND)
			else:
				glyph = CoinGlyph.new(key, 40.0, CoinGlyph.Look.DASHED, CoinTheme.MUTED, CoinTheme.MUTED)
			glyph.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
			cell.add_child(glyph)
			var role_text: String = roles[key] if used else "Unused"
			var lbl := CoinTheme.make_label(role_text, CoinTheme.body_font(), 12, CoinTheme.TEXT if used else CoinTheme.MUTED)
			lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			cell.add_child(lbl)
			grid.add_child(cell)

	v.add_child(CoinTheme.make_label("Coin: SELECT    Start: START", CoinTheme.body_font(), 13, CoinTheme.MUTED))
	return panel


## v1 guess at what the buttons do, from the genre.
func _button_roles() -> Dictionary:
	var g := game.genre.to_lower()
	if "beat" in g or "fight" in g or "run" in g:
		return {"A": "Attack", "B": "Jump"}
	if "shoot" in g or "shmup" in g:
		return {"A": "Fire", "B": "Bomb"}
	return {"A": "Action"}


func _style_buttons() -> void:
	for i in _buttons.size():
		var b: PanelContainer = _buttons[i]
		b.add_theme_stylebox_override("panel", CoinTheme.button_style(i == 0, i == _focus))


func _toggle_favorite() -> void:
	if game == null:
		return
	Library.set_favorite(game, not game.favorite)
	if _buttons.size() > 1:
		CoinTheme.set_button_text(_buttons[1], "Unfavorite" if game.favorite else "Favorite")


func on_action(action: String) -> bool:
	match action:
		"coin_left":
			if not _buttons.is_empty():
				_focus = maxi(0, _focus - 1)
				_style_buttons()
		"coin_right":
			if not _buttons.is_empty():
				_focus = mini(_buttons.size() - 1, _focus + 1)
				_style_buttons()
		"coin_accept":
			if game == null or _focus == 2:
				main.pop()
			elif _focus == 0:
				Launcher.launch(game)
			else:
				_toggle_favorite()
		"coin_start":
			if game != null:
				Launcher.launch(game)
		"coin_favorite":
			_toggle_favorite()
		"coin_back":
			main.pop()
		_:
			return false
	return true
