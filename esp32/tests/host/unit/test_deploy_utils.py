import subprocess
import sys
from pathlib import Path

import deploy
import pytest


class Board:
    """Model mpremote command results without using a serial device."""

    def __init__(self) -> None:
        self.files = {"main.py", "lib/", "lib/driver.py", "lib/other.py", "secrets.py", "settings.json", "other.py"}
        self.removed: list[str] = []
        self.copied: list[str] = []
        self.resets = 0
        self.fail: tuple[str, ...] = ()
        self.contacted = False

    def run(self, cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        """Expose size-prefixed mpremote listings and simulate one command failure."""
        self.contacted = True
        assert cmd[:3] == ["mpremote", "connect", "TEST"]
        action, *args = cmd[3:]
        if self.fail and tuple(cmd[3 : 3 + len(self.fail)]) == self.fail:
            return subprocess.CompletedProcess(cmd, 1, "", "simulated failure")
        output = ""
        if action == "ls":
            prefix = args[0] + "/" if args else ""
            output = f"ls :{prefix}\n"
            for name in sorted(self.files):
                if name.startswith(prefix) and name != prefix and "/" not in name[len(prefix) :].rstrip("/"):
                    output += f"        1234 {name[len(prefix) :]}\n"
        elif action == "mkdir":
            self.files.add(args[0] + "/")
        elif action == "rm":
            self.files.remove(args[0])
            self.removed.append(args[0])
        elif action == "cp":
            assert Path(args[0]).is_file()
            self.copied.append(args[1])
            self.files.add(args[1].lstrip(":"))
        elif action == "soft-reset":
            self.resets += 1
        else:
            pytest.fail(f"Unexpected mpremote command: {cmd}")
        return subprocess.CompletedProcess(cmd, 0, output, "")


@pytest.fixture
def board(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Board:
    """Use a temporary project and route every mpremote call to the fake board."""
    monkeypatch.chdir(tmp_path)
    device = Board()
    monkeypatch.setattr(subprocess, "run", device.run)
    monkeypatch.setattr(sys, "argv", ["deploy.py", "--port", "TEST", "--manifest", "files.txt"])
    Path("files.txt").write_text("# firmware\nmain.py # boot target\nlib/driver.py\nutils/tools.py\nsecrets.py\n")
    for path in ("main.py", "lib/driver.py", "utils/tools.py"):
        Path(path).parent.mkdir(exist_ok=True)
        Path(path).touch()
    return device


def test_clean_replaces_only_project_files(board: Board) -> None:
    """Read directory listings, preserve credentials and keep unrelated modules."""
    sys.argv.append("--clean")
    assert deploy.main() == 0
    assert set(board.removed) == {"main.py", "lib/driver.py"}
    assert board.copied == [":main.py", ":lib/driver.py", ":utils/tools.py"]
    assert "utils/" in board.files
    assert board.resets == 1


@pytest.mark.parametrize("manifest", [None, "# empty", "secrets.py", "main.py\nmissing.py"])
def test_preflight_before_clean(board: Board, manifest: str | None) -> None:
    """A missing or unusable file list must fail before any board operations."""
    if manifest is None:
        Path("files.txt").unlink()
    else:
        Path("files.txt").write_text(manifest)
    sys.argv.append("--clean")
    assert deploy.main() != 0
    assert not board.contacted


@pytest.mark.parametrize("pending", [None, ""])
def test_retry_requires_pending_files(board: Board, pending: str | None) -> None:
    """Missing and empty retry lists cannot count as successful transfers."""
    sys.argv.append("--retry")
    if pending is not None:
        Path(".failed_files.txt").write_text(pending)
    assert deploy.main() != 0
    assert not board.contacted


def test_failed_transfer_and_retry(board: Board, capsys: pytest.CaptureFixture[str]) -> None:
    """An absent retry source stays pending until it is actually copied."""
    board.fail = ("cp", "lib/driver.py")
    assert deploy.main() != 0
    assert board.resets == 0
    assert "--port TEST --retry" in capsys.readouterr().out

    board.fail = ()
    board.copied.clear()
    sys.argv.append("--retry")
    Path("lib/driver.py").unlink()
    assert deploy.main() != 0
    assert not board.copied
    assert board.resets == 0

    Path("lib/driver.py").touch()
    assert deploy.main() == 0
    assert board.copied == [":lib/driver.py"]
    assert board.resets == 1
    assert not Path(".failed_files.txt").exists()


@pytest.mark.parametrize(
    ("mode", "command"),
    [("--list", "ls"), ("--clean", "ls"), ("--clean", "rm"), ("--clean", "mkdir"), ("--clean", "soft-reset")],
)
def test_board_failure_is_not_success(
    board: Board, mode: str, command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failed board operation must be visible to callers and the operator."""
    board.fail = (command,)
    sys.argv.append(mode)
    assert deploy.main() != 0
    assert "Deployment successful" not in capsys.readouterr().out
    assert board.resets == 0


def test_present_credentials_and_extra_file(board: Board) -> None:
    """Include configured credentials and deploy explicitly requested extras once."""
    Path("secrets.py").touch()
    Path("extra.py").touch()
    sys.argv.extend(["--files", "extra.py", "main.py"])
    assert deploy.main() == 0
    assert board.copied.count(":main.py") == 1
    assert ":extra.py" in board.copied
    assert ":secrets.py" in board.copied
