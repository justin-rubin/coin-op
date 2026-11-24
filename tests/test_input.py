from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from coinop.input import InputMapper, parse_es_input  # noqa: E402

E = pygame.event.Event

GUID_PAD = "030000005e0400008e02000014010000"
GUID_ENC = "03000000c01600008704000011010000"

ES_INPUT = """<?xml version="1.0"?>
<inputList>
  <inputConfig type="keyboard" deviceName="Keyboard" deviceGUID="-1">
    <input name="a" type="key" id="{lctrl}" value="1"/>
    <input name="b" type="key" id="{lalt}" value="1"/>
    <input name="up" type="key" id="{w}" value="1"/>
  </inputConfig>
  <inputConfig type="joystick" deviceName="Arcade Encoder" deviceGUID="{enc}">
    <input name="a" type="button" id="3" value="1"/>
    <input name="b" type="button" id="2" value="1"/>
    <input name="start" type="button" id="9" value="1"/>
    <input name="select" type="button" id="8" value="1"/>
    <input name="hotkeyenable" type="button" id="8" value="1"/>
    <input name="pageup" type="button" id="4" value="1"/>
    <input name="up" type="axis" id="1" value="-1"/>
    <input name="down" type="axis" id="1" value="1"/>
    <input name="left" type="axis" id="0" value="-1"/>
    <input name="right" type="axis" id="0" value="1"/>
  </inputConfig>
  <inputConfig type="joystick" deviceName="X360 Pad" deviceGUID="{pad}">
    <input name="a" type="button" id="1" value="1"/>
    <input name="b" type="button" id="0" value="1"/>
    <input name="up" type="hat" id="0" value="1"/>
    <input name="up" type="button" id="13" value="1"/>
    <input name="joystick1up" type="axis" id="4" value="-1"/>
    <input name="joystick1left" type="axis" id="3" value="-1"/>
  </inputConfig>
</inputList>
"""


def write_cfg(tmp_path, text=None):
    d = tmp_path / ".emulationstation"
    d.mkdir()
    if text is None:
        text = ES_INPUT.format(lctrl=pygame.K_LCTRL, lalt=pygame.K_LALT, w=pygame.K_w,
                               enc=GUID_ENC, pad=GUID_PAD)
    (d / "es_input.cfg").write_text(text)
    return str(tmp_path)


def key(k, down=True):
    return E(pygame.KEYDOWN if down else pygame.KEYUP, key=k, mod=0)


def btn(b, iid=0, down=True):
    return E(pygame.JOYBUTTONDOWN if down else pygame.JOYBUTTONUP, instance_id=iid, button=b, joy=iid)


def axis(a, v, iid=0):
    return E(pygame.JOYAXISMOTION, instance_id=iid, axis=a, value=v, joy=iid)


def hat(v, iid=0, h=0):
    return E(pygame.JOYHATMOTION, instance_id=iid, hat=h, value=v, joy=iid)


def test_keyboard_defaults(tmp_path):
    m = InputMapper(str(tmp_path))
    expect = {
        pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
        pygame.K_RETURN: "accept", pygame.K_z: "accept", pygame.K_ESCAPE: "back", pygame.K_x: "back",
        pygame.K_c: "details", pygame.K_v: "favorite", pygame.K_q: "prev", pygame.K_e: "next",
        pygame.K_SPACE: "start", pygame.K_TAB: "select",
    }
    for k, action in expect.items():
        assert m.handle_event(key(k)) == [action]
        m.handle_event(key(k, down=False))
    assert m.handle_event(key(pygame.K_F12)) == []
    assert m.handle_event(key(pygame.K_c, down=False)) == []


def test_glyphs_and_counts(tmp_path):
    m = InputMapper(str(tmp_path))
    assert m.glyph("accept") == "A"
    assert m.glyph("select") == "SELECT"
    assert m.glyph("up") == ""
    assert m.controller_count() == 0
    m.add_device(5, GUID_PAD, "X360 Pad")
    assert m.controller_count() == 1
    m.handle_event(E(pygame.JOYDEVICEREMOVED, instance_id=5))
    assert m.controller_count() == 0


def test_joystick_defaults_without_config(tmp_path):
    m = InputMapper(str(tmp_path))
    m.add_device(0, "ffff")
    names = ["accept", "back", "details", "favorite", "prev", "next", "select", "start"]
    for b, action in enumerate(names):
        assert m.handle_event(btn(b)) == [action]
    assert m.handle_event(btn(12)) == []
    # Unregistered instance ids use the same fallback.
    assert m.handle_event(btn(0, iid=9)) == ["accept"]


def test_es_input_parse_and_keyboard(tmp_path):
    home = write_cfg(tmp_path)
    configs = parse_es_input(os.path.join(home, ".emulationstation", "es_input.cfg"))
    assert [c.kind for c in configs] == ["keyboard", "joystick", "joystick"]
    m = InputMapper(home)
    assert m.handle_event(key(pygame.K_LCTRL)) == ["accept"]
    assert m.handle_event(key(pygame.K_LALT)) == ["back"]
    assert m.handle_event(key(pygame.K_w)) == ["up"]
    # Defaults still work alongside.
    assert m.handle_event(key(pygame.K_RETURN)) == ["accept"]


def test_guid_match(tmp_path):
    m = InputMapper(write_cfg(tmp_path))
    m.add_device(0, GUID_PAD, "X360 Pad")
    m.add_device(1, GUID_ENC.upper(), "Arcade Encoder")
    assert m.handle_event(btn(1, iid=0)) == ["accept"]
    assert m.handle_event(btn(0, iid=0)) == ["back"]
    assert m.handle_event(btn(13, iid=0)) == ["up"]
    m.handle_event(btn(13, iid=0, down=False))
    # Unbound actions fall back to default buttons not otherwise used.
    assert m.handle_event(btn(7, iid=0)) == ["start"]
    assert m.handle_event(btn(3, iid=1)) == ["accept"]
    assert m.handle_event(btn(2, iid=1)) == ["back"]
    assert m.handle_event(btn(9, iid=1)) == ["start"]
    assert m.handle_event(btn(8, iid=1)) == ["select"]
    assert m.handle_event(btn(4, iid=1)) == ["prev"]
    # Default 0 accept / 1 back are free on the encoder, but their actions are bound: nothing.
    assert m.handle_event(btn(0, iid=1)) == []


def test_guid_match_ignores_sdl_name_crc(tmp_path):
    m = InputMapper(write_cfg(tmp_path))
    newer_sdl = GUID_PAD[:4] + "1234" + GUID_PAD[8:]
    m.add_device(0, newer_sdl, "Something")
    assert m.handle_event(btn(1)) == ["accept"]


def test_fallback_to_first_joystick_config(tmp_path):
    m = InputMapper(write_cfg(tmp_path))
    m.add_device(0, "0300000000000000000000000000ffff", "Unknown pad")
    assert m.handle_event(btn(3)) == ["accept"]   # the encoder's mapping
    assert m.handle_event(btn(9)) == ["start"]


def test_bad_files_never_raise(tmp_path):
    home = write_cfg(tmp_path, "<inputList><inputConfig type='joystick'><input name='a' id='x'")
    m = InputMapper(home)
    m.add_device(0, GUID_PAD)
    assert m.handle_event(btn(0)) == ["accept"]
    assert InputMapper("").handle_event(btn(1)) == ["back"]
    assert InputMapper(str(tmp_path / "missing")).controller_count() == 0
    assert parse_es_input(str(tmp_path / "nope.cfg")) == []


def test_axis_deadzone_edge_fires_once(tmp_path):
    m = InputMapper(str(tmp_path))
    m.add_device(0)
    assert m.handle_event(axis(0, 0.3)) == []
    assert m.handle_event(axis(0, 0.49)) == []
    assert m.handle_event(axis(0, 0.5)) == ["right"]
    assert m.handle_event(axis(0, 0.8)) == []
    assert m.handle_event(axis(0, 1.0)) == []
    assert m.holding()
    assert m.handle_event(axis(0, 0.2)) == []
    assert not m.holding()
    assert m.handle_event(axis(0, 0.9)) == ["right"]
    # Straight across to the other side.
    assert m.handle_event(axis(0, -0.9)) == ["left"]
    assert m.handle_event(axis(1, -0.7)) == ["up"]
    assert m.handle_event(axis(1, 0.7)) == ["down"]
    assert m.handle_event(axis(2, 1.0)) == []   # unmapped axis


def test_stick_axes_from_config(tmp_path):
    m = InputMapper(write_cfg(tmp_path))
    m.add_device(0, GUID_PAD)
    assert m.handle_event(axis(4, -1.0)) == ["up"]
    assert m.handle_event(axis(4, 1.0)) == ["down"]
    assert m.handle_event(axis(3, -1.0)) == ["left"]
    assert m.handle_event(axis(3, 0.6)) == ["right"]


def test_hat(tmp_path):
    m = InputMapper(str(tmp_path))
    m.add_device(0)
    assert m.handle_event(hat((0, 1))) == ["up"]
    assert m.handle_event(hat((0, 1))) == []
    assert m.handle_event(hat((1, 1))) == ["right"]
    assert m.handle_event(hat((1, 0))) == []
    assert m.handle_event(hat((0, 0))) == []
    assert not m.holding()
    assert m.handle_event(hat((0, -1))) == ["down"]
    assert m.handle_event(hat((-1, 0))) == ["left"]
    assert m.handle_event(hat((0, 1), h=1)) == []   # only hat 0 by default


def test_repeat_timing_key(tmp_path):
    m = InputMapper(str(tmp_path))
    assert m.update(0) == []
    assert m.handle_event(key(pygame.K_DOWN)) == ["down"]
    assert m.update(1000) == []           # starts the clock
    assert m.update(1349) == []
    assert m.update(1350) == ["down"]
    assert m.update(1400) == []
    assert m.update(1439) == []
    assert m.update(1440) == ["down"]
    assert m.update(1530) == ["down"]
    m.handle_event(key(pygame.K_DOWN, down=False))
    assert m.update(2000) == []


def test_repeat_for_hat_and_axis_and_latest_wins(tmp_path):
    m = InputMapper(str(tmp_path))
    m.add_device(0)
    m.handle_event(hat((0, 1)))
    m.update(0)
    assert m.update(350) == ["up"]
    m.handle_event(axis(0, -1.0))         # left pressed while up still held
    assert m.update(360) == []
    assert m.update(710) == ["left"]
    m.handle_event(axis(0, 0.0))          # release left; up restarts its delay
    assert m.update(720) == []
    assert m.update(1069) == []
    assert m.update(1070) == ["up"]
    m.handle_event(hat((0, 0)))
    assert m.update(5000) == []


def test_unplug_releases_held(tmp_path):
    m = InputMapper(str(tmp_path))
    m.add_device(3)
    m.handle_event(hat((0, 1), iid=3))
    assert m.holding()
    m.handle_event(E(pygame.JOYDEVICEREMOVED, instance_id=3))
    assert not m.holding()


def test_device_added_without_hardware_is_harmless(tmp_path):
    m = InputMapper(str(tmp_path))
    assert m.handle_event(E(pygame.JOYDEVICEADDED, device_index=42)) == []
    assert m.controller_count() == 0
