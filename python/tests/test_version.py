from __future__ import annotations

import pytest
from zerv import version

from tests.utils import REPO_ROOT


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"clean": True},
        {"tag_version": "v1.0.0", "bumped_branch": "main"},
        *(
            pytest.param(kwargs, marks=pytest.mark.slow)
            for kwargs in (
                # Input options
                {"source": "git"},
                {"input_format": "semver"},
                {"repo_path": str(REPO_ROOT)},
                # Output options
                {"output_format": "semver"},
                {"output_template": "{version}"},
                {"output_prefix": "v"},
                # Schema options
                {"schema": "standard"},
                # VCS override options
                {"tag_version": "v1.0.0"},
                {"distance": 5},
                {"dirty": True},
                {"no_dirty": True},
                # bumped_* need context
                {"tag_version": "v1.0.0", "bumped_commit_hash": "abc123"},
                {"tag_version": "v1.0.0", "bumped_timestamp": 1234567890},
                # Version component override options
                {"major": 1},
                {"minor": 1},
                {"patch": 1},
                {"epoch": 1},
                {"post": 1},
                # Version-specific override options
                {"dev": 1},
                {"pre_release_label": "alpha"},
                {"pre_release_num": 1},
                # Schema component override options (need index=value format)
                {"core": "0=1"},
                {"extra_core": "0=0"},
                # build override requires stdin with actual content - skip
                # Field-based bump options
                {"bump_major": 1},
                {"bump_minor": 1},
                {"bump_patch": 1},
                {"bump_post": 1},
                {"bump_dev": 1},
                {"bump_pre_release_num": 1},
                {"bump_epoch": 1},
                # bump_pre_release_label uses label name directly
                {"bump_pre_release_label": "beta"},
                # Context control options
                {"bump_context": True},
                {"no_bump_context": True},
            )
        ),
    ],
)
def test_version_all_args(kwargs):
    result = version(**kwargs)
    assert result


DOC_ZERV_INPUT = """(
    schema: (
        core: [var(Major), var(Minor), var(Patch)],
        extra_core: [],
        build: [],
        precedence_order: [Major, Minor, Patch],
    ),
    vars: (
        major: Some(1),
        minor: Some(2),
        patch: Some(3),
        epoch: None,
        pre_release: None,
        post: None,
        dev: None,
        distance: None,
        dirty: None,
        bumped_branch: None,
        bumped_commit_hash: None,
        bumped_timestamp: None,
        last_branch: None,
        last_commit_hash: None,
        last_timestamp: None,
        last_tag_version: None,
        custom: (),
    ),
)"""


def test_version_documentation_examples():
    result = version(source="stdin", stdin=DOC_ZERV_INPUT, output_format="semver")
    assert result == "1.2.3"


def test_version_repeated_flag_list():
    assert version(source="none", tag_version="1.2.3", core=["0=7", "1=8"]) == "7.8.3"


def test_version_output_prefix_starting_with_dash():
    assert version(source="none", tag_version="1.2.3", output_prefix="-x") == "-x1.2.3"
