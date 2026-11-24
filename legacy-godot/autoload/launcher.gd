extends Node
## Launcher autoload. Turns a CoinGame into the shell command EmulationStation
## would run, and hands it to pi/coinop-loop.sh through a file.
##
## In the loop (env COINOP_LOOP == "1"):
##   launch()                   writes the command to $COINOP_LAUNCH_FILE, quits 0.
##   quit_to_emulationstation() removes the launch file, creates $COINOP_ES_MARKER,
##                              quits 10.
## xinit does not forward the client's exit code, so the files are what the loop
## script actually reads; the exit codes are kept for anything run without xinit.
##
## Outside the loop (development on a Mac) both just print and emit dev_launch.

signal dev_launch(command: String)

const DEFAULT_LAUNCH_FILE := "/tmp/coinop-launch.sh"
const DEFAULT_ES_MARKER := "/tmp/coinop-to-es"
const EXIT_LAUNCH := 0
const EXIT_TO_ES := 10


func in_loop() -> bool:
	return OS.get_environment("COINOP_LOOP") == "1"


func build_command(game: CoinGame) -> String:
	if game == null:
		return ""
	var info: Dictionary = Library.system_info(game.system)
	var command: String = str(info.get("command", "")).strip_edges()
	if command.is_empty():
		push_warning("Launcher: no command for system '%s'" % game.system)
		return ""
	var rom: String = game.rom_path
	command = command.replace("%ROM_RAW%", rom)
	command = command.replace("%ROM%", shell_quote(rom))
	command = command.replace("%BASENAME%", rom.get_file().get_basename())
	command = command.replace("%SYSTEM%", game.system)
	return command


func launch(game: CoinGame) -> void:
	var command := build_command(game)
	if command.is_empty():
		push_warning("Launcher: nothing to launch")
		return
	Library.record_play(game)
	if in_loop():
		_remove_file(_es_marker_path())
		if not _write_file(_launch_file_path(), command + "\n"):
			push_error("Launcher: could not write launch file, not quitting")
			return
		get_tree().quit(EXIT_LAUNCH)
	else:
		print("[COIN·OP] launch: ", command)
		dev_launch.emit(command)


func quit_to_emulationstation() -> void:
	if in_loop():
		var launch_file := _launch_file_path()
		_remove_file(launch_file)
		if FileAccess.file_exists(launch_file):
			# Could not delete it; blank it so the loop reads "no launch".
			_write_file(launch_file, "")
		_write_file(_es_marker_path(), "emulationstation\n")
		get_tree().quit(EXIT_TO_ES)
	else:
		print("[COIN·OP] quit to EmulationStation (dev mode, not quitting)")
		dev_launch.emit("emulationstation")


## POSIX single-quote escaping: wrap in '...' and turn each ' into '\''.
static func shell_quote(value: String) -> String:
	return "'" + value.replace("'", "'\\''") + "'"


func _launch_file_path() -> String:
	var path := OS.get_environment("COINOP_LAUNCH_FILE")
	return path if not path.is_empty() else DEFAULT_LAUNCH_FILE


func _es_marker_path() -> String:
	var path := OS.get_environment("COINOP_ES_MARKER")
	return path if not path.is_empty() else DEFAULT_ES_MARKER


func _write_file(path: String, text: String) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("Launcher: cannot write %s (error %d)" % [path, FileAccess.get_open_error()])
		return false
	file.store_string(text)
	file.flush()
	file.close()
	return true


func _remove_file(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(path)
