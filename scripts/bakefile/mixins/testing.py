from dataclasses import replace
from typing import Any

from bake import StepFunction, bake_settings, command
from bakelib import PythonSpace, QuickTestSpace, RustSpace, TestStep, TestSteps
from bakelib.spaces.node.space import IGNORE_SCRIPTS

from scripts.bakefile.mixins.npm import NpmMixin

ROOT_TESTS = "tests"


class ZervTestMixin(RustSpace, PythonSpace, NpmMixin, QuickTestSpace):
    zerv_test_native_git: bool = False
    zerv_test_docker: bool = True
    zerv_force_rust_log_off: bool = False

    def _rust_test_env(self) -> dict[str, str]:
        return {
            "ZERV_TEST_NATIVE_GIT": str(self.zerv_test_native_git).lower(),
            "ZERV_TEST_DOCKER": str(self.zerv_test_docker).lower(),
            "ZERV_FORCE_RUST_LOG_OFF": str(self.zerv_force_rust_log_off).lower(),
            "RUST_BACKTRACE": "1",
            "RUST_LOG": "cargo_tarpaulin=off",
        }

    def _rust_quick_tests(self) -> None:
        env = {**self._rust_test_env(), "ZERV_TEST_NATIVE_GIT": "true", "ZERV_TEST_DOCKER": "false"}
        self.ctx.run("cargo test --lib -p zerv", env=env)

    def _tarpaulin(self) -> None:
        # its own target dir: an instrumented target/debug/zerv would reach the venv and npm tests
        # llvm: Linux defaults to ptrace, which does not count the zerv program that tests start
        self.ctx.run(
            "cargo tarpaulin "
            "--engine llvm "
            "--target-dir target/tarpaulin "
            "--features test-utils "
            "--out Xml --out Html --out Lcov "
            "--output-dir coverage "
            "--include-tests "
            "--timeout 600 "
            "--skip-clean "
            "--implicit-test-threads "
            "--exclude-files 'rust/src/main.rs' "
            "--exclude-files '**/tests/**' "
            "--exclude-files 'rust/src/test_utils/git/native.rs' "
            "-- --quiet --include-ignored",
            env=self._rust_test_env(),
        )
        self.ctx.run("cargo test --doc -p zerv")

    def _bun_install_for_tests(self) -> None:
        install = self._bun_install()
        self.ctx.run(f"{install} {IGNORE_SCRIPTS}" if bake_settings.ci else install)

    def _root_tests(self, durations: object) -> None:
        cmd = f"uv run pytest {ROOT_TESTS}"
        if durations is not None:
            cmd += f" --durations={durations}"
        self.ctx.run(cmd)

    def _get_test_steps(self, **options: object) -> TestSteps:
        durations = options.get("durations")
        steps = super()._get_test_steps(**options).remove("pytest-unit", "test-script")
        return steps.add(
            {
                "maturin-develop": TestStep(
                    lambda: self._python_run("uv run --no-sync maturin develop"),
                    at="prepare",
                    help="Build the zerv binary into the venv for the Python package tests",
                ),
                "cargo-build": TestStep(
                    lambda: self.ctx.run("cargo build"),
                    at="prepare",
                    help="Build target/debug/zerv for the npm package tests",
                ),
                "bun-install": TestStep(
                    self._bun_install_for_tests,
                    at="prepare",
                    help="Install the npm package's dependencies",
                ),
                "rust-crate": TestStep(
                    self._tarpaulin,
                    at="test",
                    fold=False,
                    help="Run the crate's tests: all with Docker and coverage, "
                    "or in quick only the unit tests with native Git",
                ),
                "python-package": replace(
                    self._python_package_step(durations=durations),
                    help="Run the zerv-version Python package tests in python/tests, "
                    "or in quick only those not marked slow",
                ),
                "bakefile-scripts": TestStep(
                    lambda: self._root_tests(durations),
                    at="test",
                    fold=False,
                    help="Run the root tests of bakefile.py and scripts/",
                ),
                "npm-package": TestStep(
                    self._test_js,
                    at="test",
                    fold=False,
                    help="Run the npm package's node:test suite with coverage",
                ),
            }
        )

    def _python_package_step(self, **test_options: Any) -> TestStep:
        return self._pytest_step("tests", tier="unit", parallel=True, **test_options)

    def _get_quick_tests(self, **options: Any) -> dict[str, StepFunction]:
        python_package = self._python_package_step(
            durations=options.get("durations"), markers="not slow", coverage_report=False
        )
        return {
            **super()._get_quick_tests(**options),
            "rust-crate": self._rust_quick_tests,
            "python-package": python_package.run,
        }

    @command()
    def open_coverage(self):
        self.ctx.run("open coverage/tarpaulin-report.html")
