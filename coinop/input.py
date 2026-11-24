"""Keyboard and joystick input mapped to COIN·OP actions.

Actions: up down left right accept back details favorite prev next start select.

Keyboard: arrows; Enter/Z accept; Escape/X back; C details; V favorite; Q/E
prev/next; Space start; Tab select. A type="keyboard" config in es_input.cfg
adds to (and on conflicts overrides) these keys.

Joysticks: hat 0 and axes 0/1 (deadzone 0.5) always give directions. Buttons
come from es_input.cfg, matched by device GUID, falling back to the first
joystick config in the file, falling back to the defaults below. ES and pygame
both use SDL joystick numbering, so es_input.cfg ids map directly.

Everything except opening a joystick on JOYDEVICEADDED is plain logic over
event objects, so tests can feed synthetic pygame events and register a fake
device with add_device() without hardware or a display.
"""
from __future__ import annotations

import logging
import os
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple

import pygame

log = logging.getLogger("coinop.input")

ACTIONS = (
    "up", "down", "left", "right",
    "accept", "back", "details", "favorite",
    "prev", "next", "start", "select",
)
DIRECTIONS = ("up", "down", "left", "right")

DEADZONE = 0.5
REPEAT_DELAY_MS = 350
REPEAT_INTERVAL_MS = 90

GLYPHS = {
    "accept": "A",
    "back": "B",
    "details": "X",
    "favorite": "Y",
    "prev": "L",
    "next": "R",
    "start": "START",
    "select": "SELECT",
}

DEFAULT_KEYS = {
    pygame.K_UP: "up",
    pygame.K_DOWN: "down",
    pygame.K_LEFT: "left",
    pygame.K_RIGHT: "right",
    pygame.K_RETURN: "accept",
    pygame.K_KP_ENTER: "accept",
    pygame.K_z: "accept",
    pygame.K_ESCAPE: "back",
    pygame.K_x: "back",
    pygame.K_c: "details",
    pygame.K_v: "favorite",
    pygame.K_q: "prev",
    pygame.K_e: "next",
    pygame.K_SPACE: "start",
    pygame.K_TAB: "select",
}

DEFAULT_BUTTONS = {
    0: "accept",
    1: "back",
    2: "details",
    3: "favorite",
    4: "prev",
    5: "next",
    6: "select",
    7: "start",
}

# SDL hat bits, as ES stores them in value="..".
HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT = 1, 2, 4, 8
DEFAULT_HATS = {
    (0, HAT_UP): "up",
    (0, HAT_RIGHT): "right",
    (0, HAT_DOWN): "down",
    (0, HAT_LEFT): "left",
}
DEFAULT_AXES = {
    (0, -1): "left",
    (0, 1): "right",
    (1, -1): "up",
    (1, 1): "down",
}

# es_input.cfg input name -> action.
ES_NAMES = {
    "a": "accept",
    "b": "back",
    "x": "details",
    "y": "favorite",
    "leftshoulder": "prev",
    "pageup": "prev",
    "rightshoulder": "next",
    "pagedown": "next",
    "select": "select",
    "start": "start",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
}
# Analog stick entries: ES records the "up"/"left" half; the other half is the
# opposite sign on the same axis.
ES_STICK_NAMES = {
    "joystick1up": ("up", "down"),
    "joystick1left": ("left", "right"),
}


def _int(text, default=None):
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return default


class DeviceMap:
    """Bindings for one joystick: button id, (hat, bit) and (axis, sign) to action."""

    def __init__(self, buttons: Dict[int, str] = None,
                 hats: Dict[Tuple[int, int], str] = None,
                 axes: Dict[Tuple[int, int], str] = None,
                 source: str = "defaults"):
        self.buttons = dict(DEFAULT_BUTTONS if buttons is None else buttons)
        self.hats = dict(DEFAULT_HATS)
        self.hats.update(hats or {})
        self.axes = dict(DEFAULT_AXES)
        self.axes.update(axes or {})
        self.source = source

    def __repr__(self):
        return "DeviceMap(%s, buttons=%r)" % (self.source, self.buttons)


class InputConfig:
    """One <inputConfig> block from es_input.cfg."""

    def __init__(self, kind: str, name: str = "", guid: str = ""):
        self.kind = kind          # "joystick" or "keyboard"
        self.name = name
        self.guid = guid
        self.inputs = []          # [(es_name, type, id, value)]

    def device_map(self) -> DeviceMap:
        buttons = {}
        hats = {}
        axes = {}
        used_buttons = set()
        for es_name, kind, ident, value in self.inputs:
            if kind == "button":
                used_buttons.add(ident)
            if es_name in ES_STICK_NAMES:
                if kind == "axis" and value != 0:
                    neg, pos = ES_STICK_NAMES[es_name]
                    sign = 1 if value > 0 else -1
                    axes.setdefault((ident, sign), neg)
                    axes.setdefault((ident, -sign), pos)
                continue
            action = ES_NAMES.get(es_name)
            if action is None:
                continue
            if kind == "button":
                buttons[ident] = action
            elif kind == "hat" and value > 0:
                for bit in (HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT):
                    if value & bit:
                        hats[(ident, bit)] = action
            elif kind == "axis" and value != 0:
                axes[(ident, 1 if value > 0 else -1)] = action
        # Fill actions the config does not bind with the default button, as
        # long as that button number is not used by anything in the config
        # (hotkeyenable, triggers, ...), so one press never fires two things.
        bound = set(buttons.values())
        for ident, action in DEFAULT_BUTTONS.items():
            if action not in bound and ident not in used_buttons and ident not in buttons:
                buttons[ident] = action
        return DeviceMap(buttons, hats, axes,
                         source="es_input.cfg %s %s" % (self.name, self.guid))

    def key_map(self) -> Dict[int, str]:
        keys = {}
        for es_name, kind, ident, _value in self.inputs:
            action = ES_NAMES.get(es_name)
            if action is not None and kind == "key":
                keys[ident] = action
        return keys


def parse_es_input(path: str) -> List[InputConfig]:
    """All <inputConfig> blocks in the file; [] on any problem."""
    try:
        root = ET.parse(path).getroot()
    except Exception as exc:  # missing, unreadable, malformed: all non-fatal
        log.warning("cannot read %s: %s", path, exc)
        return []
    configs = []
    try:
        blocks = [root] if root.tag == "inputConfig" else root.iter("inputConfig")
        for block in blocks:
            kind = (block.get("type") or "").strip().lower()
            if kind not in ("joystick", "keyboard"):
                continue
            config = InputConfig(kind, block.get("deviceName") or "",
                                 (block.get("deviceGUID") or "").strip().lower())
            for item in block.iter("input"):
                ident = _int(item.get("id"))
                if ident is None:
                    continue
                config.inputs.append((
                    (item.get("name") or "").strip().lower(),
                    (item.get("type") or "").strip().lower(),
                    ident,
                    _int(item.get("value"), 0),
                ))
            configs.append(config)
    except Exception as exc:
        log.warning("cannot parse %s: %s", path, exc)
    return configs


def _guid_no_crc(guid: str) -> str:
    # SDL >= 2.26 stores a CRC of the device name in GUID bytes 2-3; older SDL
    # (and so an older ES) wrote zeros there. Compare without them.
    guid = guid.lower()
    if len(guid) == 32:
        return guid[:4] + "0000" + guid[8:]
    return guid


class _Held:
    """A direction currently held down by one source."""

    __slots__ = ("direction", "start", "next_due")

    def __init__(self, direction: str):
        self.direction = direction
        self.start = None      # set by the first update() after the press
        self.next_due = None


class InputMapper:
    def __init__(self, home: str):
        self.home = home or ""
        self.keys = dict(DEFAULT_KEYS)
        self.configs = []                 # [InputConfig] (joystick only)
        self.fallback = DeviceMap()       # first joystick config, else defaults
        self.devices = {}                 # instance_id -> DeviceMap
        self.device_info = {}             # instance_id -> (name, guid)
        self._joysticks = {}              # instance_id -> pygame Joystick (keep open)
        self._held = {}                   # source -> _Held, insertion-ordered
        self._axis_state = {}             # (instance_id, axis) -> sign (-1, 0, 1)
        self._hat_state = {}              # (instance_id, hat) -> SDL bitmask
        if self.home:
            self.load_es_input(os.path.join(self.home, ".emulationstation", "es_input.cfg"))

    # -- configuration -------------------------------------------------------

    def load_es_input(self, path: str) -> None:
        if not os.path.isfile(path):
            return
        try:
            configs = parse_es_input(path)
            joysticks = [c for c in configs if c.kind == "joystick"]
            keyboards = [c for c in configs if c.kind == "keyboard"]
            self.configs = joysticks
            self.fallback = joysticks[0].device_map() if joysticks else DeviceMap()
            for config in keyboards:
                self.keys.update(config.key_map())
            log.info("es_input.cfg: %d joystick and %d keyboard config(s)",
                     len(joysticks), len(keyboards))
        except Exception:
            log.exception("es_input.cfg import failed; using defaults")

    def map_for(self, guid: str = "", name: str = "") -> DeviceMap:
        """Bindings for a device: exact GUID, GUID without SDL's name CRC,
        device name, then the first joystick config, then defaults."""
        guid = (guid or "").strip().lower()
        if guid:
            for config in self.configs:
                if config.guid == guid:
                    return config.device_map()
            loose = _guid_no_crc(guid)
            for config in self.configs:
                if config.guid and _guid_no_crc(config.guid) == loose:
                    return config.device_map()
        if name:
            for config in self.configs:
                if config.name == name:
                    return config.device_map()
        return self.fallback

    def add_device(self, instance_id: int, guid: str = "", name: str = "") -> DeviceMap:
        mapping = self.map_for(guid, name)
        self.devices[instance_id] = mapping
        self.device_info[instance_id] = (name, guid)
        log.info("controller %s '%s' guid %s: %s", instance_id, name, guid, mapping.source)
        return mapping

    def remove_device(self, instance_id: int) -> None:
        self.devices.pop(instance_id, None)
        self.device_info.pop(instance_id, None)
        self._joysticks.pop(instance_id, None)
        for source in [s for s in self._held if len(s) > 1 and s[0] != "key" and s[1] == instance_id]:
            del self._held[source]
        for table in (self._axis_state, self._hat_state):
            for key in [k for k in table if k[0] == instance_id]:
                del table[key]

    def controller_count(self) -> int:
        return len(self.devices)

    def glyph(self, action: str) -> str:
        return GLYPHS.get(action, "")

    def holding(self) -> bool:
        """True while a direction is held (the app should keep calling update)."""
        return bool(self._held)

    # -- events --------------------------------------------------------------

    def handle_event(self, event) -> list:
        try:
            return self._handle(event)
        except Exception:
            log.exception("input event %r failed", event)
            return []

    def _handle(self, event) -> list:
        etype = event.type
        if etype == pygame.KEYDOWN:
            action = self.keys.get(event.key)
            if action is None:
                return []
            if action in DIRECTIONS:
                return self._press(("key", event.key), action)
            return [action]
        if etype == pygame.KEYUP:
            self._release(("key", event.key))
            return []
        if etype in (pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP):
            iid = self._instance(event)
            action = self._map(iid).buttons.get(event.button)
            source = ("button", iid, event.button)
            if etype == pygame.JOYBUTTONUP:
                self._release(source)
                return []
            if action is None:
                return []
            if action in DIRECTIONS:
                return self._press(source, action)
            return [action]
        if etype == pygame.JOYHATMOTION:
            return self._hat(self._instance(event), event.hat, event.value)
        if etype == pygame.JOYAXISMOTION:
            return self._axis(self._instance(event), event.axis, event.value)
        if etype == pygame.JOYDEVICEADDED:
            self._open(event.device_index)
            return []
        if etype == pygame.JOYDEVICEREMOVED:
            self.remove_device(event.instance_id)
            return []
        return []

    def update(self, now_ms: int) -> list:
        if not self._held:
            return []
        # Only the most recently pressed held direction repeats.
        held = self._held[list(self._held)[-1]]
        if held.start is None:
            held.start = now_ms
            held.next_due = now_ms + REPEAT_DELAY_MS
            return []
        if now_ms < held.next_due:
            return []
        fired = []
        # One repeat per call; if a frame was very late, resync rather than burst.
        fired.append(held.direction)
        held.next_due += REPEAT_INTERVAL_MS
        if held.next_due <= now_ms:
            held.next_due = now_ms + REPEAT_INTERVAL_MS
        return fired

    # -- internals -----------------------------------------------------------

    @staticmethod
    def _instance(event) -> int:
        iid = getattr(event, "instance_id", None)
        if iid is None:
            iid = getattr(event, "joy", 0)
        return iid

    def _map(self, iid: int) -> DeviceMap:
        mapping = self.devices.get(iid)
        return mapping if mapping is not None else self.fallback

    def _press(self, source, direction: str) -> list:
        if source in self._held:
            del self._held[source]
        self._held[source] = _Held(direction)
        return [direction]

    def _release(self, source) -> None:
        if source not in self._held:
            return
        was_top = list(self._held)[-1] == source
        del self._held[source]
        if was_top and self._held:
            # Restart the delay for whatever is still held underneath.
            last = self._held[list(self._held)[-1]]
            last.start = None
            last.next_due = None

    def _hat(self, iid: int, hat: int, value) -> list:
        x, y = value
        mask = 0
        if y > 0:
            mask |= HAT_UP
        if x > 0:
            mask |= HAT_RIGHT
        if y < 0:
            mask |= HAT_DOWN
        if x < 0:
            mask |= HAT_LEFT
        old = self._hat_state.get((iid, hat), 0)
        self._hat_state[(iid, hat)] = mask
        mapping = self._map(iid)
        fired = []
        for bit in (HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT):
            source = ("hat", iid, hat, bit)
            if old & bit and not mask & bit:
                self._release(source)
        for bit in (HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT):
            if mask & bit and not old & bit:
                action = mapping.hats.get((hat, bit))
                if action is None:
                    continue
                if action in DIRECTIONS:
                    fired.extend(self._press(("hat", iid, hat, bit), action))
                else:
                    fired.append(action)
        return fired

    def _axis(self, iid: int, axis: int, value: float) -> list:
        sign = 0
        if value >= DEADZONE:
            sign = 1
        elif value <= -DEADZONE:
            sign = -1
        old = self._axis_state.get((iid, axis), 0)
        if sign == old:
            return []
        self._axis_state[(iid, axis)] = sign
        source = ("axis", iid, axis)
        self._release(source)
        if sign == 0:
            return []
        action = self._map(iid).axes.get((axis, sign))
        if action is None:
            return []
        if action in DIRECTIONS:
            return self._press(source, action)
        return [action]

    def _open(self, device_index: int) -> None:
        try:
            if not pygame.joystick.get_init():
                pygame.joystick.init()
            joystick = pygame.joystick.Joystick(device_index)
            if hasattr(joystick, "init"):
                joystick.init()
            iid = joystick.get_instance_id()
            if iid in self.devices:
                return
            self._joysticks[iid] = joystick
            self.add_device(iid, joystick.get_guid(), joystick.get_name())
        except Exception as exc:
            log.warning("cannot open joystick %s: %s", device_index, exc)


__all__ = ["ACTIONS", "DIRECTIONS", "GLYPHS", "InputMapper", "DeviceMap",
           "InputConfig", "parse_es_input"]
