import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import typer
from bake import Context, context
from bakelib import PythonSpace

from scripts.bakefile.mixins.github_release import GitHubReleaseSpace

LIST = ["gh", "release", "list", "--limit", "1000", "--json", "tagName,isDraft,isLatest"]
CREATE = ["gh", "release", "create", "v1.2.3", "--draft", "--verify-tag"]
CREATE += ["--title", "v1.2.3", "--notes", ""]
UPLOAD = ["gh", "release", "upload", "v1.2.3"]
VIEW = ["gh", "release", "view", "v1.2.3", "--json", "isDraft,assets"]
PUBLISH = ["gh", "release", "edit", "v1.2.3", "--draft=false"]
ASSETS = ["a.whl", "b.tar.gz"]


class _Bakebook(GitHubReleaseSpace):
    def _get_release_asset_names(self) -> list[str]:
        return ASSETS


class _PythonBakebook(GitHubReleaseSpace, PythonSpace):
    pass


def _release(
    tag: str, *, draft: bool = False, latest: bool = False, assets: list[str] | None = None
) -> dict[str, Any]:
    held = [{"name": name} for name in assets or []]
    return {"tagName": tag, "isDraft": draft, "isLatest": latest, "assets": held}


class FakeGh:
    def __init__(self, *releases: dict[str, Any]) -> None:
        self.releases = list(releases)
        self.failing: str | None = None
        self.calls: list[tuple[list[str], bool]] = []

    def run(self, ctx: Context, cmd: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        printed = kwargs.get("dry_run")
        if printed is None:
            printed = ctx.obj.dry_run
        self.calls.append((list(cmd), printed))
        if printed:
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")
        if cmd[2] == self.failing:
            raise typer.Exit(1)
        stdout = json.dumps(self.releases) if cmd[2] == "list" else ""
        if cmd[2] == "view":
            release = next((found for found in self.releases if found["tagName"] == cmd[3]), None)
            if release is None:
                raise typer.Exit(1)
            stdout = json.dumps(release)
        # gh colours even piped JSON when this variable is set
        if {**os.environ, **(kwargs.get("env") or {})}.get("CLICOLOR_FORCE"):
            stdout = f"\x1b[1;37m{stdout}\x1b[m"
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=stdout, stderr="")

    @property
    def executed(self) -> list[list[str]]:
        return [cmd for cmd, printed in self.calls if not printed]


@pytest.fixture
def gh(monkeypatch: pytest.MonkeyPatch) -> FakeGh:
    fake = FakeGh(_release("v1.2.3", draft=True), _release("v1.2.2", latest=True))
    monkeypatch.setattr(Context, "run", lambda ctx, cmd, **kwargs: fake.run(ctx, cmd, **kwargs))
    return fake


@pytest.fixture
def artifacts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    files = ["artifacts/dist-a/a.whl", "artifacts/dist-b/b.tar.gz"]
    for name in files:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(name)
    monkeypatch.chdir(tmp_path)
    return files


class TestDeploy:
    @pytest.mark.parametrize("version", ["1.2.3", "v1.2.3"])
    def test_publishes_the_draft_once_every_artifact_is_uploaded(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str], version: str
    ) -> None:
        with context(chdir=tmp_path):
            _Bakebook().deploy(version, registry="github-release")

        assert gh.executed == [
            LIST,
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=true"],
        ]

    def test_reads_the_releases_when_the_shell_forces_colour(
        self,
        tmp_path: Path,
        gh: FakeGh,
        artifacts: list[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("CLICOLOR_FORCE", "1")

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [
            LIST,
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=true"],
        ]

    def test_a_missing_release_starts_as_a_draft_of_its_tag(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str]
    ) -> None:
        gh.releases.clear()

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [
            LIST,
            CREATE,
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=true"],
        ]

    def test_a_missing_older_release_does_not_take_latest_from_a_newer_one(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str]
    ) -> None:
        gh.releases = [_release("v1.2.4", latest=True)]

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [
            LIST,
            CREATE,
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=false"],
        ]

    def test_a_failed_upload_leaves_the_draft_unpublished(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str]
    ) -> None:
        gh.failing = "upload"

        with context(chdir=tmp_path), pytest.raises(typer.Exit):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [LIST, [*UPLOAD, *artifacts, "--clobber"]]

    @pytest.mark.usefixtures("artifacts")
    def test_a_failed_lookup_creates_no_release(self, tmp_path: Path, gh: FakeGh) -> None:
        gh.failing = "list"

        with context(chdir=tmp_path), pytest.raises(typer.Exit):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [LIST]

    @pytest.mark.parametrize("held", [[], ASSETS[:1], ASSETS])
    def test_a_redeploy_completes_a_draft_then_publishes_it(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str], held: list[str]
    ) -> None:
        gh.releases = [_release("v1.2.3", draft=True, assets=held)]

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [
            LIST,
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=true"],
        ]

    @pytest.mark.usefixtures("artifacts")
    def test_a_redeploy_never_changes_a_complete_public_release(
        self, tmp_path: Path, gh: FakeGh, capsys: pytest.CaptureFixture[str]
    ) -> None:
        gh.releases = [_release("v1.2.4", latest=True), _release("v1.2.3", assets=ASSETS)]

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed == [LIST, VIEW]
        assert "v1.2.3 is already published" in "".join(capsys.readouterr())

    @pytest.mark.usefixtures("artifacts")
    def test_a_redeploy_refuses_a_public_release_without_an_asset(
        self, tmp_path: Path, gh: FakeGh, capsys: pytest.CaptureFixture[str]
    ) -> None:
        gh.releases = [_release("v1.2.3", latest=True, assets=ASSETS[1:])]

        with context(chdir=tmp_path), pytest.raises(typer.Exit) as stopped:
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert stopped.value.exit_code == 1
        assert gh.executed == [LIST, VIEW]
        assert "lacks a.whl." in "".join(capsys.readouterr())

    @pytest.mark.usefixtures("artifacts")
    @pytest.mark.parametrize(
        ("latest", "flag"), [("v1.2.10", "--latest=false"), ("v1.1.20", "--latest=true")]
    )
    def test_a_late_draft_does_not_take_latest_from_a_newer_release(
        self, tmp_path: Path, gh: FakeGh, latest: str, flag: str
    ) -> None:
        gh.releases = [_release(latest, latest=True), _release("v1.2.3", draft=True)]

        with context(chdir=tmp_path):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.executed[-1] == [*PUBLISH, flag]

    @pytest.mark.parametrize("bakebook", [_Bakebook, _PythonBakebook])
    @pytest.mark.parametrize("others", [[], [_release("v1.2.2", latest=True)]])
    def test_a_prerelease_never_becomes_latest(
        self,
        tmp_path: Path,
        gh: FakeGh,
        artifacts: list[str],
        bakebook: type[GitHubReleaseSpace],
        others: list[dict[str, Any]],
    ) -> None:
        (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "0.0.0"\n')
        tag = "v1.2.3-rc.1"
        gh.releases = [*others, _release(tag, draft=True)]

        with context(chdir=tmp_path):
            bakebook().deploy("1.2.3-rc.1", registry="github-release")

        assert gh.executed == [
            LIST,
            ["gh", "release", "upload", tag, *artifacts, "--clobber"],
            ["gh", "release", "edit", tag, "--draft=false", "--latest=false"],
        ]

    @pytest.mark.parametrize("bake_dry_run", [False, True])
    def test_a_dry_run_only_prints_the_upload_and_publish(
        self, tmp_path: Path, gh: FakeGh, artifacts: list[str], bake_dry_run: bool
    ) -> None:
        with context(chdir=tmp_path, dry_run=bake_dry_run):
            _Bakebook().deploy("1.2.3", registry="github-release", dry_run=not bake_dry_run)

        assert gh.executed == []
        assert [cmd for cmd, _ in gh.calls][-2:] == [
            [*UPLOAD, *artifacts, "--clobber"],
            [*PUBLISH, "--latest=true"],
        ]

    def test_no_assets_fails_before_any_gh_call(self, tmp_path: Path, gh: FakeGh) -> None:
        with context(chdir=tmp_path), pytest.raises(typer.Exit):
            _Bakebook().deploy("1.2.3", registry="github-release")

        assert gh.calls == []


class TestCheckDeploy:
    def test_passes_a_public_release_with_every_asset(self, tmp_path: Path, gh: FakeGh) -> None:
        gh.releases = [_release("v1.2.3", latest=True, assets=ASSETS)]

        with context(chdir=tmp_path):
            _Bakebook().check_deploy("1.2.3", registry="github-release")

        assert gh.executed == [VIEW]

    @pytest.mark.parametrize(
        "releases",
        [
            [_release("v1.2.2", latest=True, assets=ASSETS)],
            [_release("v1.2.3", draft=True, assets=ASSETS)],
            [_release("v1.2.3", latest=True, assets=ASSETS[1:])],
        ],
        ids=["no-release", "draft", "missing-asset"],
    )
    def test_refuses_a_release_users_cannot_install_from(
        self, tmp_path: Path, gh: FakeGh, releases: list[dict[str, Any]]
    ) -> None:
        gh.releases = releases

        with context(chdir=tmp_path), pytest.raises(typer.Exit) as stopped:
            _Bakebook().check_deploy("1.2.3", registry="github-release")

        assert stopped.value.exit_code == 1
        assert gh.executed == [VIEW]
