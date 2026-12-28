from functools import partial

from bakelib import PythonSpace
from bakelib.spaces.base import LintSteps

# PythonSpace lints the package folder only; the bakefile tooling around it lives at the root
ROOT_PYTHON_PATHS = "bakefile.py scripts tests"


class RootPythonLintMixin(PythonSpace):
    def _get_lint_steps(self, **options: object) -> LintSteps:
        formatter = partial(self._command_lint_step, tier="fast", at="format")
        check = partial(self._command_lint_step, tier="fast", at="check", parallel=True)
        return (
            super()
            ._get_lint_steps(**options)
            .add(
                {
                    "root-toml-sort-pyproject": formatter(
                        "uv run toml-sort --sort-inline-arrays --in-place "
                        "--sort-first=project,dependency-groups pyproject.toml"
                    ),
                    "root-ruff-format": formatter(
                        f"uv run ruff format --exit-non-zero-on-format {ROOT_PYTHON_PATHS}"
                    ),
                    "root-ruff-check": formatter(
                        f"uv run ruff check --fix --exit-non-zero-on-fix {ROOT_PYTHON_PATHS}"
                    ),
                    "root-ty": check(
                        f"uv run ty check --error-on-warning --no-progress {ROOT_PYTHON_PATHS}"
                    ),
                    "root-deptry": check("uv run deptry ."),
                }
            )
        )
