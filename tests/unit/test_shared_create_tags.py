import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the step runs on Ubuntu, and bash is WSL here"
)

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "shared-create-tags.yml"
STEP = next(
    step
    for step in yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["create-tags"]["steps"]
    if step["name"] == "create-or-move-tags-and-push"
)


class Checkout:
    def __init__(self, root: Path) -> None:
        self.origin = root / "origin.git"
        self.work = root / "work"
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(root),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.git("init", "--quiet", "--bare", str(self.origin), cwd=root)
        self.git("clone", "--quiet", str(self.origin), str(self.work), cwd=root)
        self.first = self.commit("first")
        self.second = self.commit("second")

    def git(self, *args: str, cwd: Path | None = None) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=cwd or self.work,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def commit(self, message: str) -> str:
        identity = ("-c", "user.name=test", "-c", "user.email=test@example.com")
        self.git(*identity, "commit", "--quiet", "--allow-empty", "--message", message)
        return self.git("rev-parse", "HEAD")

    def create_tags(self, tags: str, head: str) -> subprocess.CompletedProcess[str]:
        # the flags GitHub gives `shell: bash`
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", STEP["run"]],
            cwd=self.work,
            env={**self.env, "INPUTS_TAGS": tags, "HEAD_SHA": head},
            check=False,
            capture_output=True,
            text=True,
        )

    def pushed_tags(self) -> dict[str, str]:
        refs = self.git(
            "for-each-ref", "--format=%(refname:short) %(*objectname)", "refs/tags", cwd=self.origin
        )
        return dict(line.split() for line in refs.splitlines())


@pytest.fixture
def checkout(tmp_path: Path) -> Checkout:
    return Checkout(tmp_path)


def test_pushes_every_tag_at_the_head_commit_not_the_checked_out_one(checkout: Checkout) -> None:
    result = checkout.create_tags(json.dumps(["v1", "v1.2"]), checkout.first)

    assert result.returncode == 0, result.stderr
    assert checkout.pushed_tags() == {"v1": checkout.first, "v1.2": checkout.first}


def test_moves_only_the_given_tags(checkout: Checkout) -> None:
    checkout.create_tags(json.dumps(["v1", "v1.2"]), checkout.first)

    result = checkout.create_tags(json.dumps(["v1", "v1.3"]), checkout.second)

    assert result.returncode == 0, result.stderr
    assert checkout.pushed_tags() == {
        "v1": checkout.second,
        "v1.2": checkout.first,
        "v1.3": checkout.second,
    }


def test_fails_on_tags_that_are_not_json(checkout: Checkout) -> None:
    assert checkout.create_tags("v1", checkout.first).returncode != 0
    assert checkout.pushed_tags() == {}


def test_fails_when_the_remote_refuses_a_tag(checkout: Checkout) -> None:
    hook = checkout.origin / "hooks" / "update"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text('#!/bin/sh\n[ "$1" != refs/tags/v1 ]\n', encoding="utf-8")
    hook.chmod(0o755)

    assert checkout.create_tags(json.dumps(["v1", "v1.2"]), checkout.first).returncode != 0
    assert checkout.pushed_tags() == {}


def test_tags_the_pull_request_head_or_the_pushed_commit() -> None:
    assert STEP["env"] == {
        "INPUTS_TAGS": "${{ inputs.tags }}",
        "HEAD_SHA": "${{ github.event.pull_request.head.sha || github.sha }}",
    }
