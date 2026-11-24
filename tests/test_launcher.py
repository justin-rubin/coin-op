from __future__ import annotations

import os
import subprocess

from coinop.launcher import EXIT_TO_ES, Launcher, shell_quote


class FakeGame:
    def __init__(self, system, rom_path):
        self.system = system
        self.rom_path = rom_path
        self.id = system + "/" + os.path.basename(rom_path)


class FakeLibrary:
    def __init__(self, commands):
        self.commands = commands
        self.played = []
        self.home = "/home/pi"

    def system_info(self, name):
        if name not in self.commands:
            return {}
        return {"name": name, "fullname": name, "path": "", "extensions": [],
                "command": self.commands[name]}

    def record_play(self, game):
        self.played.append(game)


RUNCOMMAND = "/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ %SYSTEM% %ROM%"
ROM = "/home/pi/RetroPie/roms/arcade/Teenage Mutant Ninja Turtles (Konami's).zip"


def loop_env(tmp_path):
    return {
        "COINOP_LOOP": "1",
        "COINOP_LAUNCH_FILE": str(tmp_path / "launch.sh"),
        "COINOP_ES_MARKER": str(tmp_path / "to-es"),
    }


def test_shell_quote_roundtrips_through_sh():
    quoted = shell_quote(ROM)
    assert quoted == "'/home/pi/RetroPie/roms/arcade/Teenage Mutant Ninja Turtles (Konami'\\''s).zip'"
    out = subprocess.run(["sh", "-c", "printf %s " + quoted], stdout=subprocess.PIPE, check=True)
    assert out.stdout.decode() == ROM


def test_substitutions():
    lib = FakeLibrary({"arcade": "run %ROM% raw=%ROM_RAW% base=%BASENAME% sys=%SYSTEM%"})
    cmd = Launcher(lib, {}).build_command(FakeGame("arcade", ROM))
    assert cmd == ("run " + shell_quote(ROM) + " raw=" + ROM
                   + " base=Teenage Mutant Ninja Turtles (Konami's) sys=arcade")


def test_substituted_values_are_not_resubstituted():
    lib = FakeLibrary({"nes": "x %ROM_RAW% %SYSTEM%"})
    cmd = Launcher(lib, {}).build_command(FakeGame("nes", "/r/%SYSTEM%.nes"))
    assert cmd == "x /r/%SYSTEM%.nes nes"


def test_runcommand_line():
    lib = FakeLibrary({"arcade": RUNCOMMAND})
    cmd = Launcher(lib, {}).build_command(FakeGame("arcade", "/roms/tmnt.zip"))
    assert cmd == "/opt/retropie/supplementary/runcommand/runcommand.sh 0 _SYS_ arcade '/roms/tmnt.zip'"


def test_dev_mode_does_not_write_or_exit(tmp_path):
    env = loop_env(tmp_path)
    del env["COINOP_LOOP"]
    lib = FakeLibrary({"arcade": RUNCOMMAND})
    launcher = Launcher(lib, env)
    assert not launcher.in_loop()
    game = FakeGame("arcade", ROM)
    cmd = launcher.launch(game)
    assert cmd.startswith("/opt/retropie")
    assert launcher.exit_code is None
    assert lib.played == [game]
    assert not (tmp_path / "launch.sh").exists()
    assert launcher.quit_to_emulationstation() == "emulationstation"
    assert launcher.exit_code is None
    assert not (tmp_path / "to-es").exists()


def test_loop_mode_writes_launch_file_and_clears_stale_marker(tmp_path):
    env = loop_env(tmp_path)
    (tmp_path / "to-es").write_text("stale\n")
    lib = FakeLibrary({"arcade": RUNCOMMAND})
    launcher = Launcher(lib, env)
    assert launcher.in_loop()
    assert launcher.exit_code is None
    game = FakeGame("arcade", ROM)
    cmd = launcher.launch(game)
    assert launcher.exit_code == 0
    assert (tmp_path / "launch.sh").read_text() == cmd + "\n"
    assert not (tmp_path / "to-es").exists()
    assert lib.played == [game]


def test_loop_quit_to_es(tmp_path):
    env = loop_env(tmp_path)
    (tmp_path / "launch.sh").write_text("old command\n")
    launcher = Launcher(FakeLibrary({}), env)
    assert launcher.quit_to_emulationstation() == "emulationstation"
    assert launcher.exit_code == EXIT_TO_ES == 10
    assert not (tmp_path / "launch.sh").exists()
    assert (tmp_path / "to-es").exists()


def test_missing_command(tmp_path, caplog):
    env = loop_env(tmp_path)
    lib = FakeLibrary({"nes": "   "})
    launcher = Launcher(lib, env)
    with caplog.at_level("WARNING", logger="coinop.launcher"):
        assert launcher.launch(FakeGame("nes", "/roms/smb.nes")) == ""
        assert launcher.launch(FakeGame("unknown", "/roms/x.bin")) == ""
    assert "no command" in caplog.text
    assert launcher.exit_code is None
    assert lib.played == []
    assert not (tmp_path / "launch.sh").exists()


def test_none_game():
    assert Launcher(FakeLibrary({}), {}).launch(None) == ""


def test_defaults():
    launcher = Launcher(FakeLibrary({}), {"COINOP_LOOP": "0"})
    assert not launcher.in_loop()
    assert launcher.launch_file == "/tmp/coinop-launch.sh"
    assert launcher.es_marker == "/tmp/coinop-to-es"
