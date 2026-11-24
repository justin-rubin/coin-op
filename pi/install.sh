#!/bin/bash
# Installs COIN·OP on a RetroPie Pi. Run as the normal user (pi) from a copy of
# the repo; it asks for sudo where needed:
#
#   bash ~/coin-op/pi/install.sh
#
# Copies <repo>/coinop/ and pi/coinop-loop.sh to /opt/coinop and makes sure
# pygame 2 is importable. It does NOT edit autostart.sh; it prints the change.

set -eu

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DEST="${COINOP_DIR:-/opt/coinop}"
PYTHON="${COINOP_PYTHON:-python3}"
PYGAME_VERSION="${PYGAME_VERSION:-2.1.2}"
AUTOSTART=/opt/retropie/configs/all/autostart.sh

echo "== COIN·OP install =="
echo "model:    $(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo unknown)"
echo "userland: $(dpkg --print-architecture 2>/dev/null || echo unknown)"
echo "python:   $("$PYTHON" --version 2>&1)"

if [ ! -f "$REPO_DIR/coinop/__main__.py" ]; then
    echo "ERROR: $REPO_DIR/coinop/__main__.py not found; run this from a copy of the repo." >&2
    exit 1
fi

echo
echo "== pygame =="
if "$PYTHON" -c "import pygame" >/dev/null 2>&1; then
    "$PYTHON" -c "import pygame; print('pygame', pygame.version.ver, 'SDL', pygame.get_sdl_version())"
else
    if ! "$PYTHON" -m pip --version >/dev/null 2>&1; then
        echo "pip is missing, installing python3-pip"
        sudo apt-get update
        sudo apt-get install -y python3-pip
    fi
    # Raspberry Pi OS / RetroPie point pip at piwheels, which has armhf wheels.
    echo "installing pygame==$PYGAME_VERSION for $(id -un) (pip --user)"
    if ! "$PYTHON" -m pip install --user "pygame==$PYGAME_VERSION"; then
        cat >&2 <<NOTE

WARNING: pip could not install pygame $PYGAME_VERSION.
  - Check that /etc/pip.conf has "extra-index-url=https://www.piwheels.org/simple".
  - The piwheels wheel needs the SDL2 runtime libraries:
      sudo apt-get install -y libsdl2-2.0-0 libsdl2-image-2.0-0 libsdl2-mixer-2.0-0 libsdl2-ttf-2.0-0
  - Building from source instead needs the -dev packages of the same, then
      $PYTHON -m pip install --user "pygame==$PYGAME_VERSION"
  - Do NOT use apt's python3-pygame on Buster: it is pygame 1.9, which COIN·OP cannot use.
NOTE
        exit 1
    fi
    if ! "$PYTHON" -c "import pygame" >/dev/null 2>&1; then
        echo "ERROR: pygame installed but does not import; run: $PYTHON -c 'import pygame'" >&2
        echo "A missing libSDL2-*.so means: sudo apt-get install -y libsdl2-2.0-0 libsdl2-image-2.0-0 libsdl2-mixer-2.0-0 libsdl2-ttf-2.0-0" >&2
        exit 1
    fi
    "$PYTHON" -c "import pygame; print('pygame', pygame.version.ver, 'SDL', pygame.get_sdl_version())"
fi

echo
echo "== Copying files to $DEST =="
sudo mkdir -p "$DEST"
sudo rm -rf "$DEST/coinop"
sudo cp -r "$REPO_DIR/coinop" "$DEST/coinop"
sudo find "$DEST/coinop" -name '__pycache__' -type d -prune -exec rm -rf {} +
sudo chmod -R a+rX "$DEST/coinop"
sudo install -m 0755 "$SCRIPT_DIR/coinop-loop.sh" "$DEST/coinop-loop.sh"
sudo install -m 0644 "$SCRIPT_DIR/autostart.sh.example" "$DEST/autostart.sh.example"
echo "  $DEST/coinop/"
echo "  $DEST/coinop-loop.sh"
echo "  $DEST/autostart.sh.example"

echo
echo "== Import check =="
(cd "$DEST" && "$PYTHON" -c "import coinop.launcher, coinop.input; print('ok')")

cat <<MSG

== Done. One manual step left ==

Edit $AUTOSTART and change

    emulationstation #auto

to

    #emulationstation #auto
    $DEST/coinop-loop.sh

(the full example is in $DEST/autostart.sh.example). Then reboot.

To go back to stock RetroPie: put the file back to the single line
"emulationstation #auto" and reboot. From a running COIN·OP, Select ->
"Quit to EmulationStation" gets you there without editing anything.

Log: /tmp/coinop-loop.log (loop decisions, frontend stderr).
Last game command: /tmp/coinop-launch.last.sh
MSG
