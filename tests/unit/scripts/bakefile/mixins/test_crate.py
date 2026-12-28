import pytest

from scripts.bakefile.mixins.crate import unexpected_crate_files

_ALLOWED = """\
.cargo_vcs_info.json
Cargo.lock
Cargo.toml
Cargo.toml.orig
LICENSE
README.md
src/lib.rs
src/cli/flow/pipeline.rs
"""


class TestUnexpectedCrateFiles:
    def test_allowlisted_listing_passes(self) -> None:
        assert unexpected_crate_files(_ALLOWED) == []

    @pytest.mark.parametrize(
        "leak",
        ["tests/integration.rs", "docs/site/index.mdx", "pyproject.toml", "src", "srcs/x.rs"],
    )
    def test_reports_files_outside_the_allowlist(self, leak: str) -> None:
        assert unexpected_crate_files(_ALLOWED + leak + "\n") == [leak]
