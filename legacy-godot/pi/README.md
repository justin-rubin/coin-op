# COIN·OP on the Pi (Phase 2)

Do `spike.md` first. It tells you which template to export (arm64 or arm32) and whether the official one runs on this Pi's glibc.

## Files here

- `coinop-loop.sh` replaces `emulationstation` in `autostart.sh`. It runs COIN·OP under `xinit`, runs the game command COIN·OP leaves in `/tmp/coinop-launch.sh`, and goes round again. It execs EmulationStation when COIN·OP leaves `/tmp/coinop-to-es` (Select → Quit to EmulationStation), when the binary is missing, or after three starts in a row that die within 10 seconds.
- `coinop-session.sh` is the X client: turns off screen blanking, then execs the binary.
- `install.sh` installs a minimal X server and copies everything to `/opt/coinop/`.
- `autostart.sh.example` is the one-line autostart change and how to undo it.

## 1. Export on the Mac

1. Godot 4.6, open `godot/project.godot`.
2. Editor → Manage Export Templates → Download and Install (4.6 templates include Linux arm64 and arm32).
3. Project → Export. The two presets "Pi (arm64)" and "Pi (arm32)" come from `godot/export_presets.cfg`. Create the output folder once (`mkdir -p build` at the repo root; the editor will not create it), then pick the one `spike.md` step 1 called for and click Export Project, with "Export With Debug" off. The output lands in `build/coinop.arm64` (or `.arm32`) at the repo root.

The presets file was written by hand, not by the editor. If the editor shows warnings on it, open each preset once, check Architecture and Embed PCK, and close the dialog; the editor re-saves the file with its full set of keys. Commit that version.

## 2. Copy to the Pi

From the repo root:

```
ssh pi@retropie.local mkdir -p coinop
scp -r build pi pi@retropie.local:coinop/
```

## 3. Install

```
ssh pi@retropie.local
bash ~/coinop/pi/install.sh
```

It asks for the sudo password, installs `xserver-xorg-core xserver-xorg-input-libinput xinit x11-xserver-utils` plus the X and GL client libraries Godot loads, and copies the binary that matches this Pi's userland and the two scripts to `/opt/coinop/`. It does not touch `autostart.sh`.

Optional dry run before switching autostart: quit EmulationStation, then from the Pi's own keyboard run `/opt/coinop/coinop-loop.sh`. Picking a game should launch it; Select → Quit to EmulationStation ends the loop in EmulationStation.

## 4. Switch autostart

```
nano /opt/retropie/configs/all/autostart.sh
```

Change `emulationstation #auto` to:

```
#emulationstation #auto
/opt/coinop/coinop-loop.sh
```

`sudo reboot`. The Pi should boot into COIN·OP.

## 5. Revert

Edit the same file back to the single line `emulationstation #auto` and reboot. If the cabinet is up and COIN·OP is working, Select → Quit to EmulationStation gets you to EmulationStation for this session only; the next boot starts COIN·OP again.

If COIN·OP is broken badly enough that you cannot reach the menu, the loop falls back to EmulationStation on its own after three fast failures. If even that does not happen, SSH in and edit `autostart.sh` as above.

## Updating

Export again, `scp -r build pi pi@retropie.local:coinop/`, rerun `install.sh` (apt is a no-op the second time), and reboot or quit to EmulationStation and restart.

## Troubleshooting

Logs: `/tmp/coinop-loop.log` (what the loop decided and the last launch command), `/tmp/coinop-x.log` (X server and Godot output), `/tmp/coinop-launch.last.sh` (the exact command last run).

Environment overrides, set on the line before the loop in `autostart.sh` (for example `COINOP_DISPLAY=cage /opt/coinop/coinop-loop.sh`): `COINOP_BIN`, `COINOP_ARGS` (default `--fullscreen`), `COINOP_DISPLAY` (`x11` or `cage`), `COINOP_LAUNCH_FILE`, `COINOP_ES_MARKER`.

Controllers: the menu uses Godot's standard pad layout and also adds buttons from `~/.emulationstation/es_input.cfg`. ES records raw button numbers while Godot reports remapped numbers for pads it recognises, so an imported binding is skipped when that button number already belongs to a different menu action. If an arcade encoder's buttons do the wrong thing in the menu, compare the button numbers from `spike.md` step 6 with the defaults in `godot/autoload/input_setup.gd` and adjust there. In-game controls are untouched; they still come from RetroArch and runcommand.
