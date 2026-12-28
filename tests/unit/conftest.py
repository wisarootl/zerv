import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from bake import Context


@dataclass(frozen=True)
class Run:
    cmd: str
    cwd: str | None


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch) -> list[Run]:
    recorded: list[Run] = []

    def record(self: Context, cmd: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        _ = self
        text = cmd if isinstance(cmd, str) else " ".join(map(str, cmd))
        cwd = kwargs.get("cwd")
        recorded.append(Run(text, None if cwd is None else Path(cwd).as_posix()))
        stdout = "zerv-version 1.2.3" if text == "uv version" else ""
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(Context, "run", record)
    return recorded


@pytest.fixture(autouse=True)
def fake_home(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Spaces clean ~/.rustup and lock under ~/.cache: never let a test reach the real home
    home = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    return home


@pytest.fixture(autouse=True)
def no_keyring(monkeypatch: pytest.MonkeyPatch) -> None:
    # publish caches its token in the system keyring, which a fake HOME does not redirect
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
