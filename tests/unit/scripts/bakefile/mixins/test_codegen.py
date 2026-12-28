from pathlib import Path

import pytest
from bake import context

from scripts.bakefile.codegen import PYTHON_MODULE, TS_MODULE
from scripts.bakefile.mixins.codegen import CodegenMixin
from tests.unit.conftest import Run


@pytest.fixture
def generated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    paths = [tmp_path / PYTHON_MODULE, tmp_path / TS_MODULE]
    for path in paths:
        path.parent.mkdir(parents=True)
        path.write_text("committed")
    monkeypatch.chdir(tmp_path)
    return paths


class TestCodegen:
    @pytest.mark.parametrize("check", [False, True])
    def test_dry_run_leaves_generated_files_unchanged(
        self, generated: list[Path], runs: list[Run], check: bool
    ) -> None:
        with context(chdir=generated[0].parents[3], dry_run=True):
            CodegenMixin().codegen(check=check)

        assert all(path.read_text() == "committed" for path in generated)
        assert runs[0].cmd == "cargo run --quiet -- describe-args"
