# Phase 0 spike: can Godot 4.6 get a window on this Pi?

About an hour, on the cabinet, before any real export. Each step says what result to expect and what it means. Do it over SSH from the Mac (`ssh pi@retropie.local`) with a keyboard and controller plugged into the Pi, except where it says to look at the TV.

## 1. Facts about the Pi

```
cat /proc/device-tree/model; echo
uname -m
dpkg --print-architecture
getconf LONG_BIT
ldd --version | head -n1
cat /etc/os-release | grep PRETTY_NAME
grep -E '^dtoverlay=vc4' /boot/config.txt
```

Record all of it. What decides the export template is the userland, not the kernel:

- `dpkg --print-architecture` = `arm64`: use the Linux arm64 template.
- `armhf`: use arm32. This is the RetroPie 4.8 image. Note that a Pi 4 on that image can still print `aarch64` for `uname -m`, because recent firmware boots the 64-bit kernel by default; the programs are still 32-bit, so go by `dpkg`.

`ldd --version`: Buster (RetroPie 4.8) is glibc 2.28, Bullseye 2.31, Bookworm 2.36.

The `dtoverlay` line must be `vc4-kms-v3d` or `vc4-fkms-v3d`. Without one of them there is no OpenGL under X and Godot will not start. RetroPie 4.8 on a Pi 4 ships with `vc4-fkms-v3d`; leave it as it is if it is there.

## 2. Install a bare X server

```
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    xserver-xorg-core xserver-xorg-input-libinput xinit x11-xserver-utils \
    libxcursor1 libxinerama1 libxrandr2 libxi6 libxext6 libxrender1 \
    libgl1 libegl1 libgl1-mesa-dri
```

(`pi/install.sh` does the same later.)

Quick check that X itself comes up. Stop EmulationStation first (quit it from its Start menu, or `killall emulationstation` over SSH), then from the Pi's own keyboard on tty1:

```
xinit /usr/bin/xset q -- :0 -nocursor vt1
```

It should print the X settings and exit. If it fails with "Cannot open virtual console" or "Only console users are allowed", run it from the Pi's keyboard (not SSH), or `sudo apt-get install xserver-xorg-legacy` and set `allowed_users=anybody` and `needs_root_rights=yes` in `/etc/X11/Xwrapper.config`. The full error is in `~/.local/share/xorg/Xorg.0.log`.

## 3. Export an empty Godot project (on the Mac)

1. Godot 4.6 → New Project, renderer **Compatibility**.
2. Add a `Node2D` scene with a `ColorRect` filling the screen and this script on the root, so the spike also covers gamepad input and exit:

```gdscript
extends Node2D

func _ready() -> void:
	print("joypads: ", Input.get_connected_joypads())
	for d in Input.get_connected_joypads():
		print("  ", d, " ", Input.get_joy_name(d), " known=", Input.is_joy_known(d), " guid=", Input.get_joy_guid(d))

func _input(event: InputEvent) -> void:
	if event is InputEventJoypadButton and event.pressed:
		print("button ", event.button_index, " device ", event.device)
	elif event is InputEventJoypadMotion and absf(event.axis_value) > 0.5:
		print("axis ", event.axis, " ", event.axis_value, " device ", event.device)
	elif event is InputEventKey and event.pressed and event.keycode == KEY_ESCAPE:
		get_tree().quit()
	if event is InputEventJoypadButton and event.pressed and event.button_index == JOY_BUTTON_START:
		get_tree().quit()

func _process(delta: float) -> void:
	$ColorRect.color = Color.from_hsv(fmod(Time.get_ticks_msec() / 4000.0, 1.0), 0.6, 0.6)
```

3. Editor → Manage Export Templates → download 4.6 templates.
4. Project → Export → Add → Linux. Architecture `arm64` or `arm32` per step 1, Embed PCK on. Export to `spike.arm64` (or `.arm32`).
5. `scp spike.arm64 pi@retropie.local:~/`

## 4. Does the binary even load?

On the Pi:

```
chmod +x ~/spike.arm64
~/spike.arm64 --version
```

A version line means the template runs on this glibc. `version 'GLIBC_2.xx' not found` means it does not: see "If glibc is too old" below. To see what the binary needs before running it:

```
objdump -T ~/spike.arm64 | grep -o 'GLIBC_[0-9.]*' | sort -Vu | tail -n1
```

That version must be at or below the one `ldd --version` reported.

## 5. Full screen at 60 fps

From the Pi's keyboard on tty1, with EmulationStation stopped:

```
xinit ~/spike.arm64 --fullscreen --print-fps -- :0 -nocursor -nolisten tcp vt1 2>&1 | tee /tmp/spike.log
```

Look at the TV: the colour should cycle smoothly and fill the screen with no black border. Quit with Start or Escape, then:

```
grep -i fps /tmp/spike.log | tail -n 5
grep -iE 'opengl|renderer|vendor' /tmp/spike.log | head
```

Want: about 60 fps, and an OpenGL ES / OpenGL 3.x renderer string naming V3D (or VC4). `llvmpipe` means software rendering, so the KMS overlay or Mesa drivers are missing (step 1). Also time how long X takes from the command to the first frame; under two seconds is the target.

## 6. Gamepad

While step 5 runs, press every button and move the stick on each controller. The log should show `button N` and `axis N` lines, and `known=true` for pads Godot has a mapping for. Write down, for each controller and the arcade encoders:

- the name, `known`, and GUID from the startup lines
- which `button N` each physical button produces

Compare with `~/.emulationstation/es_input.cfg`. For `known=true` pads Godot reports standard indices (A=0, B=1, X=2, Y=3, Back=4, Start=6, L=9, R=10, D-pad 11–14) and the defaults in `input_setup.gd` just work. For `known=false` devices (many arcade encoders) Godot reports raw indices, which should match the `id`s in es_input.cfg; that is the case the es_input.cfg import is for.

Without X you can also check the raw device with `sudo apt-get install joystick; jstest /dev/input/js0`.

## 7. A game launches after the frontend exits

This is the actual loop in miniature. Pick a ROM you know works:

```
xinit ~/spike.arm64 --fullscreen -- :0 -nocursor -nolisten tcp vt1 >/tmp/spike.log 2>&1
/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ arcade '/home/pi/RetroPie/roms/arcade/tmnt.zip' </dev/tty
```

Press Start in the spike to exit X; the game should start, the runcommand launch menu should respond to a button press during its countdown, sound should work, and quitting the game (hotkey + Start) should return to the shell. Then run the `xinit` line again to confirm X comes back cleanly a second time.

If all of 4–7 pass, Phase 0 is done: note the template (arm64 or arm32) and the per-controller button numbers, and move to `pi/README.md`.

## If glibc is too old

Most likely on the 32-bit Buster image. Options, best first:

1. **64-bit Bookworm Lite with RetroPie on top.** Flash Raspberry Pi OS Lite (64-bit, Bookworm) with Raspberry Pi Imager (set user `pi`, SSH, Wi-Fi in its settings), then:

   ```
   sudo apt-get update && sudo apt-get install -y git
   git clone --depth=1 https://github.com/RetroPie/RetroPie-Setup.git
   cd RetroPie-Setup && sudo ./retropie_setup.sh
   ```

   In the menu: Basic install, then Configuration → Autostart → "Start EmulationStation at boot", then reboot. Copy ROMs, BIOS, `~/.emulationstation` (es_input.cfg, gamelists, downloaded_media) and `/opt/retropie/configs` from the old SD card before reusing it; keep the old card as a backup. This gives glibc 2.36, the arm64 template, and `cage` in apt.

2. **Custom export template** built from Godot source against the Pi's own glibc (build on the Pi or in a Buster arm container with `scons platform=linuxbsd target=template_release arch=arm32`). Slow, and repeated for each Godot update.

## Fallback: cage instead of X

If X starts too slowly or misbehaves, try the Wayland kiosk compositor (in apt on Bullseye and Bookworm, not Buster):

```
sudo apt-get install -y cage
cage -- ~/spike.arm64 --display-driver wayland --fullscreen --print-fps
```

Run steps 5–7 again with that in place of the `xinit` line. If it is better, set `COINOP_DISPLAY=cage` before the loop line in autostart.sh and `pi/coinop-loop.sh` starts the frontend under cage instead of xinit.
