extends Node
## Library autoload: the game library read from EmulationStation's files plus the
## COIN·OP stats overlay. The logic lives in scripts/library/library_loader.gd.

signal loaded

const LibraryLoader := preload("res://scripts/library/library_loader.gd")

var _loader: LibraryLoader = null


func _ready() -> void:
	reload()


## Synchronous. Re-reads es_systems.cfg, gamelists, ROM dirs and user://stats.json.
func reload() -> void:
	if _loader == null:
		_loader = LibraryLoader.new()
	_loader.load_all()
	print("COIN·OP: library home %s, %d systems, %d games" % [_loader.home, _loader.systems().size(), _loader.all_games().size()])
	loaded.emit()


func systems() -> Array[Dictionary]:
	return _ensure().systems()


func system_info(system_name: String) -> Dictionary:
	return _ensure().system_info(system_name)


func all_games() -> Array[CoinGame]:
	return _ensure().all_games()


func games_for_players(n: int) -> Array[CoinGame]:
	return _ensure().games_for_players(n)


func recently_played(limit: int = 12) -> Array[CoinGame]:
	return _ensure().recently_played(limit)


func favorites() -> Array[CoinGame]:
	return _ensure().favorites()


func featured() -> CoinGame:
	return _ensure().featured()


func attract_queue() -> Array[CoinGame]:
	return _ensure().attract_queue()


func set_favorite(game: CoinGame, value: bool) -> void:
	_ensure().set_favorite(game, value)


func record_play(game: CoinGame) -> void:
	_ensure().record_play(game)


func home_dir() -> String:
	return _ensure().home


## Covers calls made before _ready() (e.g. from another autoload's _ready()).
func _ensure() -> LibraryLoader:
	if _loader == null:
		_loader = LibraryLoader.new()
		_loader.load_all()
	return _loader
