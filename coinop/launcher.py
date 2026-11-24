"""Turns a Game into the shell command EmulationStation would run and hands it
to pi/coinop-loop.sh through a file.

In the loop (env COINOP_LOOP == "1"):
  launch()                   writes the command to $COINOP_LAUNCH_FILE, exit_code = 0
  quit_to_emulationstation() removes the launch file, creates $COINOP_ES_MARKER,
                             exit_code = 10

Outside the loop (development) both only log and return the command, and
exit_code stays None so the UI can show it in a toast.
"""
from __future__ import annotations

import logging
import os
import re

log = logging.getLogger("coinop.launcher")

DEFAULT_LAUNCH_FILE = "/tmp/coinop-launch.sh"
DEFAULT_ES_MARKER = "/tmp/coinop-to-es"
EXIT_LAUNCH = 0
EXIT_TO_ES = 10

_TOKEN_RE = re.compile(r"%(ROM_RAW|ROM|BASENAME|SYSTEM)%")


def shell_quote(value: str) -> str:
    """POSIX single-quote escaping: wrap in '...' and turn each ' into '\\''."""
    return "'" + value.replace("'", "'\\''") + "'"


def _basename(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


class Launcher:
    def __init__(self, library, environ: dict = None):
        self.library = library
        env = os.environ if environ is None else environ
        self._in_loop = env.get("COINOP_LOOP", "") == "1"
        self.launch_file = env.get("COINOP_LAUNCH_FILE") or DEFAULT_LAUNCH_FILE
        self.es_marker = env.get("COINOP_ES_MARKER") or DEFAULT_ES_MARKER
        self.exit_code = None

    def in_loop(self) -> bool:
        return self._in_loop

    def build_command(self, game) -> str:
        if game is None:
            return ""
        try:
            info = self.library.system_info(game.system) or {}
        except Exception:  # library problems must not crash the menu
            log.exception("system_info(%r) failed", game.system)
            info = {}
        command = str(info.get("command") or "").strip()
        if not command:
            log.warning("no command for system '%s'", game.system)
            return ""
        rom = game.rom_path
        values = {
            "ROM_RAW": rom,
            "ROM": shell_quote(rom),
            "BASENAME": _basename(rom),
            "SYSTEM": game.system,
        }
        # One pass, so a substituted value is never substituted again.
        return _TOKEN_RE.sub(lambda m: values[m.group(1)], command)

    def launch(self, game) -> str:
        command = self.build_command(game)
        if not command:
            log.warning("nothing to launch")
            return ""
        if self._in_loop:
            self._remove(self.es_marker)
            if not self._write(self.launch_file, command + "\n"):
                log.error("could not write launch file %s, not exiting", self.launch_file)
                return command
            self._record_play(game)
            self.exit_code = EXIT_LAUNCH
            log.info("launch: %s", command)
        else:
            self._record_play(game)
            log.info("launch (dev mode, not exiting): %s", command)
        return command

    def quit_to_emulationstation(self) -> str:
        if self._in_loop:
            self._remove(self.launch_file)
            if os.path.exists(self.launch_file):
                # Could not delete it; blank it so the loop reads "no launch".
                self._write(self.launch_file, "")
            self._write(self.es_marker, "emulationstation\n")
            self.exit_code = EXIT_TO_ES
            log.info("quit to EmulationStation")
        else:
            log.info("quit to EmulationStation (dev mode, not exiting)")
        return "emulationstation"

    # -- helpers -------------------------------------------------------------

    def _record_play(self, game) -> None:
        try:
            self.library.record_play(game)
        except Exception:
            log.exception("record_play failed for %s", getattr(game, "id", game))

    @staticmethod
    def _write(path: str, text: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
            return True
        except OSError as exc:
            log.error("cannot write %s: %s", path, exc)
            return False

    @staticmethod
    def _remove(path: str) -> None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except OSError as exc:
            log.warning("cannot remove %s: %s", path, exc)
