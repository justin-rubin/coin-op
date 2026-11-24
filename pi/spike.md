# Phase 0 spike: does pygame get the display on this Pi?

About 30 minutes on the cabinet. Work over SSH from the Mac (`ssh pi@retropie.local`) with a keyboard and the controllers plugged into the Pi; step 4 is run from the Pi's own keyboard so the program owns the console and the TV. Write down every result marked "record".

## 1. Facts about the Pi

```
cat /proc/device-tree/model; echo
cat /etc/os-release | grep PRETTY_NAME
dpkg --print-architecture
grep -E '^\s*dtoverlay=vc4' /boot/config.txt
python3 --version
```

Record all of it. Expected on RetroPie 4.8 for the Pi 3: Raspbian Buster, `armhf`, Python 3.7.3, and no `dtoverlay=vc4-...` line (legacy Broadcom display stack). A `vc4-kms-v3d` or `vc4-fkms-v3d` line means KMS.

## 2. pygame

```
python3 -c "import pygame, sys; print(pygame.version.ver, pygame.get_sdl_version())"
```

Record the output. Need pygame 2.x. If it fails with `No module named pygame`, or prints 1.9.x:

```
sudo apt-get install -y python3-pip
pip3 install --user "pygame==2.1.2"
```

piwheels (already configured in `/etc/pip.conf` on Raspberry Pi OS and RetroPie) supplies the armhf wheel, so this is a download, not a build. If the import then fails on a missing `libSDL2-*.so`:

```
sudo apt-get install -y libsdl2-2.0-0 libsdl2-image-2.0-0 libsdl2-mixer-2.0-0 libsdl2-ttf-2.0-0
```

Do not use apt's `python3-pygame` on Buster; it is pygame 1.9. Run the check line again and record the SDL version it prints (RetroPie installs its own SDL 2.0.10 build, which the wheel may pick up).

## 3. Copy the spike

From the repo root on the Mac:

```
scp pi/spike_display.py pi@retropie.local:~/
```

## 4. Display, fps and controllers

EmulationStation holds the display, so stop it first: quit it from its Start menu (Quit → Quit EmulationStation) to drop to the console, or over SSH `killall emulationstation`.

Then from the Pi's own keyboard on the console (tty1):

```
python3 ~/spike_display.py 2>&1 | tee /tmp/spike.log
```

For the first 10 seconds the TV shows 12 coloured tiles with a moving orange highlight; then it lists joysticks and for 15 seconds prints every button, hat, axis and key event. Press every button and direction on each controller and the arcade encoder during that time. Escape quits early (and skips the event part if pressed during the animation).

Afterwards `cat /tmp/spike.log` and record:

- `driver:` the SDL video driver that opened (`kmsdrm`, `rpi`, or something else) and the `mode:` line (want `SCALED|FULLSCREEN`, display size = the TV's resolution).
- `animation: ... average N fps`. Expected: close to 60 on a Pi 3 with the `rpi` or `kmsdrm` driver; 30 or more is enough for COIN·OP (it targets 30 while animating). Under 20 means software scaling; note it.
- each joystick line: name, GUID, button/axis/hat counts.
- for each physical button, the `button N` it prints; for the stick or d-pad, whether it is a `hat` or an `axis` and which numbers. Encoders in keyboard mode (I-PAC and similar) print `key ... (keycode N)` instead.

Compare the numbers with `~/.emulationstation/es_input.cfg` (`grep -A20 'deviceName' ~/.emulationstation/es_input.cfg`): the GUID should match the `deviceGUID` there and the `id`s should match the button numbers. COIN·OP matches by GUID, so a mismatch is worth noting (newer SDL versions put a name checksum in GUID characters 5–8; COIN·OP also tries a match ignoring those).

To check the raw devices outside SDL: `ls /dev/input/js*`, and `sudo apt-get install -y joystick; jstest /dev/input/js0`.

## 5. If no driver works

The spike prints why each driver failed.

- Legacy stack (no `vc4` line in `/boot/config.txt`): force the Broadcom driver with `SDL_VIDEODRIVER=rpi python3 ~/spike_display.py`. It needs an SDL built with the rpi backend, which RetroPie's own SDL is. Check which SDL pygame loaded with `ldd $(python3 -c 'import pygame.base as b; print(b.__file__)') | grep -i sdl` and compare with `ldconfig -p | grep libSDL2-2.0`; record both if `rpi` is reported as unavailable.
- KMS (`dtoverlay=vc4-kms-v3d` or `vc4-fkms-v3d`): `SDL_VIDEODRIVER=kmsdrm python3 ~/spike_display.py`. "Could not initialize" usually means another program (EmulationStation) still holds the display, or the user is not in the `video` group (`groups` should list `video`; fix with `sudo usermod -aG video,input pi` and log in again).
- Do not switch the overlay just for COIN·OP; emulators are tuned for the stack that is there. If you do try it, back up `/boot/config.txt` first and expect to retest a game in step 6.
- A window opens but is small or offset: note it; `SCALED` failed and the plain `FULLSCREEN` fallback was used (the `mode:` line says which).

## 6. A game still launches after the frontend exits

This is the loop in miniature. Pick a ROM you know works, then from the Pi's keyboard:

```
python3 ~/spike_display.py
/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ arcade '/home/pi/RetroPie/roms/arcade/tmnt.zip' </dev/tty
```

Press Escape in the spike; the game should start, the runcommand launch menu should respond to a button press during its countdown, sound should work, and quitting the game (hotkey + Start) should return to the shell. Run the spike once more to confirm the display comes back cleanly a second time.

Then `emulationstation` (or `sudo reboot`) to get the cabinet back.

If steps 4 and 6 pass, Phase 0 is done: record the driver, fps and per-controller numbers, and move to `pi/README.md`.
