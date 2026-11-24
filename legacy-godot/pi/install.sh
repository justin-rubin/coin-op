#!/bin/bash
# Installs COIN·OP on a RetroPie Pi. Run as the normal user (pi); it asks for
# sudo where needed. Expects this layout, as copied from the Mac:
#
#   <dir>/build/coinop.arm64 and/or <dir>/build/coinop.arm32
#   <dir>/pi/install.sh (this file), coinop-loop.sh, coinop-session.sh
#
# It does NOT edit autostart.sh. See autostart.sh.example and README.md.

set -eu

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="${BUILD_DIR:-$SCRIPT_DIR/../build}"
DEST="${COINOP_DIR:-/opt/coinop}"
AUTOSTART=/opt/retropie/configs/all/autostart.sh

echo "== COIN·OP install =="
echo "kernel: $(uname -m)   userland: $(dpkg --print-architecture 2>/dev/null)   glibc: $(ldd --version 2>/dev/null | head -n1)"

binaries=()
for b in "$BUILD_DIR"/coinop.arm64 "$BUILD_DIR"/coinop.arm32; do
    [ -f "$b" ] && binaries+=("$b")
done
if [ "${#binaries[@]}" -eq 0 ]; then
    echo "No build/coinop.arm64 or build/coinop.arm32 found in $BUILD_DIR." >&2
    echo "Export from the Godot editor first (see pi/README.md)." >&2
    exit 1
fi

# Decide by userland, not kernel: a Pi 4 on the 32-bit RetroPie image can boot
# a 64-bit kernel (uname -m says aarch64) while every program is still armhf.
userland="$(dpkg --print-architecture 2>/dev/null || true)"
case "$userland" in
    arm64) want=coinop.arm64 ;;
    armhf|armel) want=coinop.arm32 ;;
    *)
        case "$(getconf LONG_BIT 2>/dev/null)" in
            64) want=coinop.arm64 ;;
            32) want=coinop.arm32 ;;
            *) want="" ;;
        esac
        ;;
esac
if [ -n "$want" ]; then
    if [ -f "$BUILD_DIR/$want" ]; then
        # Install only the binary this Pi can run; the loop prefers arm64 when
        # both exist, which would fail on a 32-bit userland.
        binaries=("$BUILD_DIR/$want")
    else
        echo "ERROR: this Pi (${userland:-unknown} userland) needs build/$want, which is missing." >&2
        exit 1
    fi
fi

echo
echo "== Installing X (minimal, no desktop) =="
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    xserver-xorg-core xserver-xorg-input-libinput xinit x11-xserver-utils
# Client libraries Godot loads at runtime (most are already present on
# RetroPie; listed so a Lite image works too).
sudo apt-get install -y --no-install-recommends \
    libx11-6 libxcursor1 libxinerama1 libxrandr2 libxi6 libxext6 libxrender1 \
    libgl1 libegl1 libgl1-mesa-dri || \
    echo "WARNING: some runtime libraries failed to install; check the output above." >&2

echo
echo "== Copying files to $DEST =="
sudo mkdir -p "$DEST"
sudo rm -f "$DEST/coinop.arm64" "$DEST/coinop.arm32"
for b in "${binaries[@]}"; do
    sudo install -m 0755 "$b" "$DEST/"
    echo "  $DEST/$(basename "$b")"
done
sudo install -m 0755 "$SCRIPT_DIR/coinop-loop.sh" "$DEST/coinop-loop.sh"
sudo install -m 0755 "$SCRIPT_DIR/coinop-session.sh" "$DEST/coinop-session.sh"
sudo install -m 0644 "$SCRIPT_DIR/autostart.sh.example" "$DEST/autostart.sh.example"
echo "  $DEST/coinop-loop.sh"
echo "  $DEST/coinop-session.sh"

cat <<EOF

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

Logs: /tmp/coinop-loop.log (loop), /tmp/coinop-x.log (X + frontend).
EOF
