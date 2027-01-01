import os
import re
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Annotated, Any, Unpack

import typer
from bake import Context, Step, SteppedOptions, Steps, console, stepped_command
from bakelib import (
    BuildTarget,
    BunSpace,
    DeployJob,
    PythonLibSpace,
    PythonSpace,
    RustLibSpace,
    RustSpace,
)
from bakelib._params import (
    BdVersionOption,
    BuildTargetOption,
    BuildVersionOption,
    CheckDeployVersionOption,
    DeployVersionOption,
    PublishTokenOption,
    RegistryDryRunOption,
)
from bakelib.spaces.base import RegistryJob
from bakelib.spaces.lib.registry import check_registry_has_version
from bakelib.spaces.python.pypi import PyPIPublisher
from bakelib.utils.dry_run import remove_tree

from scripts.bakefile.mixins.github_release import GitHubReleaseSpace

DIST = "dist"
# the build job uploads each leg's dist/ as an artifact named dist-<target>
ARTIFACT_PREFIX = "dist-"
RELEASE_BIN = Path("bin")
SDIST_TARGET = "x86_64-unknown-linux-gnu"
BUILD_TARGETS = [
    BuildTarget("ubuntu-24.04", "x86_64-unknown-linux-gnu"),
    BuildTarget("ubuntu-24.04", "aarch64-unknown-linux-gnu"),
    BuildTarget("ubuntu-24.04", "x86_64-unknown-linux-musl"),
    BuildTarget("ubuntu-24.04", "aarch64-unknown-linux-musl"),
    BuildTarget("macos-latest", "aarch64-apple-darwin"),
    BuildTarget("macos-latest", "x86_64-apple-darwin"),
    BuildTarget("windows-latest", "x86_64-pc-windows-msvc"),
    BuildTarget("windows-latest", "aarch64-pc-windows-msvc"),
]
# the start and end of each target's wheel platform tag
WHEEL_PLATFORMS = {
    "x86_64-unknown-linux-gnu": ("manylinux", "x86_64"),
    "aarch64-unknown-linux-gnu": ("manylinux", "aarch64"),
    "x86_64-unknown-linux-musl": ("musllinux", "x86_64"),
    "aarch64-unknown-linux-musl": ("musllinux", "aarch64"),
    "aarch64-apple-darwin": ("macosx", "arm64"),
    "x86_64-apple-darwin": ("macosx", "x86_64"),
    "x86_64-pc-windows-msvc": ("win", "amd64"),
    "aarch64-pc-windows-msvc": ("win", "arm64"),
}
CRATES_TIMEOUT_MINUTES = 20

RegistryOption = Annotated[
    str | None,
    typer.Option(
        help=(
            "Registry to upload to: test-pypi (default), pypi, crates, github-release, "
            "local-npm or npm"
        )
    ),
]


def _dist_from(project_dir: str) -> str:
    # maturin runs in the package folder, but the wheels and sdist land in the root's dist/
    return f"{Path(os.path.relpath(DIST, project_dir)).as_posix()}/"


def _is_linux(target: str | None) -> bool:
    return target is not None and "-linux-" in target


def _wheel_build_command(
    target: str | None, project_dir: str = "."
) -> tuple[str, dict[str, str] | None]:
    cmd = f"uv run --no-sync maturin build --release --strip --out {_dist_from(project_dir)}"
    env: dict[str, str] | None = None

    if target:
        cmd += f" --target {target}"

    if target and _is_linux(target):
        compatibility = "musllinux_1_2" if target.endswith("-musl") else "manylinux_2_17"
        cmd += f" --zig --compatibility {compatibility}"
        # zig comes from the venv's python-zig (maturin[zig]); a system maturin would not see it
        venv_bin = Path(".venv/bin").resolve()
        env = {"PATH": f"{venv_bin}{os.pathsep}{os.environ['PATH']}"}

    return cmd, env


def _build_wheel(ctx: Context, target: str | None, project_dir: str) -> None:
    cmd, env = _wheel_build_command(target, project_dir)
    ctx.run(cmd, env=env, cwd=project_dir)


def _read_wheel_binary(dist: Path = Path(DIST)) -> tuple[Path, str, bytes]:
    wheels = list(dist.glob("*.whl"))
    if len(wheels) != 1:
        console.error(f"Expected exactly one wheel in {dist}/, found: {[w.name for w in wheels]}")
        raise typer.Exit(1)

    with zipfile.ZipFile(wheels[0]) as zf:
        # bindings = "bin" places the binary in <pkg>.data/scripts/ (find_bin)
        bins = [
            name
            for name in zf.namelist()
            if name.endswith((".data/scripts/zerv", ".data/scripts/zerv.exe"))
        ]
        if len(bins) != 1:
            console.error(f"Expected one bundled binary in {wheels[0].name}, found: {bins}")
            raise typer.Exit(1)
        return wheels[0], Path(bins[0]).name, zf.read(bins[0])


def _wheel_target(wheel: Path) -> str:
    platform = wheel.stem.rsplit("-", 1)[-1]
    targets = [
        target
        for target, (system, arch) in WHEEL_PLATFORMS.items()
        if platform.startswith(system) and platform.endswith(arch)
    ]
    if len(targets) != 1:
        console.error(f"{wheel.name} is for none of the build targets {sorted(WHEEL_PLATFORMS)}")
        raise typer.Exit(1)
    return targets[0]


def _extract_binary(dist: Path, out: Path, target: str | None = None) -> tuple[str, Path]:
    wheel, name, binary = _read_wheel_binary(dist)
    target = target or _wheel_target(wheel)
    out.mkdir(parents=True, exist_ok=True)
    binary_path = out / f"zerv-{target}{Path(name).suffix}"
    binary_path.write_bytes(binary)
    binary_path.chmod(0o755)
    console.success(f"Extracted {binary_path} from {wheel.name}")
    return target, binary_path


def extract_built_binary(out: Path) -> dict[str, Path]:
    return dict([_extract_binary(Path(DIST), out)])


def extract_release_binaries(artifacts: Path, out: Path) -> dict[str, Path]:
    expected = {leg.target for leg in BUILD_TARGETS if leg.target}
    found = {
        path.name.removeprefix(ARTIFACT_PREFIX): path
        for path in artifacts.glob(f"{ARTIFACT_PREFIX}*")
        if path.is_dir()
    }
    if found.keys() != expected:
        console.error(f"Expected build artifacts for {sorted(expected)}, found: {sorted(found)}")
        raise typer.Exit(1)

    return dict(_extract_binary(dist, out, target) for target, dist in sorted(found.items()))


def _check_wheel_glibc(target: str | None) -> None:
    """maturin tags the wheel from --compatibility, not the binary's symbols; enforce the claim."""
    wheel, _, binary = _read_wheel_binary()

    text = binary.decode("ascii", errors="ignore")
    versions = {
        tuple(int(part) for part in match.split("."))
        for match in re.findall(r"GLIBC_(\d+(?:\.\d+)*)", text)
    }

    if target and target.endswith("-musl"):
        if versions:
            console.error(
                f"musl wheel {wheel.name} must be static but references glibc: {sorted(versions)}"
            )
            raise typer.Exit(1)
        console.success(f"{wheel.name}: static, no glibc references")
    else:
        highest = max(versions, default=(0,))
        if highest > (2, 17):
            console.error(
                f"{wheel.name} claims manylinux_2_17 but binary requires "
                f"glibc {'.'.join(map(str, highest))}"
            )
            raise typer.Exit(1)
        console.success(
            f"{wheel.name}: max glibc reference "
            f"{'.'.join(map(str, highest)) if versions else 'none'}"
        )


class WheelMixin(RustLibSpace, PythonLibSpace, GitHubReleaseSpace):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        # registered after the method commands so it keeps its place at the end of `bake --help`
        self.command()(self.uvx_install_zerv_test)

    def uvx_install_zerv_test(self):
        self.ctx.run(
            "uv tool install zerv-version "
            "--index-url https://test.pypi.org/simple/ "
            "--extra-index-url https://pypi.org/simple "
            "--prerelease allow "
            "--reinstall "
            "--index-strategy unsafe-best-match"
        )

    def _default_registry(self) -> str:
        return "test-pypi"

    def _get_build_targets(self) -> list[BuildTarget]:
        return BUILD_TARGETS

    def _get_deploy_jobs(self) -> list[DeployJob]:
        return [
            # TestPyPI is not reliable enough to fail a run
            DeployJob("cd", "test-pypi", allow_fail=True),
            DeployJob("cd", "pypi"),
            DeployJob("cd", "github-release"),
            # cargo-binstall fetches the release binaries of the crate's version
            DeployJob("cd", "crates", after=("github-release",)),
            DeployJob("cd", "local-npm"),
            DeployJob("cd", "npm"),
            DeployJob("ci", "test-pypi", allow_fail=True, when="pre-release-label"),
            # real registries keep every version, so only a tagged release candidate publishes
            DeployJob("ci", "pypi", when="release-candidate"),
            DeployJob("ci", "crates", when="release-candidate"),
            DeployJob("ci", "local-npm"),
            DeployJob("ci", "npm", when="release-candidate"),
        ]

    def _get_registry_jobs(self) -> dict[str, RegistryJob]:
        jobs = super()._get_registry_jobs()
        crates = replace(jobs["crates"], timeout_minutes=CRATES_TIMEOUT_MINUTES)
        return {**jobs, "crates": crates}

    def _get_release_assets(self, artifacts_dir: Path) -> list[Path]:
        if self.ctx.dry_run:
            console.echo(
                f"Would extract zerv-<target>[.exe] from the wheels in {artifacts_dir}/ into "
                f"{RELEASE_BIN}/"
            )
            return []
        return list(extract_release_binaries(artifacts_dir, RELEASE_BIN).values())

    def _get_version(self) -> str:
        return self._get_consistent_version((RustSpace, PythonSpace, BunSpace))

    # BunSpace's plain package.json `build` sits between the deployable one and this in the MRO
    @stepped_command(help="Build the wheel (and on one leg the sdist) into dist/", fail_fast=True)
    def build(
        self,
        version: BuildVersionOption = None,
        target: BuildTargetOption = None,
        **_: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        return self._get_build_steps(self._determine_new_version(version), target=target)

    def _get_build_steps(
        self, version: str, *, target: str | None = None, **options: object
    ) -> Steps[Step]:
        steps = super()._get_build_steps(version, target=target, **options).remove("uv-build")
        project_dir = self.python_project_dir
        steps.add(
            {
                "clean-data": Step(
                    self._remove_data_dirs,
                    help="Remove the <pkg>.data folders maturin develop leaves in the package",
                ),
                "maturin-build": Step(
                    lambda: _build_wheel(self.ctx, target, project_dir),
                    help=f"Build the wheel into {DIST}/",
                ),
            }
        )
        # one leg ships the sdist so platforms without a wheel have a fallback
        if target in (None, SDIST_TARGET):
            steps.add(
                {
                    "sdist": Step(
                        lambda: self.ctx.run(
                            f"uv run --no-sync maturin sdist --out {_dist_from(project_dir)}",
                            cwd=project_dir,
                        ),
                        help=f"Build the sdist into {DIST}/",
                    )
                }
            )
        if _is_linux(target):
            steps.add(
                {
                    "libc-check": Step(
                        lambda: self._check_built_wheel(target),
                        help="Check the wheel's binary against the libc its tag claims",
                    )
                }
            )
        return steps

    def _check_built_wheel(self, target: str | None) -> None:
        # a dry run's build only printed, so dist/ holds no wheel
        if not self.ctx.dry_run:
            _check_wheel_glibc(target)

    def _remove_data_dirs(self) -> None:
        for path in Path(self.python_project_dir, "src").glob("*.data"):
            if path.is_dir():
                remove_tree(path, dry_run=self.ctx.dry_run)

    def deploy(
        self,
        version: DeployVersionOption = None,
        *,
        registry: RegistryOption = None,
        token: PublishTokenOption = None,
        dry_run: RegistryDryRunOption = False,
        **options: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        registry = self._resolve_registry(registry)
        if dry_run:
            # a dry run passes like a real upload, so the report says which one ran
            self.ctx.summary.info(f"Dry run: nothing uploaded to {registry}")
        return PythonLibSpace.deploy(
            self, version, registry=registry, token=token, dry_run=dry_run, **options
        )

    def bd(
        self,
        version: BdVersionOption = None,
        *,
        registry: RegistryOption = None,
        token: PublishTokenOption = None,
        dry_run: RegistryDryRunOption = False,
        **options: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        return PythonLibSpace.bd(
            self, version, registry=registry, token=token, dry_run=dry_run, **options
        )

    def publish(
        self,
        version: BdVersionOption = None,
        *,
        registry: RegistryOption = None,
        token: PublishTokenOption = None,
        dry_run: RegistryDryRunOption = False,
        **options: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        return PythonLibSpace.publish(
            self, version, registry=registry, token=token, dry_run=dry_run, **options
        )

    def check_deploy(
        self,
        version: CheckDeployVersionOption = None,
        *,
        registry: RegistryOption = None,
        **options: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        return GitHubReleaseSpace.check_deploy(self, version, registry=registry, **options)

    def _get_check_deploy_steps(
        self, version: str, *, registry: str | None = None, **options: object
    ) -> Steps[Step]:
        steps = super()._get_check_deploy_steps(version, registry=registry, **options)
        if registry not in PyPIPublisher.valid_registries:
            return steps
        # the crate is `zerv` and the wheel `zerv-version`: RustSpace's name comes first in the MRO
        return steps.replace(
            "registry-has-version",
            run=lambda: check_registry_has_version(
                self.ctx, registry, self._python_package_name(), version, Path(DIST)
            ),
        )

    def _python_package_name(self) -> str:
        return self._get_package_name_from_pyproject_toml()
