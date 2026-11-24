#!/bin/bash
# COIN·OP loop. Started from /opt/retropie/configs/all/autostart.sh in place of
# "emulationstation #auto". No X server: SDL draws straight to the display.
#
#   1. run "python3 -m coinop" with COINOP_LOOP=1 on the console
#   2. COIN·OP exits after writing its intent:
#        exit 10 or $COINOP_ES_MARKER exists  -> exec emulationstation
#        $COINOP_LAUNCH_FILE non-empty        -> run it (runcommand.sh ...), go to 1
#        neither                              -> crash or plain exit; restart
#   3. three runs in a row that end within 10 s with no intent -> exec emulationstation
#
# Environment overrides:
#   COINOP_DIR          install dir holding the coinop/ package (default /opt/coinop)
#   COINOP_PYTHON       interpreter                             (default python3)
#   COINOP_ARGS         extra args for python3 -m coinop        (default none)
#   COINOP_LAUNCH_FILE  launch file                             (default /tmp/coinop-launch.sh)
#   COINOP_ES_MARKER    quit-to-ES marker                       (default /tmp/coinop-to-es)
#   COINOP_ES_CMD       fallback command                        (default emulationstation)

set -u

COINOP_DIR="${COINOP_DIR:-/opt/coinop}"
COINOP_PYTHON="${COINOP_PYTHON:-python3}"
COINOP_ARGS="${COINOP_ARGS:-}"
COINOP_ES_CMD="${COINOP_ES_CMD:-emulationstation}"
LOOP_LOG=/tmp/coinop-loop.log
LAST_LAUNCH=/tmp/coinop-launch.last.sh
FAST_EXIT_SECONDS=10
MAX_FAST_FAILURES=3
EXIT_TO_ES=10

export COINOP_LOOP=1
export COINOP_LAUNCH_FILE="${COINOP_LAUNCH_FILE:-/tmp/coinop-launch.sh}"
export COINOP_ES_MARKER="${COINOP_ES_MARKER:-/tmp/coinop-to-es}"

log() {
    echo "$(date '+%F %T') $*" >>"$LOOP_LOG"
}

hide_console() {
    if command -v clear >/dev/null 2>&1; then clear 2>/dev/null; fi
    if command -v setterm >/dev/null 2>&1; then setterm --cursor off 2>/dev/null; fi
}

show_console() {
    if command -v setterm >/dev/null 2>&1; then setterm --cursor on 2>/dev/null; fi
    if command -v clear >/dev/null 2>&1; then clear 2>/dev/null; fi
}

to_emulationstation() {
    log "exec $COINOP_ES_CMD ($1)"
    rm -f "$COINOP_LAUNCH_FILE" "$COINOP_ES_MARKER"
    show_console
    # shellcheck disable=SC2086
    exec $COINOP_ES_CMD
}

if [ ! -f "$COINOP_DIR/coinop/__main__.py" ]; then
    to_emulationstation "no coinop package in $COINOP_DIR"
fi
if ! command -v "$COINOP_PYTHON" >/dev/null 2>&1; then
    to_emulationstation "no interpreter $COINOP_PYTHON"
fi

run_frontend() {
    # Subshell so the cd does not leak; stdin/stdout stay on the console.
    # stderr goes to the log so tracebacks are kept.
    # shellcheck disable=SC2086
    (cd "$COINOP_DIR" && exec "$COINOP_PYTHON" -m coinop $COINOP_ARGS) 2>>"$LOOP_LOG"
}

run_launch_file() {
    # Move the command aside first so a game that hangs or reboots the Pi
    # never relaunches on the next pass.
    mv -f "$COINOP_LAUNCH_FILE" "$LAST_LAUNCH"
    log "launch: $(head -c 500 "$LAST_LAUNCH")"
    hide_console
    # runcommand's launch menu reads the terminal, so give it the real tty.
    local rc
    if (exec </dev/tty) 2>/dev/null; then
        bash "$LAST_LAUNCH" </dev/tty
        rc=$?
    else
        bash "$LAST_LAUNCH"
        rc=$?
    fi
    log "game exited ($rc)"
}

fast_failures=0
log "loop start: $COINOP_PYTHON -m coinop $COINOP_ARGS in $COINOP_DIR"

while true; do
    rm -f "$COINOP_LAUNCH_FILE" "$COINOP_ES_MARKER"
    hide_console

    started=$(date +%s)
    run_frontend
    status=$?
    elapsed=$(( $(date +%s) - started ))

    if [ "$status" -eq "$EXIT_TO_ES" ] || [ -e "$COINOP_ES_MARKER" ]; then
        to_emulationstation "requested from menu (status $status)"
    fi

    if [ -s "$COINOP_LAUNCH_FILE" ]; then
        fast_failures=0
        run_launch_file
        continue
    fi

    log "frontend exited with no intent (status $status, ${elapsed}s)"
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
