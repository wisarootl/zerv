from pathlib import Path
from typing import Any

import pytest
from bake import Context, bake_settings, context

from scripts.bakefile.mixins.testing import ZervTestMixin
from tests.unit.conftest import Run


class _Bakebook(ZervTestMixin):
    rust_project_dir = "rust"
    python_project_dir = "python"
    node_project_dir = "nodejs"


class TestTestSteps:
    def test_every_suite_is_in_the_unit_tier(self, tmp_path: Path) -> None:
        with context(chdir=tmp_path):
            steps = _Bakebook()._get_test_steps()

        assert {name: step.tier for name, step in steps.items() if step.at == "test"} == {
            "rust-crate": "unit",
            "python-package": "unit",
            "bakefile-scripts": "unit",
            "npm-package": "unit",
        }

    @pytest.mark.parametrize(
        ("options", "quick"),
        [
            ({}, True),
            ({"tier": ["unit"]}, False),
            ({"slow": 1}, False),
            ({"all_tiers": True}, False),
            ({"no_tiers": True, "include": ["rust-crate"]}, False),
        ],
        ids=["plain", "tier-unit", "slow", "all-tiers", "ci"],
    )
    def test_the_crate_runs_once_and_quick_only_in_a_plain_run(
        self, tmp_path: Path, runs: list[Run], options: dict[str, Any], quick: bool
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(**options)

        crate = [run.cmd for run in runs if run.cmd.startswith(("cargo test", "cargo tarpaulin"))]
        if quick:
            assert crate == ["cargo test --lib -p zerv"]
        else:
            assert [cmd.split(" --")[0] for cmd in crate] == ["cargo tarpaulin", "cargo test"]
            assert Run("cargo test --doc -p zerv", None) in runs

    @pytest.mark.parametrize(
        ("options", "quick"),
        [
            ({}, True),
            ({"tier": ["unit"]}, False),
            ({"slow": 1}, False),
            ({"all_tiers": True}, False),
            ({"no_tiers": True, "include": ["python-package"]}, False),
        ],
        ids=["plain", "tier-unit", "slow", "all-tiers", "ci"],
    )
    def test_the_python_package_leaves_out_slow_tests_only_in_a_plain_run(
        self, tmp_path: Path, runs: list[Run], options: dict[str, Any], quick: bool
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(**options)

        (cmd,) = [run.cmd for run in runs if "pytest" in run.cmd and run.cwd == "python"]
        assert ('-m "not slow"' in cmd) is quick
        assert ("--cov" in cmd) is not quick

    @pytest.mark.parametrize("options", [{}, {"tier": ["unit"]}], ids=["quick", "full"])
    def test_the_other_suites_run_in_quick_and_in_full(
        self, tmp_path: Path, runs: list[Run], options: dict[str, Any]
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(**options)

        commands = [run.cmd for run in runs]
        assert sum("pytest tests" in command for command in commands) == 2
        assert "cargo build" in commands
        assert commands.count("bun run test:coverage") == 1

    def test_quick_rust_tests_need_no_docker(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        envs: list[dict[str, str]] = []

        def record(_self: Context, cmd: str, **kwargs: Any) -> None:
            if cmd.startswith("cargo test"):
                envs.append(kwargs["env"])

        monkeypatch.setattr(Context, "run", record)

        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test()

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

    def test_the_full_rust_suite_runs_the_ignored_tests_too(
        self, tmp_path: Path, runs: list[Run]
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["rust-crate"])

        [tarpaulin] = [run.cmd for run in runs if run.cmd.startswith("cargo tarpaulin")]
        assert "--include-ignored" in tarpaulin.split(" -- ")[1].split()

    def test_coverage_uses_the_engine_that_counts_programs_the_tests_start(
        self, tmp_path: Path, runs: list[Run]
    ) -> None:
        with context(chdir=tmp_path, dry_run=True):
            _Bakebook().test(no_tiers=True, include=["rust-crate"])

        [tarpaulin] = [run.cmd for run in runs if run.cmd.startswith("cargo tarpaulin")]
        assert "--engine llvm" in tarpaulin.split(" -- ")[0]
