extends CoinScreen
## Who's playing? Four seat cards (1P..4P) filter a 6-column grid of games
## that seat at least that many players.

const CARD_Y := 152.0
const CARD_H := 124.0
const CARD_W := 284.0
const CARD_GAP := 16.0
const COLS := 6
const TILE_SIZE := Vector2(184, 104)
const STEP_X := 200.0
const STEP_Y := 120.0
const HEAD_Y := 300.0
const GRID_Y := 336.0
const GRID_PAD := 8.0
const SCROLL_TIME := 0.2

var _n: int = 1
var _zone: int = 0          # 0 = cards row, 1 = grid
var _index: int = 0         # focused grid index
var _games: Array = []
var _tiles: Array = []
var _cards: Array = []      # {panel, np, count, outline}
var _grid_clip: Control
var _grid: Control
var _grid_scroll: float = 0.0
var _head: Label
var _empty: Label
var _v_tween: Tween
var _focused_tile: CoinGameTile = null


func _ready() -> void:
	section = 1
	_n = clampi(InputSetup.controller_count(), 1, 4)
	_build()
	refresh()


func _build() -> void:
	add_child(CoinHeader.new(1))

	var title := CoinTheme.make_label("How many are playing?", CoinTheme.heading_font(), 46, CoinTheme.TEXT)
	title.position = Vector2(CoinTheme.PAD_X, 88)
	add_child(title)

	for k in 4:
		var p := Panel.new()
		p.mouse_filter = Control.MOUSE_FILTER_IGNORE
		p.position = Vector2(CoinTheme.PAD_X + float(k) * (CARD_W + CARD_GAP), CARD_Y)
		p.size = Vector2(CARD_W, CARD_H)
		add_child(p)

		var seats := HBoxContainer.new()
		seats.add_theme_constant_override("separation", 6)
		seats.position = Vector2(20, 18)
		p.add_child(seats)
		for s in k + 1:
			var sq := Panel.new()
			sq.custom_minimum_size = Vector2(18, 18)
			sq.mouse_filter = Control.MOUSE_FILTER_IGNORE
			var seat_color: Color = CoinTheme.PLAYER_COLORS[s]
			sq.add_theme_stylebox_override("panel", CoinTheme.box(seat_color, 4, CoinTheme.GROUND, 2))
			seats.add_child(sq)

		var np := CoinTheme.make_label("%dP" % (k + 1), CoinTheme.heading_font(), 46, CoinTheme.TEXT)
		np.position = Vector2(20, 38)
		p.add_child(np)

		var count := CoinTheme.make_label("", CoinTheme.body_font(), 15, CoinTheme.MUTED)
		count.position = Vector2(20, 94)
		p.add_child(count)

		var outline := Panel.new()
		outline.mouse_filter = Control.MOUSE_FILTER_IGNORE
		outline.add_theme_stylebox_override("panel", CoinTheme.ring(CoinTheme.TEXT, 18, 3))
		CoinTheme.place(outline, 0.0, 0.0, 1.0, 1.0, -7.0, -7.0, 7.0, 7.0)
		outline.visible = false
		p.add_child(outline)

		_cards.append({"panel": p, "np": np, "count": count, "outline": outline})

	_head = CoinTheme.make_label("", CoinTheme.body_semibold(), 18, CoinTheme.TEXT)
	_head.position = Vector2(CoinTheme.PAD_X, HEAD_Y)
	add_child(_head)

	_grid_clip = Control.new()
	_grid_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_grid_clip.clip_contents = true
	_grid_clip.position = Vector2(0, GRID_Y - GRID_PAD)
	_grid_clip.size = Vector2(CoinTheme.SCREEN_W, CoinTheme.SCREEN_H - CoinTheme.FOOTER_H - GRID_Y + GRID_PAD)
	add_child(_grid_clip)

	_grid = Control.new()
	_grid.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_grid.position = Vector2(CoinTheme.PAD_X, GRID_PAD)
	_grid_clip.add_child(_grid)

	_empty = CoinTheme.make_label("No games seat that many players.", CoinTheme.body_font(), 16, CoinTheme.MUTED)
	_empty.position = Vector2(CoinTheme.PAD_X, GRID_Y + 8.0)
	_empty.visible = false
	add_child(_empty)

	var hints := CoinHintBar.new()
	hints.set_tip("Press START on every controller to set the count automatically")
	hints.set_hints([
		["coin_accept", "Play"],
		["coin_details", "Details"],
		["coin_back", "Home"],
	])
	add_child(hints)


# --- Data --------------------------------------------------------------------

func refresh() -> void:
	var keep_id := ""
	if _zone == 1:
		var g := _current_game()
		if g != null:
			keep_id = g.id
	for k in 4:
		var c: Dictionary = _cards[k]
		var lbl: Label = c["count"]
		var n_games: int = Library.games_for_players(k + 1).size()
		lbl.text = "%d game%s" % [n_games, "" if n_games == 1 else "s"]
	_rebuild_grid()
	_index = 0
	if keep_id != "":
		for i in _games.size():
			var g2: CoinGame = _games[i]
			if g2.id == keep_id:
				_index = i
				break
	if _games.is_empty():
		_zone = 0
	_style_cards()
	_apply_focus(false)


func _rebuild_grid() -> void:
	if _v_tween != null and _v_tween.is_valid():
		_v_tween.kill()
	CoinTheme.clear(_grid)
	_tiles.clear()
	_focused_tile = null
	_grid_scroll = 0.0
	_grid.position.y = GRID_PAD
	_games = Library.games_for_players(_n)
	for i in _games.size():
		var g: CoinGame = _games[i]
		var t := CoinGameTile.new(g, TILE_SIZE, 18)
		t.position = Vector2(float(i % COLS) * STEP_X, float(floori(float(i) / COLS)) * STEP_Y)
		_grid.add_child(t)
		_tiles.append(t)
	_head.text = "Everything in your library" if _n == 1 else "Games that seat %d or more at once" % _n
	_empty.visible = _games.is_empty()


func _current_game() -> CoinGame:
	if _index < 0 or _index >= _games.size():
		return null
	var g: CoinGame = _games[_index]
	return g


func _set_n(k: int) -> void:
	k = clampi(k, 1, 4)
	if k == _n:
		return
	_n = k
	_index = 0
	_rebuild_grid()
	if _games.is_empty():
		_zone = 0
	_style_cards()
	_apply_focus(false)


# --- Focus and scrolling -----------------------------------------------------

func _style_cards() -> void:
	for k in 4:
		var c: Dictionary = _cards[k]
		var sel := (k + 1) == _n
		var p: Panel = c["panel"]
		if sel:
			p.add_theme_stylebox_override("panel", CoinTheme.box(CoinTheme.ACCENT, 14))
		else:
			p.add_theme_stylebox_override("panel", CoinTheme.box(CoinTheme.SURFACE, 14, CoinTheme.BORDER, 1))
		var np: Label = c["np"]
		np.add_theme_color_override("font_color", CoinTheme.GROUND if sel else CoinTheme.TEXT)
		var cnt: Label = c["count"]
		cnt.add_theme_color_override("font_color", Color(CoinTheme.GROUND, 0.8) if sel else CoinTheme.MUTED)
		var outline: Panel = c["outline"]
		outline.visible = sel and _zone == 0


func _apply_focus(animate: bool) -> void:
	_style_cards()
	if _focused_tile != null and is_instance_valid(_focused_tile):
		_focused_tile.set_focused(false)
	_focused_tile = null
	if _zone == 1 and _index < _tiles.size():
		var t: CoinGameTile = _tiles[_index]
		t.set_focused(true)
		_focused_tile = t
		_scroll_to_index(animate)
	elif _zone == 0:
		_scroll_to(0.0, animate)
	_load_visible_art()


func _scroll_to_index(animate: bool) -> void:
	var view_h := _grid_clip.size.y - GRID_PAD * 2.0
	var top := float(floori(float(_index) / COLS)) * STEP_Y
	var bottom := top + TILE_SIZE.y
	var s := _grid_scroll
	if top < s:
		s = top
	elif bottom > s + view_h:
		s = bottom - view_h
	_scroll_to(s, animate)


func _scroll_to(s: float, animate: bool) -> void:
	_grid_scroll = s
	var target := GRID_PAD - s
	if _v_tween != null and _v_tween.is_valid():
		_v_tween.kill()
	if not animate or not is_inside_tree():
		_grid.position.y = target
		return
	_v_tween = create_tween()
	_v_tween.tween_property(_grid, "position:y", target, SCROLL_TIME).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _load_visible_art() -> void:
	var first_row := maxi(0, floori(_grid_scroll / STEP_Y) - 1)
	var last_row := first_row + 5
	for i in range(first_row * COLS, mini(_tiles.size(), (last_row + 1) * COLS)):
		var t: CoinGameTile = _tiles[i]
		t.load_art()


func _move_grid(delta: int) -> void:
	var count := _games.size()
	if count == 0:
		return
	var row := floori(float(_index) / COLS)
	var ni := _index + delta
	if delta == 1 or delta == -1:
		if ni < 0 or ni >= count or floori(float(ni) / COLS) != row:
			return
	elif ni >= count:
		if floori(float(count - 1) / COLS) > row:
			ni = count - 1
		else:
			return
	elif ni < 0:
		return
	_index = ni
	_apply_focus(true)


func _enter_grid() -> void:
	if _games.is_empty():
		return
	_zone = 1
	_index = clampi(_index, 0, _games.size() - 1)
	_apply_focus(true)


# --- Input -------------------------------------------------------------------

func on_action(action: String) -> bool:
	match action:
		"coin_left":
			if _zone == 0:
				_set_n(_n - 1)
			else:
				_move_grid(-1)
		"coin_right":
			if _zone == 0:
				_set_n(_n + 1)
			else:
				_move_grid(1)
		"coin_down":
			if _zone == 0:
				_enter_grid()
			else:
				_move_grid(COLS)
		"coin_up":
			if _zone == 1:
				if _index < COLS:
					_zone = 0
					_apply_focus(true)
				else:
					_move_grid(-COLS)
		"coin_accept":
			if _zone == 0:
				_enter_grid()
			else:
				var g := _current_game()
				if g != null:
					Launcher.launch(g)
					if not Launcher.in_loop():
						refresh()
		"coin_details":
			if _zone == 1:
				main.open_detail(_current_game())
		"coin_favorite":
			if _zone == 1:
				var fav_game := _current_game()
				if fav_game != null:
					Library.set_favorite(fav_game, not fav_game.favorite)
		"coin_start":
			# Every controller pressing START ends with the count matching the
			# connected controllers; use that directly.
			_set_n(clampi(InputSetup.controller_count(), 1, 4))
		"coin_back", "coin_prev", "coin_next":
			main.goto_section(0)
		_:
			return false
	return true
