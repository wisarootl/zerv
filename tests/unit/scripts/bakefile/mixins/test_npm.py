from pathlib import Path

from scripts.bakefile.mixins.npm import _normalize_lcov


def test_normalize_lcov_prefixes_paths_and_drops_shebang_line(tmp_path: Path) -> None:
    package = tmp_path / "nodejs"
    (package / "src").mkdir(parents=True)
    (package / "src" / "cli.ts").write_text("#!/usr/bin/env node\nrun()\n")
    (package / "src" / "lib.ts").write_text("export {}\n")
    lcov = tmp_path / "lcov.info"
    lcov.write_text(
        "SF:src/cli.ts\nDA:1,0\nDA:2,3\nLF:2\nLH:1\nend_of_record\n"
        "SF:src/lib.ts\nDA:1,0\nLF:1\nLH:0\nend_of_record\n"
    )

    _normalize_lcov(lcov, package)

    assert lcov.read_text() == (
        f"SF:{(package / 'src/cli.ts').as_posix()}\nDA:2,3\nLF:1\nLH:1\nend_of_record\n"
        f"SF:{(package / 'src/lib.ts').as_posix()}\nDA:1,0\nLF:1\nLH:0\nend_of_record\n"
    )
