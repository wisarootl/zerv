import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX shell and symlinks")

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "install.sh"
# macOS's sh is bash, which accepts what a stricter sh refuses
PLAIN_SH = shutil.which("dash") or "sh"
LATEST = '{\n  "tag_name": "v1.2.3",\n  "name": "Release 1.2.3"\n}'
RATE_LIMITED = '{"message": "API rate limit exceeded for 192.0.2.1."}'
OLD = b"\0old zerv"
NEW = b"\0new zerv"

FAKE_UNAME = """#!/bin/sh
case "$1" in
    -s) echo Darwin ;;
    -m) echo arm64 ;;
esac
"""
FAKE_CURL = """#!/bin/sh
case "$*" in
    *api.github.com*) cat "$FAKES/api"; exit ;;
esac
while [ $# -gt 0 ]; do
    case "$1" in
        https://*) echo "$1" >>"$FAKES/downloads" ;;
        -o) shift; output=$1 ;;
        -f*) refuses_errors=1 ;;
    esac
    shift
done
cat "$FAKES/binary" >"$output"
[ -z "$refuses_errors" ] || exit "$(cat "$FAKES/download-exit")"
"""


@dataclass(frozen=True)
class Installer:
    home: Path
    fakes: Path

    @property
    def zerv(self) -> Path:
        return self.home / ".local" / "bin" / "zerv"

    @property
    def installed(self) -> list[str]:
        return sorted(path.name for path in self.zerv.parent.iterdir())

    @property
    def downloads(self) -> list[str]:
        log = self.fakes / "downloads"
        return log.read_text().splitlines() if log.exists() else []

    def fake(self, name: str, content: str) -> None:
        (self.fakes / name).write_text(content)

    def run(self, *args: str, shell: str = "bash") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [shell, "-s", "--", *args],
            input=SCRIPT.read_text(),
            env={
                "HOME": str(self.home),
                "PATH": f"{self.fakes}{os.pathsep}{os.environ['PATH']}",
                "FAKES": str(self.fakes),
            },
            capture_output=True,
            text=True,
            timeout=30,
        )


@pytest.fixture
def installer(fake_home: Path, tmp_path: Path) -> Installer:
    for name, script in {"curl": FAKE_CURL, "uname": FAKE_UNAME}.items():
        (tmp_path / name).write_text(script)
        (tmp_path / name).chmod(0o755)
    (tmp_path / "binary").write_bytes(NEW)
    installer = Installer(fake_home, tmp_path)
    installer.fake("api", LATEST)
    installer.fake("download-exit", "0")
    installer.zerv.parent.mkdir(parents=True)
    return installer


@pytest.mark.parametrize("shell", ["bash", PLAIN_SH])
@pytest.mark.parametrize(("args", "version"), [([], "v1.2.3"), (["v0.9.0"], "v0.9.0")])
def test_installs_the_latest_or_the_named_version(
    installer: Installer, shell: str, args: list[str], version: str
) -> None:
    installer.zerv.write_bytes(OLD)

    result = installer.run(*args, shell=shell)

    assert (result.returncode, result.stderr) == (0, "")
    assert installer.downloads == [
        f"https://github.com/wislertt/zerv/releases/download/{version}/zerv-aarch64-apple-darwin"
    ]
    assert installer.zerv.read_bytes() == NEW
    assert os.access(installer.zerv, os.X_OK)
    assert installer.installed == ["zerv"]


def test_a_failed_download_keeps_the_installed_binary(installer: Installer) -> None:
    installer.zerv.write_bytes(OLD)
    installer.fake("download-exit", "22")

    result = installer.run("0.9.0")

    assert result.returncode == 1
    assert "Failed to download zerv-aarch64-apple-darwin 0.9.0" in result.stderr
    assert "try v0.9.0" in result.stderr
    assert installer.zerv.read_bytes() == OLD
    assert installer.installed == ["zerv"]


def test_an_error_page_keeps_the_installed_binary(installer: Installer) -> None:
    installer.zerv.write_bytes(OLD)
    installer.fake("binary", "<html><body>Bad gateway</body></html>\n")

    result = installer.run()

    assert result.returncode == 1
    assert "not a valid binary" in result.stderr
    assert installer.zerv.read_bytes() == OLD
    assert installer.installed == ["zerv"]


def test_the_rate_limit_stops_the_install(installer: Installer) -> None:
    installer.fake("api", RATE_LIMITED)

    result = installer.run()

    assert result.returncode == 1
    assert "rate limit is reached" in result.stderr
    assert "bash -s vX.X.X" in result.stderr
    assert installer.downloads == []
    assert installer.installed == []


@pytest.mark.parametrize("dangling", [False, True])
def test_replaces_a_symlink_and_leaves_its_target(
    installer: Installer, tmp_path: Path, dangling: bool
) -> None:
    target = tmp_path / "linked-zerv"
    if not dangling:
        target.write_bytes(OLD)
    installer.zerv.symlink_to(target)

    result = installer.run()

    assert result.returncode == 0, result.stderr
    assert not installer.zerv.is_symlink()
    assert installer.zerv.read_bytes() == NEW
    assert target.exists() != dangling
    assert dangling or target.read_bytes() == OLD


@pytest.mark.parametrize("linked", [False, True])
def test_refuses_a_directory_or_a_link_to_one(
    installer: Installer, tmp_path: Path, linked: bool
) -> None:
    directory = tmp_path / "directory" if linked else installer.zerv
    directory.mkdir()
    if linked:
        installer.zerv.symlink_to(directory)

    result = installer.run()

    assert result.returncode == 1
    assert "is a directory or a link to one" in result.stderr
    assert installer.downloads == []
    assert installer.zerv.is_symlink() == linked
    assert list(directory.iterdir()) == []
