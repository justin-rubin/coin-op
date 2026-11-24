extends CoinScreen
## Home: a hero block that always shows the focused game, then horizontal rows
## (Continue playing, Four-player co-op, Favorites, All games).

const TILE_SIZE := Vector2(212, 120)
const TILE_STEP := 228.0
const ROW_H := 176.0
const ROW_TILE_Y := 34.0
const ROWS_TOP_PAD := 8.0
const HERO_Y := 92.0
const HERO_SIZE := Vector2(462, 260)
const INFO_X := 550.0
const ROWS_Y := 368.0
const VIEW_LEFT := 48.0
const VIEW_RIGHT := 1232.0
const SCROLL_TIME := 0.18

var _hero_holder: Control
var _hero_id: String = ""
var _info: VBoxContainer
var _eyebrow: Label
var _title: Label
var _meta: Label
var _chips: HBoxContainer
var _rows_clip: Control
var _rows_content: Control
var _empty: Label
var _hints: CoinHintBar

## Each row: {title, games: Array, tiles: Array, strip: Control, col: int,
## offset: float, y: float, tween: Tween}
var _rows: Array = []
var _row: int = 0
var _focused_tile: CoinGameTile = null
var _v_tween: Tween


func _ready() -> void:
	section = 0
	_build()
	refresh()


func _build() -> void:
	add_child(CoinHeader.new(0))

	_hero_holder = Control.new()
	_hero_holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hero_holder.position = Vector2(VIEW_LEFT, HERO_Y)
	_hero_holder.size = HERO_SIZE
	add_child(_hero_holder)

	_info = VBoxContainer.new()
	_info.position = Vector2(INFO_X, HERO_Y + 6.0)
	_info.size = Vector2(VIEW_RIGHT - INFO_X, HERO_SIZE.y - 6.0)
	_info.add_theme_constant_override("separation", 10)
	add_child(_info)

	_eyebrow = CoinTheme.make_label("", CoinTheme.spaced(CoinTheme.body_semibold(), 2), 13, CoinTheme.ACCENT)
	_info.add_child(_eyebrow)

	_title = CoinTheme.make_label("", CoinTheme.heading_font(), 58, CoinTheme.TEXT)
	_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_title.max_lines_visible = 2
	_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_title.add_theme_constant_override("line_spacing", -10)
	_info.add_child(_title)

	_meta = CoinTheme.make_label("", CoinTheme.body_font(), 17, CoinTheme.MUTED)
	_meta.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_info.add_child(_meta)

	_chips = HBoxContainer.new()
	_chips.add_theme_constant_override("separation", 8)
	_info.add_child(_chips)

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 12)
	_info.add_child(buttons)
	buttons.add_child(CoinTheme.action_button("coin_accept", "Play", true))
	buttons.add_child(CoinTheme.action_button("coin_details", "Details", false))

	_rows_clip = Control.new()
	_rows_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rows_clip.clip_contents = true
	_rows_clip.position = Vector2(0, ROWS_Y)
	_rows_clip.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H - CoinTheme.FOOTER_H - ROWS_Y)
	add_child(_rows_clip)

	_rows_content = Control.new()
	_rows_content.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rows_clip.add_child(_rows_content)

	_empty = CoinTheme.make_label("No games found. Check es_systems.cfg and your ROM folders, then choose Reload library from the SELECT menu.",
			CoinTheme.body_font(), 18, CoinTheme.SECONDARY)
	_empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_empty.position = Vector2(240, 300)
	_empty.size = Vector2(800, 80)
	_empty.visible = false
	add_child(_empty)

	_hints = CoinHintBar.new()
	_hints.set_hints([
		["coin_accept", "Play"],
		["coin_details", "Details"],
		["coin_favorite", "Favorite"],
		["coin_next", "Players"],
		["coin_select", "Menu"],
	])
	add_child(_hints)


# --- Data --------------------------------------------------------------------

func refresh() -> void:
	var keep_title := ""
	var keep_id := ""
	if not _rows.is_empty():
		var r: Dictionary = _rows[_row]
		keep_title = r["title"]
		var cur := _current_game()
		if cur != null:
			keep_id = cur.id
	if keep_id == "":
		var f: CoinGame = Library.featured()
		if f != null:
			keep_id = f.id

	_clear_rows()
	var defs: Array = [
		["Continue playing", Library.recently_played()],
		["Four-player co-op", Library.games_for_players(4)],
		["Favorites", Library.favorites()],
		["All games", Library.all_games()],
	]
	var y := ROWS_TOP_PAD
	for d in defs:
		var games: Array = d[1]
		if games.is_empty():
			continue
		var row_title: String = d[0]
		var label := CoinTheme.make_label(row_title, CoinTheme.body_semibold(), 17, CoinTheme.TEXT)
		label.position = Vector2(VIEW_LEFT, y)
		_rows_content.add_child(label)
		var count := CoinTheme.make_label(str(games.size()), CoinTheme.body_font(), 14, CoinTheme.MUTED)
		count.position = Vector2(VIEW_LEFT + label.get_minimum_size().x + 10.0, y + 2.0)
		_rows_content.add_child(count)

		var strip := Control.new()
		strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		strip.position = Vector2(VIEW_LEFT, y + ROW_TILE_Y)
		_rows_content.add_child(strip)
		var tiles: Array = []
		for i in games.size():
			var g: CoinGame = games[i]
			var t := CoinGameTile.new(g, TILE_SIZE, CoinTheme.SIZE_TILE_NAME)
			t.position = Vector2(float(i) * TILE_STEP, 0.0)
			strip.add_child(t)
			tiles.append(t)
		_rows.append({
			"title": row_title, "games": games, "tiles": tiles, "strip": strip,
			"col": 0, "offset": 0.0, "y": y, "tween": null,
		})
		y += ROW_H
	_rows_content.size = Vector2(CoinTheme.SCREEN_W, y)
	_rows_content.position = Vector2.ZERO

	var empty := _rows.is_empty()
	_empty.visible = empty
	_info.visible = not empty
	_hero_holder.visible = not empty
	_hero_id = ""
	_restore_focus(keep_title, keep_id)
	_apply_focus(false)


func _clear_rows() -> void:
	if _v_tween != null and _v_tween.is_valid():
		_v_tween.kill()
	CoinTheme.clear(_rows_content)
	_rows.clear()
	_focused_tile = null
	_row = 0


func _restore_focus(title: String, id: String) -> void:
	_row = 0
	if id == "":
		return
	# First the same row by title, then any row holding the game.
	for pass_i in 2:
		for ri in _rows.size():
			var r: Dictionary = _rows[ri]
			if pass_i == 0 and str(r["title"]) != title:
				continue
			var games: Array = r["games"]
			for gi in games.size():
				var g: CoinGame = games[gi]
				if g.id == id:
					_row = ri
					r["col"] = gi
					return


func _current_game() -> CoinGame:
	if _rows.is_empty():
		return null
	var r: Dictionary = _rows[_row]
	var games: Array = r["games"]
	var g: CoinGame = games[int(r["col"])]
	return g


# --- Focus and scrolling -----------------------------------------------------

func _apply_focus(animate: bool) -> void:
	if _rows.is_empty():
		CoinTheme.clear(_hero_holder)
		return
	var r: Dictionary = _rows[_row]
	var tiles: Array = r["tiles"]
	var t: CoinGameTile = tiles[int(r["col"])]
	if _focused_tile != null and is_instance_valid(_focused_tile) and _focused_tile != t:
		_focused_tile.set_focused(false)
	t.set_focused(true)
	_focused_tile = t
	_scroll_row_to_col(r, animate)
	_scroll_rows(animate)
	_load_visible_art()
	_set_hero(t.game, animate)


func _scroll_row_to_col(r: Dictionary, animate: bool) -> void:
	var col: int = r["col"]
	var offset: float = r["offset"]
	var view_w := VIEW_RIGHT - VIEW_LEFT
	var tile_x := float(col) * TILE_STEP + offset
	if tile_x < 0.0:
		offset = -float(col) * TILE_STEP
	elif tile_x + TILE_SIZE.x > view_w:
		offset = view_w - TILE_SIZE.x - float(col) * TILE_STEP
	r["offset"] = offset
	var strip: Control = r["strip"]
	var old: Tween = r["tween"]
	if old != null and old.is_valid():
		old.kill()
	var target_x := VIEW_LEFT + offset
	if not animate or not is_inside_tree():
		strip.position.x = target_x
		return
	var tw := create_tween()
	tw.tween_property(strip, "position:x", target_x, SCROLL_TIME).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	r["tween"] = tw


func _scroll_rows(animate: bool) -> void:
	var r: Dictionary = _rows[_row]
	var view_h := _rows_clip.size.y
	var target := -(float(r["y"]) - ROWS_TOP_PAD)
	var min_y := minf(0.0, view_h - _rows_content.size.y)
	target = clampf(target, min_y, 0.0)
	if _v_tween != null and _v_tween.is_valid():
		_v_tween.kill()
	if not animate or not is_inside_tree():
		_rows_content.position.y = target
		return
	_v_tween = create_tween()
	_v_tween.tween_property(_rows_content, "position:y", target, SCROLL_TIME + 0.04).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _load_visible_art() -> void:
	var per_view := int(ceil((VIEW_RIGHT - VIEW_LEFT) / TILE_STEP)) + 2
	for ri in range(maxi(0, _row - 1), mini(_rows.size(), _row + 3)):
		var r: Dictionary = _rows[ri]
		var tiles: Array = r["tiles"]
		var offset: float = r["offset"]
		var first := maxi(0, int(floor(-offset / TILE_STEP)) - 1)
		var last := mini(tiles.size() - 1, first + per_view)
		for i in range(first, last + 1):
			var t: CoinGameTile = tiles[i]
			t.load_art()


func _move_col(delta: int) -> void:
	var r: Dictionary = _rows[_row]
	var tiles: Array = r["tiles"]
	var c := clampi(int(r["col"]) + delta, 0, tiles.size() - 1)
	if c == int(r["col"]):
		return
	r["col"] = c
	_apply_focus(true)


func _move_row(delta: int) -> void:
	var nr := clampi(_row + delta, 0, _rows.size() - 1)
	if nr == _row:
		return
	_row = nr
	_apply_focus(true)


# --- Hero --------------------------------------------------------------------

func _set_hero(g: CoinGame, animate: bool) -> void:
	_eyebrow.text = ("Full cabinet pick" if g.players_max >= 3 else "Featured").to_upper()
	_title.text = g.name
	_title.add_theme_font_size_override("font_size", 58 if g.name.length() <= 16 else 46)
	_meta.text = g.meta_line()
	CoinTheme.clear(_chips)
	_chips.add_child(CoinTheme.pill(g.players_label(), CoinTheme.RAISED, CoinTheme.SECONDARY, 13, 12.0, 5.0))
	if g.playcount > 0:
		_chips.add_child(CoinTheme.pill("Played %d×" % g.playcount, CoinTheme.RAISED, CoinTheme.SECONDARY, 13, 12.0, 5.0))
	if g.favorite:
		_chips.add_child(CoinTheme.pill("Favorite", CoinTheme.RAISED, CoinTheme.ACCENT, 13, 12.0, 5.0))

	if g.id == _hero_id:
		return
	_hero_id = g.id
	CoinTheme.clear(_hero_holder)
	var art := CoinGameTile.new(g, HERO_SIZE, 64, true)
	_hero_holder.add_child(art)
	art.load_art()
	if animate and is_inside_tree():
		_hero_holder.modulate.a = 0.4
		create_tween().tween_property(_hero_holder, "modulate:a", 1.0, 0.18)
	else:
		_hero_holder.modulate.a = 1.0


# --- Input -------------------------------------------------------------------

func on_action(action: String) -> bool:
	if _rows.is_empty():
		if action == "coin_prev" or action == "coin_next":
			main.goto_section(1)
			return true
		return false
	match action:
		"coin_left":
			_move_col(-1)
		"coin_right":
			_move_col(1)
		"coin_up":
			_move_row(-1)
		"coin_down":
			_move_row(1)
		"coin_accept", "coin_start":
			var g := _current_game()
			Launcher.launch(g)
			if not Launcher.in_loop():
				refresh()
		"coin_details":
			main.open_detail(_current_game())
		"coin_favorite":
			var fav_game := _current_game()
			Library.set_favorite(fav_game, not fav_game.favorite)
			refresh()
		"coin_prev", "coin_next":
			main.goto_section(1)
		_:
			return false
	return true
