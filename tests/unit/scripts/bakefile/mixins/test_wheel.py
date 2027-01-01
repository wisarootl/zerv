import hashlib
import io
import json
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

import pytest
import typer
from bake import Context, context
from bakelib import BunSpace

from scripts.bakefile.mixins.wheel import BUILD_TARGETS, WheelMixin
from tests.unit.conftest import Run

_MANIFESTS = {
    "rust/Cargo.toml": '[package]\nname = "zerv"\nversion = "1.2.3"\n',
    "pyproject.toml": '[tool.uv]\npackage = false\n\n[tool.uv.workspace]\nmembers = ["python"]\n',
    "python/pyproject.toml": (
        '[project]\nname = "zerv-version"\nversion = "1.2.3"\nrequires-python = ">=3.11"\n'
    ),
    "nodejs/package.json": json.dumps({"name": "zerv-version", "version": "1.2.3"}, indent=4)
    + "\n",
}
_BUILD_OUTPUTS = ("dist/old.whl", "target/package/old.crate", "python/src/zerv.data/scripts/zerv")
# the settle phase reads the package name to look up; it uploads nothing
_SETTLE_LOOKUP = Run("uv version", "python")
_LINUX_GNU = "x86_64-unknown-linux-gnu"
_LINUX_MUSL = "x86_64-unknown-linux-musl"


class _Bakebook(WheelMixin, BunSpace):
    rust_project_dir = "rust"
    python_project_dir = "python"
    node_project_dir = "nodejs"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for name, content in {**_MANIFESTS, **dict.fromkeys(_BUILD_OUTPUTS, "stale")}.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(content)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _snapshot(project: Path) -> dict[str, str]:
    return {
        path.relative_to(project).as_posix(): path.read_text()
        for path in sorted(project.rglob("*"))
        if path.is_file()
    }


def _fake_wheel(dist: Path, binary: str = "zerv", content: str = "binary") -> None:
    dist.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dist / "zerv_version-1.2.3-py3-none-any.whl", "w") as wheel:
        wheel.writestr(f"zerv_version-1.2.3.data/scripts/{binary}", content)


@pytest.fixture
def maturin_writes_wheel(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def run(_self: Context, cmd: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd.startswith("uv run --no-sync maturin build"):
            _fake_wheel(project / "dist")
        # the build-version context reads the version before it sets one
        stdout = "zerv-version 1.2.3" if cmd == "uv version" else ""
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(Context, "run", run)


class TestBuild:
    @pytest.mark.parametrize("target", [None, _LINUX_GNU, _LINUX_MUSL])
    def test_dry_run_changes_nothing_on_disk(self, project: Path, target: str | None) -> None:
        before = _snapshot(project)

        with context(chdir=project, dry_run=True):
            _Bakebook().build(version="9.9.9", target=target)

        assert _snapshot(project) == before

    @pytest.mark.parametrize(
        ("target", "steps"),
        [
            (None, ["clean-dist", "clean-data", "maturin-build", "sdist"]),
            (
                _LINUX_GNU,
                ["rust-target", "clean-dist", "clean-data", "maturin-build", "sdist", "libc-check"],
            ),
            (
                _LINUX_MUSL,
                ["rust-target", "clean-dist", "clean-data", "maturin-build", "libc-check"],
            ),
            ("aarch64-apple-darwin", ["rust-target", "clean-dist", "clean-data", "maturin-build"]),
        ],
    )
    def test_steps_by_target(self, project: Path, target: str | None, steps: list[str]) -> None:
        with context(chdir=project, dry_run=True):
            planned = _Bakebook()._get_build_steps("9.9.9", target=target)

        assert sorted(planned) == sorted(steps)

    @pytest.mark.parametrize(
        ("target", "commands"),
        [
            (None, ["build --release --strip --out ../dist/", "sdist --out ../dist/"]),
            (
                "aarch64-apple-darwin",
                ["build --release --strip --out ../dist/ --target aarch64-apple-darwin"],
            ),
            (
                _LINUX_GNU,
                [
                    f"build --release --strip --out ../dist/ --target {_LINUX_GNU} "
                    "--zig --compatibility manylinux_2_17",
                    "sdist --out ../dist/",
                ],
            ),
        ],
    )
    def test_maturin_runs_from_the_project_venv_without_activation(
        self, project: Path, runs: list[Run], target: str | None, commands: list[str]
    ) -> None:
        with context(chdir=project, dry_run=True):
            _Bakebook().build(version="1.2.3", target=target)

        assert [run for run in runs if "maturin" in run.cmd] == [
            Run(f"uv run --no-sync maturin {command}", "python") for command in commands
        ]

    @pytest.mark.usefixtures("maturin_writes_wheel")
    def test_clears_dist_and_data_and_builds_the_wheel(self, project: Path) -> None:
        with context(chdir=project):
            _Bakebook().build(version="1.2.3")

        assert sorted(p.name for p in (project / "dist").iterdir()) == [
            "zerv_version-1.2.3-py3-none-any.whl"
        ]
        assert not (project / "python/src/zerv.data").exists()


class TestDeploy:
    @pytest.mark.parametrize("registry", ["crates", "pypi", "test-pypi", "github-release"])
    def test_dry_run_changes_nothing_on_disk(self, project: Path, registry: str) -> None:
        before = _snapshot(project)

        with context(chdir=project, dry_run=True):
            _Bakebook().deploy(registry=registry, version="9.9.9")

        assert _snapshot(project) == before

    def test_default_registry_is_test_pypi(self, project: Path, runs: list[Run]) -> None:
        with context(chdir=project, dry_run=True):
            _Bakebook().deploy()

        assert runs == [
            Run(
                "uv publish --publish-url https://test.pypi.org/legacy/ "
                "--check-url https://test.pypi.org/simple/",
                None,
            ),
            _SETTLE_LOOKUP,
        ]

    def test_pypi_deploy_needs_no_version(self, project: Path, runs: list[Run]) -> None:
        with context(chdir=project, dry_run=True):
            _Bakebook().deploy(registry="pypi")

        assert runs == [
            Run(
                "uv publish --publish-url https://upload.pypi.org/legacy/ "
                "--check-url https://pypi.org/simple/",
                None,
            ),
            _SETTLE_LOOKUP,
        ]

    @pytest.mark.parametrize("registry", ["crates", "pypi"])
    def test_a_registry_dry_run_says_in_the_report_that_nothing_was_uploaded(
        self, project: Path, registry: str
    ) -> None:
        # bake's own dry run, so the deploy steps only print
        with context(chdir=project, dry_run=True):
            book = _Bakebook()
            book.deploy(registry=registry, version="9.9.9", dry_run=True)
            report = [(entry.severity, entry.message) for entry in book.ctx.summary.entries]

        assert ("info", f"Dry run: nothing uploaded to {registry}") in report

    @pytest.mark.usefixtures("runs")
    def test_a_real_deploy_waits_for_the_wheel_and_adds_no_dry_run_line(
        self, project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        (project / "dist/old.whl").unlink()
        _fake_wheel(project / "dist")
        [wheel] = (project / "dist").iterdir()
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        release = {"urls": [{"filename": wheel.name, "digests": {"sha256": digest}}]}
        lookups: list[str] = []

        def urlopen(request: urllib.request.Request, **_: Any) -> io.BytesIO:
            lookups.append(request.full_url)
            return io.BytesIO(json.dumps(release).encode())

        monkeypatch.setattr(urllib.request, "urlopen", urlopen)

        with context(chdir=project):
            book = _Bakebook()
            book.deploy(registry="pypi", token="pypi-token")
            report = [entry.message for entry in book.ctx.summary.entries]

        assert lookups == ["https://pypi.org/pypi/zerv-version/1.2.3/json"]
        assert not any("Dry run" in message for message in report)


class TestReleaseBinaries:
    @staticmethod
    def _artifacts(root: Path) -> Path:
        for leg in BUILD_TARGETS:
            assert leg.target
            binary = "zerv.exe" if "windows" in leg.target else "zerv"
            _fake_wheel(root / f"dist-{leg.target}", binary=binary, content=leg.target)
        return root

    def test_uploads_each_targets_binary_named_by_target(
        self, project: Path, runs: list[Run]
    ) -> None:
        self._artifacts(project / "artifacts")

        with context(chdir=project):
            _Bakebook().deploy(registry="github-release", version="1.2.3")

        names = sorted(
            f"bin/zerv-{leg.target}{'.exe' if 'windows' in str(leg.target) else ''}"
            for leg in BUILD_TARGETS
        )
        upload = " ".join(["gh release upload v1.2.3", *names, "--clobber"])
        assert upload in [run.cmd for run in runs]
        assert (project / "bin/zerv-aarch64-apple-darwin").read_text() == "aarch64-apple-darwin"

    def test_fails_when_a_target_is_missing(self, project: Path, runs: list[Run]) -> None:
        artifacts = self._artifacts(project / "artifacts")
        for path in (artifacts / "dist-aarch64-apple-darwin").iterdir():
            path.unlink()
        (artifacts / "dist-aarch64-apple-darwin").rmdir()

        with context(chdir=project), pytest.raises(typer.Exit):
            _Bakebook().deploy(registry="github-release", version="1.2.3")

        assert not (project / "bin").exists()
        assert not [run for run in runs if run.cmd.startswith("gh ")]


class TestCheckDeploy:
    ASSETS = (
        "zerv-aarch64-apple-darwin",
        "zerv-aarch64-pc-windows-msvc.exe",
        "zerv-aarch64-unknown-linux-gnu",
        "zerv-aarch64-unknown-linux-musl",
        "zerv-x86_64-apple-darwin",
        "zerv-x86_64-pc-windows-msvc.exe",
        "zerv-x86_64-unknown-linux-gnu",
        "zerv-x86_64-unknown-linux-musl",
    )

    @staticmethod
    def _hold(monkeypatch: pytest.MonkeyPatch, assets: tuple[str, ...]) -> None:
        release = {"isDraft": False, "assets": [{"name": name} for name in assets]}

        def run(_self: Context, cmd: Any, **_: Any) -> subprocess.CompletedProcess[str]:
            return subprocess.CompletedProcess(cmd, 0, json.dumps(release), "")

        monkeypatch.setattr(Context, "run", run)

    def test_github_release_passes_with_the_binary_of_every_target(
        self, project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self._hold(monkeypatch, self.ASSETS)

        with context(chdir=project):
            _Bakebook().check_deploy("1.2.3", registry="github-release")

    @pytest.mark.parametrize("missing", ASSETS)
    def test_github_release_names_the_binary_it_lacks(
        self,
        project: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        missing: str,
    ) -> None:
        self._hold(monkeypatch, tuple(name for name in self.ASSETS if name != missing))

        with context(chdir=project), pytest.raises(typer.Exit):
            _Bakebook().check_deploy("1.2.3", registry="github-release")

        assert f"lacks {missing}." in " ".join("".join(capsys.readouterr()).split())
