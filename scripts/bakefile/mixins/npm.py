import json
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

import typer
from bake import Step, Steps, command, console
from bakelib import BunSpace, NodeLibSpace
from bakelib.spaces.node import Rehearsal
from bakelib.utils.dry_run import remove_tree

from scripts.bakefile.mixins.github_release import ARTIFACTS_DIR
from scripts.bakefile.mixins.wheel import DIST, extract_built_binary, extract_release_binaries

JS_LCOV = "coverage/lcov.info"
MAIN_PACKAGE = "zerv-version"
NPM_WORK = Path("target") / "npm"
PARTIAL_UPLOADS = 3

JS_PLATFORMS_SNIPPET = """
const p = await import("./dist/platforms.js")
const asset = (t) => `zerv-${t.rustTarget}${t.os === "win32" ? ".exe" : ""}`
const host = p.platformTarget(process.platform, process.arch, p.hostLibc())
if (!host) throw new Error(`no platform package for ${process.platform}-${process.arch}`)
console.log(JSON.stringify({
    ...host,
    asset: asset(host),
}))
"""

PLATFORM_NAMES_SNIPPET = """
const { PLATFORM_TARGETS } = await import("./src/platforms.ts")
console.log(JSON.stringify(PLATFORM_TARGETS.map((t) => t.packageName)))
"""


def _normalize_lcov(lcov: Path, package: Path) -> None:
    # node writes paths relative to the package; Codecov needs them relative to the repo root
    lines: list[str] = []
    shebang = dropped = False
    for line in lcov.read_text().splitlines():
        if line.startswith("SF:"):
            source = package / line[3:]
            shebang = source.read_text().startswith("#!")
            dropped = False
            line = f"SF:{source.as_posix()}"
        elif shebang and line == "DA:1,0":
            # V8 reports a shebang line as unexecuted code
            dropped = True
            continue
        elif dropped and line.startswith("LF:"):
            line = f"LF:{int(line[3:]) - 1}"
        lines.append(line)
    lcov.write_text("\n".join(lines) + "\n")


def _debug_zerv_bin() -> Path:
    exe = ".exe" if sys.platform == "win32" else ""
    return (Path("target") / "debug" / f"zerv{exe}").resolve()


def _sh(path: Path) -> str:
    # bake runs string commands through sh, Git Bash's on Windows
    return shlex.quote(path.as_posix())


class NpmMixin(BunSpace, NodeLibSpace):
    def _test_js(self) -> None:
        lcov = Path(self.node_project_dir) / JS_LCOV
        lcov.parent.mkdir(parents=True, exist_ok=True)
        self._node_run("bun run test:coverage", env={"ZERV_BIN": str(_debug_zerv_bin())})
        if not self.ctx.dry_run:
            _normalize_lcov(lcov, Path(self.node_project_dir))

    @command(help="Pack zerv-version with the host platform package, install both, run the bin")
    def smoke_js(self):
        zerv_bin = _debug_zerv_bin()
        package = Path(self.node_project_dir).resolve()
        self._node_run("bun run build")
        listing = self.ctx.run(
            ["node", "--input-type=module", "-e", JS_PLATFORMS_SNIPPET],
            cwd=package,
            capture_output=True,
            stream=False,
        )
        if self.ctx.dry_run:
            return
        target = json.loads(listing.stdout)
        with tempfile.TemporaryDirectory(prefix="zerv-npm-smoke-") as tmp:
            work = Path(tmp)
            binaries, main, packages, project = (
                work / name for name in ("bins", "main", "packages", "project")
            )
            for directory in (binaries, main, project):
                directory.mkdir()
            shutil.copy2(zerv_bin, binaries / target["asset"])
            shutil.copy2(package / "package.json", main / "package.json")
            shutil.copytree(package / "dist", main / "dist")

            version = "0.0.0-smoke.1"
            self.ctx.run(
                [
                    "node",
                    str(package / "scripts" / "platform-packages.ts"),
                    "--binaries",
                    str(binaries),
                    "--out",
                    str(packages),
                    "--version",
                    version,
                    "--main-package",
                    str(main),
                    "--target",
                    target["rustTarget"],
                ]
            )
            host_dir = packages / target["packageName"].split("/")[-1]
            tarballs = work / "tarballs"
            tarballs.mkdir()
            self.ctx.run(
                f"npm pack {_sh(main)} {_sh(host_dir)} --pack-destination {_sh(tarballs)}",
                cwd=work,
            )
            packed = " ".join(_sh(path) for path in sorted(tarballs.glob("*.tgz")))
            self._install_and_run_zerv(project, packed)

    def _add_rehearsal_steps(self, steps: Steps[Step], rehearsal: Rehearsal) -> Steps[Step]:
        def publish_partial() -> None:
            # slices, since `bake -n` packs nothing and leaves no phases
            rehearsal.publish(
                "npm-publish-partial",
                [phase[:PARTIAL_UPLOADS] for phase in rehearsal.phases[:1]],
            )

        def publish_again() -> None:
            report = rehearsal.publish("npm-publish-again")
            if report.uploaded:
                console.error(
                    f"Expected every package on Verdaccio already, but uploaded "
                    f"{', '.join(report.uploaded)}.",
                    markup=False,
                )
                raise typer.Exit(1)

        steps = super()._add_rehearsal_steps(steps, rehearsal)
        steps.add(
            {
                "npm-publish-partial": Step(
                    publish_partial,
                    after="verdaccio-start",
                    help=f"Upload {PARTIAL_UPLOADS} packages of the first phase: a partial failure",
                ),
                "npm-publish-again": Step(
                    publish_again,
                    after="npm-publish",
                    help="Upload every phase again: every package must be skipped",
                ),
            }
        )
        steps.extend("npm-publish", after="npm-publish-partial")
        return steps.extend("npm-rehearse", after="npm-publish-again")

    def _npm_packages(self) -> list[list[str]]:
        result = self.ctx.run(
            ["node", "--input-type=module", "-e", PLATFORM_NAMES_SNIPPET],
            cwd=Path(self.node_project_dir).resolve(),
            capture_output=True,
            stream=False,
            echo=False,
        )
        if self.ctx.dry_run:
            return []
        return [sorted(json.loads(result.stdout)), [MAIN_PACKAGE]]

    def _npm_publish_phases(self, version: str) -> list[list[Path]]:
        work = NPM_WORK.resolve()
        # a build leg has its own wheel in dist/; the Rehearsal downloads every leg's
        every_leg = Path(ARTIFACTS_DIR).is_dir()
        if self.ctx.dry_run:
            console.echo(
                f"Would pack {MAIN_PACKAGE} and the Platform packages of the wheels in "
                f"{ARTIFACTS_DIR if every_leg else DIST}/ at {version} into "
                f"{NPM_WORK.as_posix()}/",
                highlight=False,
            )
            return []
        remove_tree(work, dry_run=False)
        bins = work / "bin"
        binaries = (
            extract_release_binaries(Path(ARTIFACTS_DIR), bins)
            if every_leg
            else extract_built_binary(bins)
        )
        package = Path(self.node_project_dir).resolve()
        self._node_run("bun run build")
        main = work / "main"
        main.mkdir(parents=True)
        shutil.copy2(package / "package.json", main / "package.json")
        shutil.copytree(package / "dist", main / "dist")
        packages = work / "packages"
        self.ctx.run(
            [
                "node",
                (package / "scripts" / "platform-packages.ts").as_posix(),
                "--binaries",
                bins.as_posix(),
                "--out",
                packages.as_posix(),
                "--version",
                version,
                "--main-package",
                main.as_posix(),
                *(arg for target in binaries for arg in ("--target", target)),
            ]
        )
        platforms = sorted(path for path in packages.iterdir() if path.is_dir())
        return [
            self._npm_pack(work / "tarballs", platforms),
            self._npm_pack(work / "tarballs", [main]),
        ]

    def _npm_pack(self, out: Path, directories: list[Path]) -> list[Path]:
        out.mkdir(parents=True, exist_ok=True)
        # through the shell: on Windows npm is a script, which only a shell starts
        result = self.ctx.run(
            f"npm pack --json --pack-destination {_sh(out)} {' '.join(map(_sh, directories))}",
            capture_output=True,
            stream=False,
        )
        return [out / packed["filename"] for packed in json.loads(result.stdout)]

    def _npm_rehearse(self, registry_url: str, version: str) -> None:
        with tempfile.TemporaryDirectory(prefix="zerv-npm-rehearse-") as tmp:
            self._install_and_run_zerv(
                Path(tmp), f"{MAIN_PACKAGE}@{version} --registry {shlex.quote(registry_url)}"
            )

    def _install_and_run_zerv(self, project: Path, install: str) -> None:
        self.ctx.run("npm init -y", cwd=project, capture_output=True)
        self.ctx.run(f"npm install --no-audit --no-fund {install}", cwd=project)
        result = self.ctx.run("npx --no-install zerv --version", cwd=project, capture_output=True)
        if self.ctx.dry_run:
            return
        if not result.stdout.startswith("zerv "):
            console.error(
                f"Unexpected `npx zerv --version` output: {result.stdout!r}", markup=False
            )
            raise typer.Exit(1)
        console.success(f"npx zerv --version: {result.stdout.strip()}")
