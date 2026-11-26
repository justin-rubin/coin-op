<div align="center">

# COIN·OP

**A couch-and-cabinet game menu for RetroPie, built to run fast on a Raspberry Pi 3.**

![Raspberry Pi 3](https://img.shields.io/badge/Raspberry%20Pi-3%20Model%20B-C51A4A?logo=raspberrypi&logoColor=white)
![RetroPie](https://img.shields.io/badge/RetroPie-4.8-E8734A)
![Raspbian](https://img.shields.io/badge/Raspbian-Buster%2032--bit-A22846?logo=debian&logoColor=white&style=flat)
![Python](https://img.shields.io/badge/Python-3.7%2B-3776AB?logo=python&logoColor=white)
![pygame](https://img.shields.io/badge/pygame-2.1.2%2B-6AA84F?style=flat)
![Display](https://img.shields.io/badge/display-1280x720-555555?style=flat)
![Players](https://img.shields.io/badge/players-1%E2%80%934-FFB547)
![Tests](https://img.shields.io/badge/tests-82%20passing-2EA44F)

![COIN·OP running on the arcade cabinet](docs/images/hero.jpg)

</div>

| Requirement | Supported |
|---|---|
| Board | Raspberry Pi 3 Model B (tested on the cabinet). A 3 B+ or Pi 4 on the same RetroPie image should work but is untested. |
| OS | RetroPie 4.8 image on Raspbian Buster (32-bit armhf). Jessie-era RetroPie 4.2 ships Python 3.4, which is too old. |
| Python | 3.7 or newer (Buster's 3.7.3 on the Pi; checked with `vermin -t=3.7-`) |
| pygame | 2.1.2 or newer (`pip install --user pygame` from piwheels on the Pi; `pygame-ce` works on a Mac) |
| Video | SDL2 `RPI` driver (no KMS/DRM needed), fullscreen 1280×720 scaled to the TV |
| Controllers | Anything EmulationStation has mapped: mappings are read from `es_input.cfg`, up to 4 players |
| Emulators | Unchanged: games launch through RetroPie's `runcommand`, so every system RetroPie runs works |

A cabinet-first replacement frontend for RetroPie, written in Python with pygame so it runs on a Raspberry Pi 3. It replaces only EmulationStation's menu. Emulators, controller mappings, hotkeys and RetroPie's `runcommand` stay as they are, and EmulationStation stays installed. `PLAN.md` has the design and module contracts; `docs/screenshots/` shows every screen rendered from the fixture library.

Status: running on a Raspberry Pi 3 cabinet (RetroPie 4.8, Raspbian Buster, Python 3.7) as the boot frontend, at about 36 fps while scrolling. 82 tests pass and a scripted run through every screen passes.

## Screens

| | |
|---|---|
| ![Home](docs/screenshots/home_art.png) **Home:** the focused game up top, then rows for Continue playing, Four-player co-op, Favorites and All games. | ![All games](docs/screenshots/all_games.png) **All games:** the whole library in rows by category (Beat 'em ups, Fighting, Platformers, Shooters...) and then by system. |
| ![Players](docs/screenshots/players_4p.png) **Players:** pick how many people are playing and see only games that seat that many. | ![Details](docs/screenshots/detail_art.png) **Details:** description, cabinet button layout and the exact emulator command. |
| ![System menu](docs/screenshots/system_menu.png) **System menu** (SELECT): reload the library or quit to EmulationStation. | ![Attract mode](docs/screenshots/attract_art.png) **Attract mode:** cycles game art after three idle minutes. |

The screenshots are rendered from the fixture library in `fixtures/home/` (`python3 -m coinop.tools.screenshots docs/screenshots ...`); the photo at the top is the real cabinet.

## Run it on the Mac

```
cd coin-op
python3 -m pip install pygame-ce        # or: pip install pygame
python3 -m coinop --coinop-home=fixtures/home --windowed
```

Keyboard: arrows move, Enter or Z plays, Escape or X goes back, C opens details, V favorites, Q/E cycle through Home, Players and All games, Space is Start, Tab opens the system menu. Outside the Pi loop, "playing" a game shows the command it would run instead of starting anything. A controller plugged into the Mac works too.

When the fixtures are used, play counts and favorites go to `fixtures/home/.config/coinop/stats.json` (ignored by git). Delete it to reset.

Tests and checks:

```
python3 -m pip install pytest vermin
python3 -m pytest -q
vermin -t=3.7- --no-tips --violations coinop tests
SDL_VIDEODRIVER=dummy python3 -m coinop.tools.screenshots docs/screenshots --coinop-home=fixtures/home
SDL_VIDEODRIVER=dummy python3 -m coinop.tools.screenshots out --coinop-home=fixtures/home --smoke
```

Optional fonts: drop the three files listed in `coinop/ui/fonts/README.md` into that folder. Without them it uses pygame's built-in font, which is heavier than the mockups.

## On the Pi

Start with `pi/spike.md` (about 30 minutes). It checks the Python version, installs pygame, finds which display driver works with EmulationStation stopped, measures frame rate with `pi/spike_display.py`, and records your encoder's button numbers. Then follow `pi/README.md`: copy the repo to the Pi, run `pi/install.sh`, and change one line in `/opt/retropie/configs/all/autostart.sh` (see `pi/autostart.sh.example`). Reverting is the same line back.

Logs on the Pi are in `/tmp/coinop-loop.log`. If COIN·OP fails to start three times in a row, the loop falls back to EmulationStation on its own.

## Layout

`coinop/library/` reads es_systems.cfg and gamelist.xml (never writes them) and keeps play stats in an overlay. `coinop/launcher.py` builds the runcommand line and hands it to the loop. `coinop/input.py` maps keyboard and joysticks to actions, importing EmulationStation's es_input.cfg. `coinop/ui/` holds the screens and widgets. `pi/` has the loop, installer, spike test and deploy notes. `fixtures/home/` is a fake `/home/pi` with 19 games. `legacy-godot/` is the first Godot 4 version, kept for reference only; it can't run on a Pi 3.

## Known gaps in v1

No video previews. No Collections tab yet. Categories on All games come from each game's `<genre>` in gamelist.xml (see `coinop/library/categories.py`), so games without a genre land in "More games". Entries marked `<hidden>true</hidden>` are left out, as in EmulationStation.
