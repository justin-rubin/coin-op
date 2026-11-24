# COIN·OP build plan (pygame port)

COIN·OP is a replacement frontend for RetroPie on Justin's Raspberry Pi 3 Model B (1 GB RAM, VideoCore IV GPU, OpenGL ES 2.0 only), most likely on the 32-bit RetroPie 4.8 image (Debian Buster, Python 3.7). It replaces only the menu. Emulators, controller mappings, hotkeys and RetroPie's `runcommand` launcher stay as they are, and EmulationStation stays installed as a fallback and for its controller-setup wizard.

The first version was written in Godot 4. Godot 4 needs OpenGL ES 3, which the Pi 3 does not have, so it is kept under `legacy-godot/` as a reference only and is not used. Its library parsing logic, fixtures and screen layouts are the source for this port.

The screens follow the four mockups: Home, Who's playing? (1P–4P filter), Game detail with the cabinet control map, and Attract mode, plus a system menu.

## Decisions

Python 3 with pygame 2. All code must run on **Python 3.7** (the Pi) and on current Python (development). Check with `vermin -t=3.7- --no-tips --violations coinop tests` (installed). That means no walrus operator, no `match`, no `list[str]`/`dict[str, x]` in annotations evaluated at runtime (use `from __future__ import annotations` or `typing.List`), no `str.removeprefix`, no `functools.cache`.

Use only pygame APIs present in **both pygame 2.1.2 and pygame-ce** (pygame-ce 2.5.8 is installed here for development). Do not use pygame-ce-only features (`pygame.Window`, `FRect`, `draw.aacircle`, `Surface.fblits`, `font.Font.set_script`, etc.).

No GPU work. Everything is 2D blitting from cached surfaces. The design surface is 1280×720. On the Pi the display is opened with `pygame.SCALED | pygame.FULLSCREEN` at 1280×720 so SDL's renderer scales to the TV. In development it opens a 1280×720 window.

Performance budget for a Pi 3: target 30 fps while animating, near-idle CPU when nothing changes. Render text and tiles once into cached surfaces and reuse them; never call `smoothscale` or `font.render` per frame for unchanged content; redraw only when state changes or an animation is running.

Display driver: if `SDL_VIDEODRIVER` is set, use it. Otherwise on Linux try `kmsdrm`, then `rpi`, then SDL's default; on macOS use the default. Log which one worked.

COIN·OP never writes to EmulationStation's files. Play counts, last-played and favorites live in an overlay JSON at `~/.config/coinop/stats.json` (path overridable).

Video previews are out of scope. Screens show scraped images, and a stable placeholder color tile when there is no art.

## How a game launch works

```
autostart.sh
  └─ pi/coinop-loop.sh  (loop)
       1. python3 -m coinop (COINOP_LOOP=1)
       2. user picks a game → COIN·OP writes the command to $COINOP_LAUNCH_FILE, exits 0
       3. loop runs that command (runcommand.sh ... %ROM%), waits for the game to end
       4. back to 1
     exit code 10 (and marker file $COINOP_ES_MARKER) → loop execs emulationstation
```

No X server is needed: SDL draws straight to the display, as EmulationStation does. The command comes from the system's `<command>` in `es_systems.cfg` with `%ROM%` (shell-quoted), `%ROM_RAW%`, `%BASENAME%` and `%SYSTEM%` substituted. Outside the loop (development) `COINOP_LOOP` is unset, so launching prints the command and shows a toast instead of exiting.

## Where the data comes from

Same rules as the Godot version (see `legacy-godot/scripts/library/` for a working reference implementation, and `legacy-godot/autoload/launcher.gd`, `input_setup.gd`, `legacy-godot/pi/`):

`es_systems.cfg`: `~/.emulationstation/es_systems.cfg` if present, else `/etc/emulationstation/es_systems.cfg`. `gamelist.xml` per system, first match wins: `<rom path>/gamelist.xml`, `~/.emulationstation/gamelists/<system>/gamelist.xml`, `/etc/emulationstation/gamelists/<system>/gamelist.xml`. Paths inside are relative to the ROM directory (`./tmnt.zip`) or home-relative (`~/...`). ROMs on disk with no gamelist entry still appear, named from the file stem; gamelist entries whose ROM is missing are dropped. Fields: `path name desc image thumbnail marquee video rating releasedate developer publisher genre players playcount lastplayed favorite`.

Home resolution: `--coinop-home=<path>` (or `--coinop-home <path>`), else env `COINOP_HOME`, else the real home. Relative paths resolve against the current directory. When a home override is active, `/etc/emulationstation` is read from `<home>/etc/emulationstation`. Development uses `fixtures/home` (19 games: 16 arcade + an unlisted `1942.ZIP` + 2 NES).

## Module contracts

These are the only cross-module APIs. Code against them exactly.

### `coinop/library/game.py`

```python
@dataclass
class Game:
    id: str               # "<system>/<path relative to rom dir>", e.g. "arcade/tmnt.zip"
    system: str
    rom_path: str         # absolute
    name: str
    desc: str = ""
    image_path: str = ""  # absolute, "" if none or missing on disk
    marquee_path: str = ""
    video_path: str = ""
    year: int = 0
    developer: str = ""
    publisher: str = ""
    genre: str = ""
    players_min: int = 1
    players_max: int = 1
    rating: float = 0.0   # 0..1
    playcount: int = 0
    lastplayed: int = 0   # unix seconds UTC, 0 if never
    favorite: bool = False

    @property
    def color(self) -> tuple       # (r, g, b) placeholder tile color, stable per lowercased name
    def players_label(self) -> str # "1P", "2P", "1–4P" (en dash)
    def meta_line(self) -> str     # "1989 · Konami · Beat 'em up", developer falls back to publisher, empty parts skipped
```

Tile palette: `#E8734A #4FA3D9 #E5C14B #7BC47F #B58AE0 #E07A9B #5CC8C0 #D9A05B #8C93A8 #E06A6A #9CC45A #6F9BD9`. Use a stable hash (e.g. `zlib.crc32`), not Python's salted `hash()`.

### `coinop/library/loader.py`

```python
def resolve_home(argv: list, environ: dict) -> tuple   # (home_path, override_active)

class Library:
    def __init__(self, home: str = None, override_active: bool = None, stats_path: str = None): ...
        # home None → resolve_home(sys.argv, os.environ). stats_path None → ~/.config/coinop/stats.json under the REAL home,
        # or <home>/.config/coinop/stats.json when override_active. "" disables persistence.
    home: str
    def reload(self) -> None
    def systems(self) -> list            # [{name, fullname, path, extensions: [".zip", ...], command}]
    def system_info(self, name: str) -> dict   # {} if unknown
    def all_games(self) -> list          # [Game], sorted by name, case-insensitive
    def games_for_players(self, n: int) -> list   # players_max >= n, most played first, then name
    def recently_played(self, limit: int = 12) -> list
    def favorites(self) -> list
    def featured(self)                   # most played with players_max >= 3, else most played, else first, else None
    def attract_queue(self) -> list      # shuffled, games with images first
    def set_favorite(self, game, value: bool) -> None   # persists
    def record_play(self, game) -> None  # playcount += 1, lastplayed = now, persists
```

`reload()` is called from `__init__`.

### `coinop/launcher.py`

```python
class Launcher:
    def __init__(self, library, environ: dict = None): ...
        # in loop when environ["COINOP_LOOP"] == "1"; launch file env COINOP_LAUNCH_FILE (default /tmp/coinop-launch.sh);
        # ES marker env COINOP_ES_MARKER (default /tmp/coinop-to-es)
    exit_code: int        # None until the app should exit; 0 after a launch in the loop, 10 after quit to ES in the loop
    def in_loop(self) -> bool
    def build_command(self, game) -> str
    def launch(self, game) -> str              # record_play, write the launch file (loop) and set exit_code = 0; returns the command
    def quit_to_emulationstation(self) -> str  # loop: clear launch file, write marker, exit_code = 10; returns "emulationstation"
```

The app checks `launcher.exit_code` each frame and exits with it when set. Outside the loop `exit_code` stays None and the UI shows a toast with the returned string.

### `coinop/input.py`

Actions (strings): `up down left right accept back details favorite prev next start select`.

```python
class InputMapper:
    def __init__(self, home: str): ...    # reads <home>/.emulationstation/es_input.cfg if present (best effort)
    def handle_event(self, event) -> list # pygame event → list of actions fired now; also handles JOYDEVICEADDED/REMOVED
    def update(self, now_ms: int) -> list # held-direction repeat: first repeat after 350 ms, then every 90 ms
    def controller_count(self) -> int
    def glyph(self, action: str) -> str   # "A","B","X","Y","L","R","START","SELECT"; "" for directions
```

Keyboard: arrows; Enter/Z accept; Escape/X back; C details; V favorite; Q/E prev/next; Space start; Tab select. Joysticks: hat 0 and axes 0/1 (deadzone 0.5) for directions; buttons from es_input.cfg matched by device GUID (pygame 2 `Joystick.get_guid()`), falling back to the first joystick config in the file, falling back to defaults 0 accept, 1 back, 2 details, 3 favorite, 4 prev, 5 next, 6 select, 7 start. ES and pygame both use SDL joystick numbering, so es_input.cfg ids map directly. ES input names: `a b x y leftshoulder rightshoulder select start` (also `up down left right` as hat/axis/button entries; honor button-type directions too).

### UI (`coinop/ui/`)

`app.py`: `run(argv) -> int`. Builds Library, Launcher, InputMapper, opens the display, owns the screen stack (`push`, `pop`, `replace`), routes actions to the top screen's `on_action(action) -> bool`, runs the idle timer (180 s without input pushes Attract; any action pops it and is consumed), shows toasts, exits with `launcher.exit_code` when set, or 0 on window close. `--windowed` forces a window, `--fps` prints frame rate.

`screen.py`: `class Screen` with `app`, `on_action(action) -> bool`, `refresh()`, `update(dt_ms) -> bool` (True while animating), `draw(surface)`.

`theme.py`: colors from the mockups (ground `#0D0E12`, surface `#17191F`, raised `#21242C`, border `#2A2D36`, text `#F2EFE8`, secondary `#C9CBD1`, muted `#9A9DA6`, accent `#FFB547`, players `#E8734A #4FA3D9 #E5C14B #7BC47F`), font loader (Big Shoulders Display ExtraBold for headings and Inter Regular/SemiBold for body from `coinop/ui/fonts/*.ttf` if present, else pygame's default font, bold for headings), and a text-surface cache.

Screens: `home.py`, `players.py`, `detail.py`, `attract.py`, `system_menu.py`; widgets `tile.py`, `header.py`, `hint_bar.py`, `glyph.py`, `toast.py`.

`coinop/tools/screenshots.py`: `python -m coinop.tools.screenshots <out_dir> --coinop-home=fixtures/home` renders every screen (and a focused/selected variant where relevant) to PNG with `SDL_VIDEODRIVER=dummy`. This is how the UI is checked without a display.

## File ownership (parallel build)

Shared, written before the agents start: `PLAN.md`, `coinop/__init__.py`, `coinop/__main__.py`, package `__init__.py` files, `fixtures/`, `requirements.txt`.

Agent A, Library: `coinop/library/` (except `__init__.py`), `tests/test_library.py`.

Agent B, Launcher, input, Pi: `coinop/launcher.py`, `coinop/input.py`, `tests/test_launcher.py`, `tests/test_input.py`, everything under `pi/`.

Agent C, UI: everything under `coinop/ui/` (except `__init__.py`), `coinop/tools/screenshots.py`.

Integration: run all tests, vermin, screenshots, and a smoke run; write `README.md`.

## Phases

Phase 0, spike on the Pi (30 minutes): `pi/spike.md`. Python version, pygame install, which SDL video driver opens, fps of `pi/spike_display.py`, joystick listing with GUIDs and button numbers, and that a game launched after the frontend exits plays normally.

Phase 1, this build: runnable on the Mac with `python3 -m coinop --coinop-home=fixtures/home`.

Phase 2, on the cabinet: `pi/install.sh`, switch `autostart.sh`, tune controls.

Phase 3, later: Collections and All games screens, an in-app controller mapper, writing play counts back to gamelists.

## Done for v1

On the Mac: Home opens with the fixture games, keyboard or controller moves through every screen, the Players filter changes the grid, Detail shows the control map, Start/A "launches" (toast with the runcommand line), Tab opens the system menu, 180 s idle shows Attract. `pytest` and the vermin check pass.

On the Pi: boots into COIN·OP from `autostart.sh`, launches a game, returns to COIN·OP when the game exits, and the system menu's "Quit to EmulationStation" works.
