import typer
from bake import console
from bakelib import RustSpace
from bakelib.spaces.base import LintStep, LintSteps

# what crates.io gets: rust/Cargo.toml's `include` plus the files cargo itself adds
CRATE_FILES = frozenset(
    {".cargo_vcs_info.json", "Cargo.lock", "Cargo.toml", "Cargo.toml.orig", "LICENSE", "README.md"}
)
CRATE_DIRS = ("src/",)


def unexpected_crate_files(listing: str) -> list[str]:
    return [
        name
        for name in (line.strip() for line in listing.splitlines())
        if name and name not in CRATE_FILES and not name.startswith(CRATE_DIRS)
    ]


class CrateMixin(RustSpace):
    def _check_crate_files(self) -> None:
        listing = self._rust_run(
            "cargo package --list --allow-dirty --quiet", capture_output=True, stream=False
        )
        if self.ctx.dry_run:
            return
        if leaks := unexpected_crate_files(listing.stdout or ""):
            console.error(
                f"{self._cargo_toml()} `include` lets files outside the crate allowlist into the "
                f"package: {', '.join(leaks)}"
            )
            raise typer.Exit(1)

    def _get_lint_steps(self, **options: object) -> LintSteps:
        return (
            super()
            ._get_lint_steps(**options)
            .add(
                {
                    "crate-files": LintStep(
                        self._check_crate_files, at="check", tier="fast", parallel=True
                    )
                }
            )
        )
