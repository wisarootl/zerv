from pathlib import Path

import pytest
from bake import context

from scripts.bakefile.mixins.root_lint import ROOT_PYTHON_PATHS, RootPythonLintMixin
from tests.unit.conftest import Run


class _Bakebook(RootPythonLintMixin):
    python_project_dir = "python"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "root"\nversion = "0.0.0"\n')
    (tmp_path / "python").mkdir()
    (tmp_path / "python/pyproject.toml").write_text('[project]\nname = "pkg"\nversion = "0.0.0"\n')
    monkeypatch.chdir(tmp_path)
    return tmp_path


class TestRootPythonLint:
    def test_lints_root_tooling_at_the_root(self, repo: Path, runs: list[Run]) -> None:
        with context(chdir=repo, dry_run=True):
            _Bakebook().lint(no_tiers=True, include=["root-*"])

        tools = [run for run in runs if run.cmd.startswith("uv run")]
        assert {run.cwd for run in tools} == {None}
        assert [run.cmd.split()[2] for run in tools] == [
            "toml-sort",
            "ruff",
            "ruff",
            "ty",
            "deptry",
        ]
        assert all(run.cmd.endswith(ROOT_PYTHON_PATHS) for run in tools if " ruff " in run.cmd)
        assert all(" ty " not in run.cmd or ROOT_PYTHON_PATHS in run.cmd for run in tools)

    def test_package_lint_stays_in_the_package(self, repo: Path, runs: list[Run]) -> None:
        with context(chdir=repo, dry_run=True):
            _Bakebook().lint(no_tiers=True, include=["ruff-*", "ty"])

        assert {run.cwd for run in runs if run.cmd.startswith("uv ")} == {"python"}
