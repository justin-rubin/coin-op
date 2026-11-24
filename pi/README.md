# COIN·OP on the Pi (Phase 2)

Do `spike.md` first: it confirms pygame 2 is installed and which SDL video driver opens the TV.

## Files here

- `coinop-loop.sh` replaces `emulationstation` in `autostart.sh`. It runs `python3 -m coinop` from `/opt/coinop` with `COINOP_LOOP=1` on the console (SDL draws straight to the display, no X), runs the game command COIN·OP leaves in `/tmp/coinop-launch.sh`, and goes round again. It execs EmulationStation when COIN·OP exits with code 10 or leaves `/tmp/coinop-to-es` (Select → Quit to EmulationStation), when the package or python3 is missing, or after three runs in a row that end within 10 seconds without launching anything.
- `install.sh` makes sure pygame 2 imports (installs `pygame==2.1.2` with `pip3 --user` from piwheels if not) and copies the `coinop/` package and the loop to `/opt/coinop/`. It does not touch `autostart.sh`.
- `autostart.sh.example` is the autostart change and how to undo it.
- `spike_display.py`, `spike.md`: the Phase 0 test.

## 1. Copy the repo to the Pi

Either from the Mac, at the repo root:

```
ssh pi@retropie.local mkdir -p coin-op
scp -r coinop pi pi@retropie.local:coin-op/
```

or on the Pi, if the repo is on GitHub:

```
git clone <repo url> ~/coin-op
```

## 2. Install

```
ssh pi@retropie.local
bash ~/coin-op/pi/install.sh
```

It asks for the sudo password. It ends with an import check and prints the autostart change.

Optional dry run before switching autostart: quit EmulationStation to the console, then from the Pi's own keyboard run `/opt/coinop/coinop-loop.sh`. Picking a game should launch it and come back to COIN·OP when the game exits; Select → Quit to EmulationStation ends the loop in EmulationStation.

## 3. Switch autostart

```
nano /opt/retropie/configs/all/autostart.sh
```

Change `emulationstation #auto` to:

```
#emulationstation #auto
/opt/coinop/coinop-loop.sh
```

`sudo reboot`. The Pi should boot into COIN·OP.

## 4. Revert

Edit the same file back to the single line `emulationstation #auto` and reboot. From a running COIN·OP, Select → Quit to EmulationStation gets you to EmulationStation for this session only; the next boot starts COIN·OP again.

If COIN·OP is broken badly enough that you cannot reach the menu, the loop falls back to EmulationStation on its own after three fast failures. If even that does not happen, SSH in and edit `autostart.sh` as above.

## Updating

Copy the repo again (step 1), rerun `install.sh` (pygame is already there, so it only copies), then reboot or quit to EmulationStation and restart.

## Logs and overrides

- `/tmp/coinop-loop.log`: what the loop decided, every launch command, and COIN·OP's stderr (Python tracebacks and log lines).
- `/tmp/coinop-launch.last.sh`: the exact command last run.

Environment overrides go on the loop line in `autostart.sh`, for example `COINOP_ARGS="--fps" /opt/coinop/coinop-loop.sh`, or `SDL_VIDEODRIVER=rpi /opt/coinop/coinop-loop.sh` to force the driver the spike found: `COINOP_DIR` (default `/opt/coinop`), `COINOP_PYTHON` (`python3`), `COINOP_ARGS` (none), `COINOP_LAUNCH_FILE` (`/tmp/coinop-launch.sh`), `COINOP_ES_MARKER` (`/tmp/coinop-to-es`), `COINOP_ES_CMD` (`emulationstation`).

## Controllers

Menu buttons come from `~/.emulationstation/es_input.cfg`: each controller's `deviceGUID` is matched against the GUID SDL reports, falling back to the first joystick config in the file, then to defaults (0 A/accept, 1 B/back, 2 X/details, 3 Y/favorite, 4 L/prev, 5 R/next, 6 select, 7 start). Hat 0 and axes 0/1 always move the cursor. A keyboard config in that file (keyboard-mode encoders) is added on top of the built-in keys. If buttons do the wrong thing, compare the numbers `spike_display.py` printed with es_input.cfg and rerun EmulationStation's controller setup, or adjust the defaults in `coinop/input.py`. In-game controls are untouched; they still come from RetroArch and runcommand.
