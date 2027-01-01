from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
NOT_MANUAL = "github.event_name != 'workflow_dispatch'"
RELEASE_CANDIDATE = "needs.check-pre-release.outputs.is_valid == 'true'"
TRUSTED = "needs.check-trust.outputs.trusted == 'true'"
SEMVER = "${{ fromJson(needs.zerv-versioning.outputs.versions).semver }}"
PEP440 = "${{ fromJson(needs.zerv-versioning.outputs.versions).pep440 }}"


def _jobs(workflow: str) -> dict[str, Any]:
    text = (ROOT / ".github" / "workflows" / f"{workflow}.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["jobs"]


def _steps(job: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {step["name"]: step for step in job["steps"]}


@pytest.mark.parametrize("workflow", ["ci", "cd"])
class TestLocalNpmDeployJob:
    def test_runs_on_every_trusted_run_but_a_manual_ci_one_with_the_build_and_its_version(
        self, workflow: str
    ) -> None:
        job = _jobs(workflow)["deploy-local-npm"]

        condition = f"{NOT_MANUAL} && {TRUSTED}" if workflow == "ci" else TRUSTED
        assert job["if"] == f"${{{{ {condition} }}}}"
        assert job["needs"] == ["check-trust", "build", "zerv-versioning"]
        assert job["env"]["REGISTRY"] == "local-npm"
        assert job["env"]["VERSION"] == SEMVER

    def test_never_writes_the_repository_since_it_only_rehearses(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-local-npm"]

        assert job["permissions"] == {"contents": "read"}
        assert "GH_TOKEN" not in str(job)

    def test_deploys_the_per_target_artifacts_at_the_version(self, workflow: str) -> None:
        steps = _steps(_jobs(workflow)["deploy-local-npm"])

        assert steps["download-dist"]["with"]["path"] == "artifacts/"
        assert "merge-multiple" not in steps["download-dist"]["with"]
        assert steps["deploy"]["run"] == 'bake deploy --registry "$REGISTRY" --version "$VERSION"'


@pytest.mark.parametrize("workflow", ["ci", "cd"])
@pytest.mark.parametrize("registry", ["pypi", "crates", "npm"])
class TestUploadJob:
    def test_holds_only_the_publishing_identity_and_runs_no_project_code(
        self, workflow: str, registry: str
    ) -> None:
        job = _jobs(workflow)[f"deploy-{registry}"]

        assert job["environment"] == registry
        assert job["permissions"] == {"id-token": "write"}
        assert "checkout" not in _steps(job)
        assert "bake " not in str(job["steps"])

    def test_runs_in_ci_only_for_a_trusted_release_candidate(
        self, workflow: str, registry: str
    ) -> None:
        job = _jobs(workflow)[f"deploy-{registry}"]

        if workflow == "ci":
            assert "check-pre-release" in job["needs"]
            assert job["if"] == f"${{{{ {NOT_MANUAL} && {RELEASE_CANDIDATE} && {TRUSTED} }}}}"
        else:
            assert job["if"] == f"${{{{ {TRUSTED} }}}}"

    def test_uploads_what_the_build_packed(self, workflow: str, registry: str) -> None:
        build = _steps(_jobs("build")["build"])
        job = _jobs(workflow)[f"deploy-{registry}"]

        assert f"pre-deploy-{registry}" in build
        assert "build" in job["needs"]
        assert "deploy-local-npm" not in job["needs"]

    def test_checks_the_registry_without_the_publishing_identity(
        self, workflow: str, registry: str
    ) -> None:
        job = _jobs(workflow)[f"check-deploy-{registry}"]

        assert job["env"]["REGISTRY"] == registry
        assert job["env"]["VERSION"] == (PEP440 if registry == "pypi" else SEMVER)
        assert job["permissions"] == {"contents": "write", "pull-requests": "read"}


@pytest.mark.parametrize("workflow", ["ci", "cd"])
def test_the_crates_jobs_keep_their_longer_timeout(workflow: str) -> None:
    jobs = _jobs(workflow)

    assert jobs["deploy-crates"]["timeout-minutes"] == 20
    assert jobs["check-deploy-crates"]["timeout-minutes"] == 20


def test_cd_uploads_the_crate_only_after_the_github_release() -> None:
    assert "deploy-github-release" in _jobs("cd")["deploy-crates"]["needs"]


@pytest.mark.parametrize("workflow", ["ci", "cd"])
def test_only_a_failed_test_pypi_deploy_leaves_the_run_green(workflow: str) -> None:
    allowed = {name for name, job in _jobs(workflow).items() if job.get("continue-on-error")}

    assert allowed == {"deploy-test-pypi", "check-deploy-test-pypi"}


def test_a_manual_run_is_never_a_release_candidate() -> None:
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    check = (ROOT / ".github" / "workflows" / "shared-check-pr-label-and-branch.yml").read_text(
        encoding="utf-8"
    )

    # PyYAML reads the `on:` key as True
    assert "workflow_dispatch" in ci[True]
    # a manual run has no pull request, so it checks an empty label list
    assert ci["jobs"]["check-pre-release"]["with"]["labels"] == (
        "${{ !github.event.pull_request && '[]' || '' }}"
    )
    # and without the label is_valid is false, whatever the branch
    assert 'if [ "$HAS_LABEL" = "true" ] && [ "$IS_VALID_BRANCH" = "true" ]; then' in check
