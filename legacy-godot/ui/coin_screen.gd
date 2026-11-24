class_name CoinScreen
extends Control
## Base class for every screen on Main's stack.

## Set by Main before the screen enters the tree. Navigation goes through it:
## main.push(screen), main.pop(), main.replace(screen), main.open_detail(game),
## main.goto_section(index), main.show_toast(text), main.request_refresh().
var main: Node = null

## Overlays (the system menu) leave the screen below them visible.
var is_overlay: bool = false

## Nav section index for Home (0) and Players (1); -1 for other screens.
var section: int = -1


## Handle one coin_* action. Return true if it was used.
func on_action(_action: String) -> bool:
	return false


## Rebuild from Library data (after reload, favorite change, returning to it).
func refresh() -> void:
	pass
