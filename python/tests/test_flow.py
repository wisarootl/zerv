from __future__ import annotations

import pytest
from zerv import ZervError, flow

from tests.utils import REPO_ROOT, git_repo_without_tags


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"clean": True},
        {"post_mode": "tag"},
        *(
            pytest.param(kwargs, marks=pytest.mark.slow)
            for kwargs in (
                # Input options
                {"repo_path": str(REPO_ROOT)},
                {"source": "git"},
                {"verbose": True},
                {"input_format": "semver"},
                # Output options
                {"output_format": "semver"},
                {"output_template": "{version}"},
                {"output_prefix": "v"},
                # Pre-release options
                {"pre_release_label": "alpha"},
                {"pre_release_num": 1},
                # VCS override options
                # branch_rules needs JSON array - skip
                {"tag_version": "v1.0.0"},
                {"distance": 5},
                {"dirty": True},
                {"no_dirty": True},
                # bumped_* need context
                {"tag_version": "v1.0.0", "bumped_branch": "main"},
                {"tag_version": "v1.0.0", "bumped_commit_hash": "abc123"},
                {"tag_version": "v1.0.0", "bumped_timestamp": 1234567890},
                # Version component overrides
                {"major": 1},
                {"minor": 1},
                {"patch": 1},
                {"epoch": 1},
                {"post": 1},
                {"hash_branch_len": 7},
                # Schema options
                {"schema": "standard"},
            )
        ),
    ],
)
def test_flow_all_args(kwargs):
    result = flow(**kwargs)
    assert result


def test_flow_output_prefix_starting_with_dash():
    assert flow(source="none", tag_version="1.0.0", output_prefix="-x") == "-x1.0.0"


def test_flow_fallback_tag_version_on_untagged_repo(tmp_path):
    repo = git_repo_without_tags(tmp_path)
    assert flow(source="git", repo_path=repo, fallback_tag_version="0.0.0").startswith("0.0.1-")


def test_flow_without_fallback_tag_version_on_untagged_repo(tmp_path):
    repo = git_repo_without_tags(tmp_path)
    with pytest.raises(ZervError) as exc_info:
        flow(source="git", repo_path=repo)
    assert exc_info.value.kind == "NoTagsFound"
