from pathlib import Path
from typing import Any

import pytest
import yaml
from bakelib.spaces.node.npm import NPM_RETRY_LIMIT_SECONDS
from bakelib.utils import data_branch

ROOT = Path(__file__).resolve().parents[2]
NOT_MANUAL = "github.event_name != 'workflow_dispatch'"
# a fork's pull request holds no publishing identity
OWN_REPO = (
    "(!github.event.pull_request || "
    "github.event.pull_request.head.repo.full_name == github.repository)"
)
# measured in CI
NPM_SETUP_AND_UPLOAD_SECONDS = 2 * 60
RELEASE_CANDIDATE = "needs.check-pre-release.outputs.is_valid == 'true'"


def _jobs(workflow: str) -> dict[str, Any]:
    text = (ROOT / ".github" / "workflows" / f"{workflow}.yml").read_text(encoding="utf-8")
    return yaml.safe_load(text)["jobs"]


@pytest.mark.parametrize("workflow", ["ci", "cd"])
class TestLocalNpmDeployJob:
    def test_runs_on_every_run_but_a_manual_ci_one_with_the_build_and_its_version(
        self, workflow: str
    ) -> None:
        job = _jobs(workflow)["deploy-local-npm"]

        if workflow == "ci":
            assert job["if"] == f"${{{{ {NOT_MANUAL} && {OWN_REPO} }}}}"
        else:
            assert job["if"] == f"${{{{ {OWN_REPO} }}}}"
        assert job["needs"] == ["build", "zerv-versioning"]
        assert job["env"]["REGISTRY"] == "local-npm"
        assert (
            job["env"]["VERSION"]
            == "${{ fromJson(needs.zerv-versioning.outputs.versions).semver }}"
        )

    def test_never_writes_the_repository_since_it_only_rehearses(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-local-npm"]

        assert job["permissions"] == {"contents": "read"}
        assert "GH_TOKEN" not in str(job)

    def test_deploys_the_per_target_artifacts_at_the_version(self, workflow: str) -> None:
        steps = {step["name"]: step for step in _jobs(workflow)["deploy-local-npm"]["steps"]}

        assert "merge-multiple" not in steps["download-dist"]["with"]
        assert steps["deploy"]["run"] == 'bake deploy --registry "$REGISTRY" --version "$VERSION"'


@pytest.mark.parametrize("workflow", ["ci", "cd"])
class TestNpmDeployJob:
    def test_calls_the_shared_npm_upload_at_the_semver_version(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-npm"]

        assert job["uses"].endswith("/.github/workflows/deploy-npm.yml")
        assert job["with"]["version"] == (
            "${{ fromJson(needs.zerv-versioning.outputs.versions).semver }}"
        )

    def test_does_not_wait_for_the_rehearsal(self, workflow: str) -> None:
        needs = _jobs(workflow)["deploy-npm"]["needs"]

        assert "build" in needs
        assert "deploy-local-npm" not in needs

    def test_grants_only_trusted_publishing_and_deploy_events(self, workflow: str) -> None:
        assert _jobs(workflow)["deploy-npm"]["permissions"] == {
            "contents": "write",
            "id-token": "write",
            "pull-requests": "read",
        }

    def test_runs_in_ci_only_for_a_release_candidate(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-npm"]

        if workflow == "ci":
            assert "check-pre-release" in job["needs"]
            assert job["if"] == f"${{{{ {NOT_MANUAL} && {RELEASE_CANDIDATE} && {OWN_REPO} }}}}"
        else:
            assert job["if"] == f"${{{{ {OWN_REPO} }}}}"


@pytest.mark.parametrize("workflow", ["ci", "cd"])
class TestPypiDeployJob:
    def test_uploads_at_the_pep440_version(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-pypi"]

        assert job["env"]["REGISTRY"] == "pypi"
        assert job["env"]["VERSION"] == (
            "${{ fromJson(needs.zerv-versioning.outputs.versions).pep440 }}"
        )

    def test_grants_only_trusted_publishing_and_deploy_events(self, workflow: str) -> None:
        assert _jobs(workflow)["deploy-pypi"]["permissions"] == {
            "contents": "write",
            "id-token": "write",
            "pull-requests": "read",
        }

    def test_runs_in_ci_only_for_a_release_candidate(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-pypi"]

        if workflow == "ci":
            assert "check-pre-release" in job["needs"]
            assert job["if"] == f"${{{{ {NOT_MANUAL} && {RELEASE_CANDIDATE} && {OWN_REPO} }}}}"
        else:
            assert job["if"] == f"${{{{ {OWN_REPO} }}}}"


@pytest.mark.parametrize("workflow", ["ci", "cd"])
def test_only_a_failed_test_pypi_upload_leaves_the_run_green(workflow: str) -> None:
    allowed = {name for name, job in _jobs(workflow).items() if job.get("continue-on-error")}

    assert allowed == {"deploy-test-pypi"}


SEMVER = "${{ fromJson(needs.zerv-versioning.outputs.versions).semver }}"


@pytest.mark.parametrize("workflow", ["ci", "cd"])
class TestCratesDeployJob:
    def test_uploads_for_real_at_the_semver_version(self, workflow: str) -> None:
        assert _jobs(workflow)["deploy-crates"]["with"] == {"version": SEMVER}

    def test_grants_only_trusted_publishing_and_deploy_events(self, workflow: str) -> None:
        assert _jobs(workflow)["deploy-crates"]["permissions"] == {
            "contents": "write",
            "id-token": "write",
            "pull-requests": "read",
        }

    def test_runs_in_ci_only_for_a_release_candidate(self, workflow: str) -> None:
        job = _jobs(workflow)["deploy-crates"]

        if workflow == "ci":
            assert "check-pre-release" in job["needs"]
            assert job["if"] == f"${{{{ {NOT_MANUAL} && {RELEASE_CANDIDATE} && {OWN_REPO} }}}}"
        else:
            assert job["if"] == f"${{{{ {OWN_REPO} }}}}"


class TestCratesDryRunJob:
    def test_runs_unless_the_pull_request_is_a_release_candidate(self) -> None:
        job = _jobs("ci")["deploy-crates-dry-run"]

        assert "check-pre-release" in job["needs"]
        assert job["if"] == "${{ needs.check-pre-release.outputs.is_valid != 'true' }}"

    def test_never_uploads(self) -> None:
        job = _jobs("ci")["deploy-crates-dry-run"]

        assert job["uses"] == _jobs("ci")["deploy-crates"]["uses"]
        assert job["with"] == {"version": SEMVER, "dry_run": True}

    def test_never_writes_the_repository_since_ordinary_pull_requests_run_it(self) -> None:
        assert _jobs("ci")["deploy-crates-dry-run"]["permissions"] == {"contents": "read"}

    def test_a_manual_run_is_never_a_release_candidate(self) -> None:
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


class TestSharedNpmUpload:
    def test_deploys_the_per_target_artifacts_to_npm_at_the_version(self) -> None:
        job = _jobs("deploy-npm")["deploy-npm"]
        steps = {step["name"]: step for step in job["steps"]}

        assert job["env"]["REGISTRY"] == "npm"
        assert job["env"]["VERSION"] == "${{ inputs.version }}"
        assert "merge-multiple" not in steps["download-dist"]["with"]
        assert steps["deploy"]["run"].startswith(
            'bake deploy --registry "$REGISTRY" --version "$VERSION"'
        )

    def test_outlasts_the_longest_wait_for_npm(self) -> None:
        recording = data_branch.RETRY_SECONDS
        longest = NPM_RETRY_LIMIT_SECONDS + recording + NPM_SETUP_AND_UPLOAD_SECONDS

        assert _jobs("deploy-npm")["deploy-npm"]["timeout-minutes"] * 60 > longest
