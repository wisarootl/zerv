from pathlib import Path

import pytest
from bake import Context, bake_settings, context

from scripts.bakefile.mixins.testing import ZervTestMixin
from tests.unit.conftest import Run


class _Bakebook(ZervTestMixin):
    rust_project_dir = "rust"
    python_project_dir = "python"
    node_project_dir = "nodejs"


class TestTestSteps:
    def test_tiers_of_each_suite(self, tmp_path: Path) -> None:
        with context(chdir=tmp_path):
            steps = _Bakebook()._get_test_steps()

        assert {name: step.tier for name, step in steps.items() if step.at == "test"} == {
            "rust-unit": "unit",
            "rust-crate": "integration",
            "python-package": "unit",
            "bakefile-scripts": "unit",
            "npm-package": "unit",
        }

    def test_plain_run_is_quick(self, tmp_path: Path, runs: list[Run]) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test()

        commands = [run.cmd for run in runs]
        assert "cargo test --lib -p zerv" in commands
        assert not any("tarpaulin" in command for command in commands)

    def test_quick_rust_tests_need_no_docker(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        envs: list[dict[str, str]] = []
        monkeypatch.setattr(
            Context, "run", lambda _self, _cmd, **kwargs: envs.append(kwargs["env"])
        )

        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["rust-unit"])

        assert [(env["ZERV_TEST_DOCKER"], env["ZERV_TEST_NATIVE_GIT"]) for env in envs] == [
            ("false", "true")
        ]

    @pytest.mark.parametrize(
        ("ci", "install"),
        [
            (True, "bun install --frozen-lockfile --cwd nodejs --ignore-scripts"),
            (False, "bun install --frozen-lockfile --cwd nodejs"),
        ],
    )
    def test_ci_install_skips_dependency_lifecycle_scripts(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        runs: list[Run],
        ci: bool,
        install: str,
    ) -> None:
        monkeypatch.setattr(bake_settings, "ci", ci)

        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["bun-install"])

        assert runs == [Run(install, None)]

    def test_maturin_runs_from_the_project_venv_without_activation(
        self, tmp_path: Path, runs: list[Run]
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["maturin-develop"])

        assert runs == [Run("uv run --no-sync maturin develop", "python")]

    def test_the_rust_suite_runs_the_doc_examples(self, tmp_path: Path, runs: list[Run]) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["rust-crate"])

        assert Run("cargo test --doc -p zerv", None) in runs
