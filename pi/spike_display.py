#!/usr/bin/env python3
"""COIN·OP Phase 0 display and controller spike for the Raspberry Pi.

Run from the Pi's console (not under X, with EmulationStation stopped):

    python3 spike_display.py

1. Tries SDL video drivers: $SDL_VIDEODRIVER if set, else kmsdrm, rpi, default.
2. Opens 1280x720 SCALED|FULLSCREEN (falls back to plain FULLSCREEN).
3. Draws 12 rounded tiles with text and moves a highlight every frame for
   10 s, then prints the driver, display size and average fps.
4. Lists joysticks (name, GUID, buttons/axes/hats).
5. For 15 s prints every button, hat, axis and key event so the encoder's
   numbers can be written down.

Escape quits at any time. Python 3.7 and pygame 2.1.2 compatible.
"""
from __future__ import annotations

import os
import sys
import time

import pygame

W, H = 1280, 720
ANIMATE_SECONDS = 10
EVENT_SECONDS = 15
COLORS = ["#E8734A", "#4FA3D9", "#E5C14B", "#7BC47F", "#B58AE0", "#E07A9B",
          "#5CC8C0", "#D9A05B", "#8C93A8", "#E06A6A", "#9CC45A", "#6F9BD9"]
GROUND = (13, 14, 18)
TEXT = (242, 239, 232)
ACCENT = (255, 181, 71)


def hex_color(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def candidate_drivers():
    forced = os.environ.get("SDL_VIDEODRIVER")
    if forced:
        return [forced]
    if sys.platform.startswith("linux"):
        return ["kmsdrm", "rpi", None]
    return [None]


def open_display():
    """Returns (screen, driver_name, mode_description) or exits."""
    errors = []
    for driver in candidate_drivers():
        if driver is None:
            os.environ.pop("SDL_VIDEODRIVER", None)
        else:
            os.environ["SDL_VIDEODRIVER"] = driver
        label = driver or "default"
        try:
            pygame.display.init()
        except pygame.error as exc:
            errors.append("%s: init failed: %s" % (label, exc))
            continue
        for flags, desc in ((pygame.SCALED | pygame.FULLSCREEN, "SCALED|FULLSCREEN"),
                            (pygame.FULLSCREEN, "FULLSCREEN")):
            try:
                screen = pygame.display.set_mode((W, H), flags)
                return screen, pygame.display.get_driver(), desc
            except pygame.error as exc:
                errors.append("%s %s: %s" % (label, desc, exc))
        pygame.display.quit()
    print("No SDL video driver worked:")
    for line in errors:
        print("  " + line)
    sys.exit(1)


def build_tiles(font):
    tiles = []
    tw, th = 260, 150
    for i, color in enumerate(COLORS):
        surf = pygame.Surface((tw, th), pygame.SRCALPHA)
        pygame.draw.rect(surf, hex_color(color), surf.get_rect(), border_radius=18)
        label = font.render("GAME %02d" % (i + 1), True, GROUND)
        surf.blit(label, (18, th - label.get_height() - 14))
        col, row = i % 4, i // 4
        pos = (100 + col * (tw + 30), 150 + row * (th + 30))
        tiles.append((surf, pos))
    return tiles


def animate(screen, driver, mode):
    big = pygame.font.Font(None, 64)
    small = pygame.font.Font(None, 36)
    tiles = build_tiles(small)
    title = big.render("COIN-OP display spike", True, TEXT)
    sub = small.render("driver %s, %s, Escape quits" % (driver, mode), True, TEXT)
    clock = pygame.time.Clock()
    frames = 0
    start = time.time()
    while time.time() - start < ANIMATE_SECONDS:
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                return frames, time.time() - start, True
        screen.fill(GROUND)
        screen.blit(title, (100, 40))
        screen.blit(sub, (100, 100))
        focus = frames % len(tiles)
        for i, (surf, pos) in enumerate(tiles):
            screen.blit(surf, pos)
            if i == focus:
                rect = pygame.Rect(pos, surf.get_size()).inflate(12, 12)
                pygame.draw.rect(screen, ACCENT, rect, 5, border_radius=22)
        pygame.display.flip()
        clock.tick(60)
        frames += 1
    return frames, time.time() - start, False


def describe_joystick(joystick):
    return "  #%d instance %d '%s' guid %s: %d buttons, %d axes, %d hats" % (
        joystick.get_id(), joystick.get_instance_id(), joystick.get_name(),
        joystick.get_guid(), joystick.get_numbuttons(), joystick.get_numaxes(),
        joystick.get_numhats())


def list_joysticks():
    pygame.joystick.init()
    joysticks = {}
    count = pygame.joystick.get_count()
    print("joysticks: %d" % count)
    for i in range(count):
        joystick = pygame.joystick.Joystick(i)
        joysticks[joystick.get_instance_id()] = joystick
        print(describe_joystick(joystick))
    return joysticks


def watch_events(screen, joysticks):
    font = pygame.font.Font(None, 40)
    print("Press every button, hat direction and stick now (%d s, Escape quits)." % EVENT_SECONDS)
    screen.fill(GROUND)
    msg = font.render("Press every button and direction (%d s). Escape quits." % EVENT_SECONDS, True, TEXT)
    screen.blit(msg, (60, 60))
    pygame.display.flip()
    axis_sign = {}
    lines = []
    clock = pygame.time.Clock()
    start = time.time()
    while time.time() - start < EVENT_SECONDS:
        for event in pygame.event.get():
            line = None
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
                line = "key %s (keycode %d)" % (pygame.key.name(event.key), event.key)
            elif event.type == pygame.JOYBUTTONDOWN:
                line = "joy %d button %d down" % (event.instance_id, event.button)
            elif event.type == pygame.JOYBUTTONUP:
                line = "joy %d button %d up" % (event.instance_id, event.button)
            elif event.type == pygame.JOYHATMOTION:
                line = "joy %d hat %d value %s" % (event.instance_id, event.hat, event.value)
            elif event.type == pygame.JOYAXISMOTION:
                sign = 1 if event.value >= 0.5 else (-1 if event.value <= -0.5 else 0)
                key = (event.instance_id, event.axis)
                if axis_sign.get(key, 0) != sign:
                    axis_sign[key] = sign
                    line = "joy %d axis %d value %+.2f" % (event.instance_id, event.axis, event.value)
            elif event.type == pygame.JOYDEVICEADDED:
                joystick = pygame.joystick.Joystick(event.device_index)
                if joystick.get_instance_id() not in joysticks:
                    joysticks[joystick.get_instance_id()] = joystick
                    line = "added:" + describe_joystick(joystick)
            elif event.type == pygame.JOYDEVICEREMOVED:
                joysticks.pop(event.instance_id, None)
                line = "removed joy instance %d" % event.instance_id
            if line:
                print(line)
                sys.stdout.flush()
                lines = (lines + [line])[-14:]
                screen.fill(GROUND)
                screen.blit(msg, (60, 60))
                for i, text in enumerate(lines):
                    screen.blit(font.render(text, True, TEXT), (60, 130 + i * 40))
                pygame.display.flip()
        clock.tick(60)


def main():
    print("python %s" % sys.version.split()[0])
    print("pygame %s, SDL %s" % (pygame.version.ver, ".".join(str(v) for v in pygame.get_sdl_version())))
    screen, driver, mode = open_display()
    pygame.font.init()
    pygame.mouse.set_visible(False)
    info = pygame.display.Info()
    try:
        desktops = pygame.display.get_desktop_sizes()
    except (AttributeError, pygame.error):
        desktops = []
    print("driver: %s" % driver)
    print("mode: %s, surface %dx%d, display %dx%d, desktop sizes %s" % (
        mode, screen.get_width(), screen.get_height(), info.current_w, info.current_h, desktops))
    joysticks = list_joysticks()
    frames, seconds, quit_early = animate(screen, driver, mode)
    fps = frames / seconds if seconds > 0 else 0.0
    print("animation: %d frames in %.1f s, average %.1f fps" % (frames, seconds, fps))
    if not quit_early:
        watch_events(screen, joysticks)
    pygame.quit()
    print("done")


if __name__ == "__main__":
    main()
