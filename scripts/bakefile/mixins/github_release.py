import json
import re
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Unpack

import typer
from bake import PLAIN_OUTPUT_ENV, Step, SteppedOptions, Steps, console
from bakelib import DIST_DOWNLOAD_DIRS, BaseLibSpace, RegistryJob, TokenPermission
from bakelib._params import CheckDeployVersionOption, RegistryOption

if TYPE_CHECKING:
    import zerv

ARTIFACTS_DIR = DIST_DOWNLOAD_DIRS["by-target"]
GITHUB_RELEASE = "github-release"


class GitHubReleaseVersion:
    needs_version: ClassVar[bool] = True
    version_format: ClassVar["zerv.OutputFormat"] = "semver"


GITHUB_RELEASE_JOB = RegistryJob(
    {"contents": TokenPermission("write", "upload the release assets")},
    publisher=GitHubReleaseVersion(),
    dist="by-target",
    env={"GH_TOKEN": "${{ github.token }}"},
)


def _version_key(tag: str) -> list[int]:
    return [int(number) for number in re.findall(r"\d+", tag)[:3]]


def _is_prerelease(tag: str) -> bool:
    return "-" in tag.partition("+")[0]


class GitHubReleaseSpace(BaseLibSpace):
    def get_publish_registries(self) -> set[str]:
        return super().get_publish_registries() | {GITHUB_RELEASE}

    def _resolve_registry(self, registry: str | None) -> str:
        # gh uploads the assets itself, so the registry has no Publisher to look up
        if registry == GITHUB_RELEASE:
            return registry
        return super()._resolve_registry(registry)

    def _deploy_version(self, registry: str, version: str | None) -> str | None:
        if registry == GITHUB_RELEASE:
            return self._determine_new_version(
                version, version_format=GitHubReleaseVersion.version_format
            )
        return super()._deploy_version(registry, version)

    def check_deploy(
        self,
        version: CheckDeployVersionOption = None,
        *,
        registry: RegistryOption = None,
        **options: Unpack[SteppedOptions],
    ) -> Steps[Step]:
        if registry != GITHUB_RELEASE:
            return super().check_deploy(version, registry=registry, **options)
        resolved = self._determine_new_version(
            version, version_format=GitHubReleaseVersion.version_format
        )
        return self._or_no_checks(self._get_check_deploy_steps(resolved, registry=registry))

    def _get_registry_jobs(self) -> dict[str, RegistryJob]:
        return {**super()._get_registry_jobs(), GITHUB_RELEASE: GITHUB_RELEASE_JOB}

    def _get_release_assets(self, artifacts_dir: Path) -> list[Path]:
        return sorted(path for path in artifacts_dir.rglob("*") if path.is_file())

    def _get_deploy_steps(
        self,
        *,
        version: str | None = None,
        registry: str | None = None,
        token: str | None = None,
        dry_run: bool = False,
        **options: object,
    ) -> Steps[Step]:
        steps = super()._get_deploy_steps(
            version=version, registry=registry, token=token, dry_run=dry_run, **options
        )
        if registry != GITHUB_RELEASE:
            return steps
        return steps.add(
            {
                "gh-release-upload": Step(
                    lambda: self._upload_release(version, dry_run=dry_run),
                    help="Upload the assets to the GitHub release v<version>, then publish it",
                )
            }
        )

    def _upload_release(self, version: str | None, *, dry_run: bool) -> None:
        tag = f"v{self._deploy_version(GITHUB_RELEASE, version)}"
        assets = [path.as_posix() for path in self._get_release_assets(Path(ARTIFACTS_DIR))]
        if not (assets or self.ctx.dry_run):
            console.error(f"No release assets for {tag} from {ARTIFACTS_DIR}/.", markup=False)
            raise typer.Exit(1)
        # --dry-run only prints the gh calls; None leaves bake's own -n in charge
        run = partial(self.ctx.run, dry_run=True if dry_run else None)
        fields = "tagName,isDraft,isLatest"
        listed = run(
            ["gh", "release", "list", "--limit", "1000", "--json", fields],
            capture_output=True,
            env=PLAIN_OUTPUT_ENV,
        )
        releases = json.loads(listed.stdout or "[]")
        release = next((release for release in releases if release["tagName"] == tag), None)
        if release is None:
            run(
                [
                    *("gh", "release", "create", tag, "--draft", "--verify-tag"),
                    *("--title", tag, "--notes", ""),
                ]
            )
        run(["gh", "release", "upload", tag, *assets, "--clobber"])
        if release is None or release["isDraft"]:
            current = next((release["tagName"] for release in releases if release["isLatest"]), tag)
            latest = not _is_prerelease(tag) and _version_key(tag) >= _version_key(current)
            run(["gh", "release", "edit", tag, "--draft=false", f"--latest={str(latest).lower()}"])
