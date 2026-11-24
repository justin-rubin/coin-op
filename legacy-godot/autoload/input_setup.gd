extends Node
## InputSetup autoload. Registers the coin_* actions with keyboard and joypad
## defaults, tracks connected controllers, and (best effort) adds joypad button
## bindings from EmulationStation's es_input.cfg.
##
## Joypad events use device = -1 so every controller drives the menu.

signal controllers_changed(count: int)

const DEADZONE := 0.5
const ALL_DEVICES := -1

const ACTIONS: Array[String] = [
	"coin_up", "coin_down", "coin_left", "coin_right",
	"coin_accept", "coin_back", "coin_details", "coin_favorite",
	"coin_prev", "coin_next", "coin_start", "coin_select",
]

const GLYPHS: Dictionary = {
	"coin_accept": "A",
	"coin_back": "B",
	"coin_details": "X",
	"coin_favorite": "Y",
	"coin_prev": "L",
	"coin_next": "R",
	"coin_start": "START",
	"coin_select": "SELECT",
}

## es_input.cfg input name -> action.
const ES_INPUT_ACTIONS: Dictionary = {
	"a": "coin_accept",
	"b": "coin_back",
	"x": "coin_details",
	"y": "coin_favorite",
	"leftshoulder": "coin_prev",
	"rightshoulder": "coin_next",
	"start": "coin_start",
	"select": "coin_select",
}


func _ready() -> void:
	_register_defaults()
	_import_es_input()
	Input.joy_connection_changed.connect(_on_joy_connection_changed)


func controller_count() -> int:
	return Input.get_connected_joypads().size()


func button_glyph(action: String) -> String:
	return str(GLYPHS.get(action, ""))


func _on_joy_connection_changed(_device: int, _connected: bool) -> void:
	controllers_changed.emit(controller_count())


# --- defaults ---------------------------------------------------------------

func _register_defaults() -> void:
	for action in ACTIONS:
		if not InputMap.has_action(action):
			InputMap.add_action(action, DEADZONE)

	_bind_direction("coin_up", KEY_UP, JOY_BUTTON_DPAD_UP, JOY_AXIS_LEFT_Y, -1.0)
	_bind_direction("coin_down", KEY_DOWN, JOY_BUTTON_DPAD_DOWN, JOY_AXIS_LEFT_Y, 1.0)
	_bind_direction("coin_left", KEY_LEFT, JOY_BUTTON_DPAD_LEFT, JOY_AXIS_LEFT_X, -1.0)
	_bind_direction("coin_right", KEY_RIGHT, JOY_BUTTON_DPAD_RIGHT, JOY_AXIS_LEFT_X, 1.0)

	_bind_button("coin_accept", [KEY_ENTER, KEY_KP_ENTER, KEY_Z], JOY_BUTTON_A)
	_bind_button("coin_back", [KEY_ESCAPE, KEY_X], JOY_BUTTON_B)
	_bind_button("coin_details", [KEY_C], JOY_BUTTON_X)
	_bind_button("coin_favorite", [KEY_V], JOY_BUTTON_Y)
	_bind_button("coin_prev", [KEY_Q], JOY_BUTTON_LEFT_SHOULDER)
	_bind_button("coin_next", [KEY_E], JOY_BUTTON_RIGHT_SHOULDER)
	_bind_button("coin_start", [KEY_SPACE], JOY_BUTTON_START)
	_bind_button("coin_select", [KEY_TAB], JOY_BUTTON_BACK)


func _bind_direction(action: String, key: Key, button: JoyButton, axis: JoyAxis, value: float) -> void:
	_add_event(action, _key_event(key))
	_add_event(action, _joy_button_event(button))
	var motion := InputEventJoypadMotion.new()
	motion.device = ALL_DEVICES
	motion.axis = axis
	motion.axis_value = value
	_add_event(action, motion)


func _bind_button(action: String, keys: Array[int], button: JoyButton) -> void:
	for key: int in keys:
		_add_event(action, _key_event(key as Key))
	_add_event(action, _joy_button_event(button))


func _key_event(key: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.physical_keycode = key
	return event


func _joy_button_event(button: JoyButton) -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.device = ALL_DEVICES
	event.button_index = button
	return event


func _add_event(action: String, event: InputEvent) -> void:
	if not InputMap.action_has_event(action, event):
		InputMap.action_add_event(action, event)


# --- es_input.cfg import -----------------------------------------------------

## Reads <inputConfig type="joystick"> blocks and adds a joypad button binding
## for each a/b/x/y/leftshoulder/rightshoulder/start/select input of type
## "button". A button index already bound to a different coin_* action is
## skipped, so an imported binding never makes one press fire two actions
## (ES stores raw SDL joystick indices; Godot reports mapped indices for pads
## it recognises, so the two numbering schemes can disagree).
## Any failure is silent.
func _import_es_input() -> void:
	var home: String = Library.home_dir()
	if home.is_empty():
		return
	var path := home.path_join(".emulationstation/es_input.cfg")
	if not FileAccess.file_exists(path):
		return
	var bindings := _parse_es_input(path)
	var added := 0
	for binding in bindings:
		var action: String = binding["action"]
		var index: int = binding["id"]
		if index < 0 or index >= JOY_BUTTON_SDL_MAX:
			continue
		var bound_to := _action_for_joy_button(index)
		if not bound_to.is_empty() and bound_to != action:
			continue
		var event := InputEventJoypadButton.new()
		event.device = ALL_DEVICES
		event.button_index = index as JoyButton
		if not InputMap.action_has_event(action, event):
			InputMap.action_add_event(action, event)
			added += 1
	if added > 0:
		print("[COIN·OP] es_input.cfg: added %d joypad binding(s)" % added)


## Returns [{action: String, id: int}, ...]; empty on any error.
func _parse_es_input(path: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var parser := XMLParser.new()
	if parser.open(path) != OK:
		return result
	var in_joystick := false
	while parser.read() == OK:
		var node_type := parser.get_node_type()
		if node_type == XMLParser.NODE_ELEMENT:
			var node_name := parser.get_node_name()
			if node_name == "inputConfig":
				in_joystick = parser.get_named_attribute_value_safe("type") == "joystick"
				if parser.is_empty():
					in_joystick = false
			elif node_name == "input" and in_joystick:
				var input_name := parser.get_named_attribute_value_safe("name").to_lower()
				var input_type := parser.get_named_attribute_value_safe("type")
				var id_text := parser.get_named_attribute_value_safe("id")
				if input_type != "button" or not ES_INPUT_ACTIONS.has(input_name):
					continue
				if not id_text.is_valid_int():
					continue
				result.append({
					"action": str(ES_INPUT_ACTIONS[input_name]),
					"id": id_text.to_int(),
				})
		elif node_type == XMLParser.NODE_ELEMENT_END:
			if parser.get_node_name() == "inputConfig":
				in_joystick = false
	return result


func _action_for_joy_button(index: int) -> String:
	for action in ACTIONS:
		for event in InputMap.action_get_events(action):
			var button := event as InputEventJoypadButton
			if button != null and button.button_index == index:
				return action
	return ""
