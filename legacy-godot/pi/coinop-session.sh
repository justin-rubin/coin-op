#!/bin/bash
# X client started by coinop-loop.sh through xinit. Turns off screen blanking
# and DPMS (an arcade cabinet should never go dark on its own), then replaces
# itself with the COIN·OP binary so X exits when the frontend exits.
#
# Usage (from the loop): xinit /opt/coinop/coinop-session.sh <binary> [args...] -- :0 ...

set -u

if command -v xset >/dev/null 2>&1; then
    xset s off >/dev/null 2>&1
    xset s noblank >/dev/null 2>&1
    xset -dpms >/dev/null 2>&1
fi

exec "$@"
