#!/bin/bash
# COIN·OP loop. Started from /opt/retropie/configs/all/autostart.sh in place of
# "emulationstation #auto".
#
#   1. start COIN·OP in a bare X session (xinit) or, optionally, in cage
#   2. COIN·OP exits after writing its intent to a file:
#        $COINOP_LAUNCH_FILE non-empty  -> run it (runcommand.sh ...), then go to 1
#        $COINOP_ES_MARKER exists       -> exec emulationstation
#        neither                        -> crash or plain exit; restart
#   3. three short-lived runs in a row with no intent -> exec emulationstation
#
# xinit does not pass the client's exit code through, which is why intent is
# carried in files rather than exit codes.
#
# Environment overrides:
#   COINOP_DIR      install dir                (default /opt/coinop)
#   COINOP_BIN      frontend binary            (default $COINOP_DIR/coinop.arm64,
#                                               falls back to coinop.arm32)
#   COINOP_ARGS     extra args for the binary  (default --fullscreen)
#   COINOP_DISPLAY  x11 or cage                (default x11)
#   COINOP_ES_CMD   fallback command           (default emulationstation)

set -u

COINOP_DIR="${COINOP_DIR:-/opt/coinop}"
COINOP_ARGS="${COINOP_ARGS:---fullscreen}"
COINOP_DISPLAY="${COINOP_DISPLAY:-x11}"
COINOP_ES_CMD="${COINOP_ES_CMD:-emulationstation}"
SESSION="$COINOP_DIR/coinop-session.sh"
LOOP_LOG=/tmp/coinop-loop.log
X_LOG=/tmp/coinop-x.log
FAST_EXIT_SECONDS=10
MAX_FAST_FAILURES=3

export COINOP_LOOP=1
export COINOP_LAUNCH_FILE="${COINOP_LAUNCH_FILE:-/tmp/coinop-launch.sh}"
export COINOP_ES_MARKER="${COINOP_ES_MARKER:-/tmp/coinop-to-es}"

log() {
    echo "$(date '+%F %T') $*" >>"$LOOP_LOG"
}

clear_console() {
    clear 2>/dev/null
    setterm --cursor off 2>/dev/null
}

to_emulationstation() {
    log "exec $COINOP_ES_CMD ($1)"
    rm -f "$COINOP_LAUNCH_FILE" "$COINOP_ES_MARKER"
    setterm --cursor on 2>/dev/null
    clear 2>/dev/null
    # shellcheck disable=SC2086
    exec $COINOP_ES_CMD
}

if [ -z "${COINOP_BIN:-}" ]; then
    COINOP_BIN="$COINOP_DIR/coinop.arm64"
    if [ ! -x "$COINOP_BIN" ] && [ -x "$COINOP_DIR/coinop.arm32" ]; then
        COINOP_BIN="$COINOP_DIR/coinop.arm32"
    fi
fi

if [ ! -x "$COINOP_BIN" ]; then
    to_emulationstation "no executable frontend at $COINOP_BIN"
fi

run_frontend() {
    # shellcheck disable=SC2086
    case "$COINOP_DISPLAY" in
        cage)
            cage -- "$COINOP_BIN" --display-driver wayland $COINOP_ARGS >"$X_LOG" 2>&1
            ;;
        *)
            if [ -x "$SESSION" ]; then
                xinit "$SESSION" "$COINOP_BIN" $COINOP_ARGS -- :0 -nocursor -nolisten tcp vt1 >"$X_LOG" 2>&1
            else
                xinit "$COINOP_BIN" $COINOP_ARGS -- :0 -nocursor -nolisten tcp vt1 >"$X_LOG" 2>&1
            fi
            ;;
    esac
}

run_launch_file() {
    # Move the command aside first so a game that hangs or reboots the Pi
    # never relaunches on the next pass.
    local script=/tmp/coinop-launch.last.sh
    mv -f "$COINOP_LAUNCH_FILE" "$script"
    log "launch: $(head -c 500 "$script")"
    clear 2>/dev/null
    setterm --cursor off 2>/dev/null
    # runcommand's launch menu reads the terminal, so give it the real tty.
    if (exec </dev/tty) 2>/dev/null; then
        bash "$script" </dev/tty
    else
        bash "$script"
    fi
    log "game exited ($?)"
}

fast_failures=0
log "loop start, binary $COINOP_BIN, display $COINOP_DISPLAY"

while true; do
    rm -f "$COINOP_LAUNCH_FILE" "$COINOP_ES_MARKER"
    clear_console

    started=$(date +%s)
    run_frontend
    status=$?
    elapsed=$(( $(date +%s) - started ))

    if [ -f "$COINOP_ES_MARKER" ]; then
        to_emulationstation "requested from menu"
    fi

    if [ -s "$COINOP_LAUNCH_FILE" ]; then
        fast_failures=0
        run_launch_file
        continue
    fi

    log "frontend exited with no intent (status $status, ${elapsed}s), see $X_LOG"
    if [ "$elapsed" -lt "$FAST_EXIT_SECONDS" ]; then
        fast_failures=$(( fast_failures + 1 ))
        if [ "$fast_failures" -ge "$MAX_FAST_FAILURES" ]; then
            to_emulationstation "$fast_failures fast failures in a row"
        fi
    else
        fast_failures=0
    fi
    sleep 1
done
