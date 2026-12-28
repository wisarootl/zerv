import re
from collections.abc import Iterable
from dataclasses import replace

from bakelib import ZervFlowGitHubActionsSpace
from bakelib.spaces.github_actions import (
    ZERV_CD_VERSIONING,
    ZERV_CI_VERSIONING,
    ZervFlowJob,
    ZervFlowJobs,
    ZervFlowSection,
    ZervFlowWorkflow,
)
from bakelib.spaces.github_actions.shared_ci import BUILD

SELF_REPO_USES = re.compile(
    r"""^(?P<head>\s*(?:- +)?uses: )["']?wislertt/zerv/(?P<path>[^@\s"']+)@[^\s"']+["']?"""
    r"""(?:[ \t]+#.*)?$""",
    re.MULTILINE,
)


def _call_self_repo(jobs: Iterable[ZervFlowJob]) -> tuple[ZervFlowJob, ...]:
    # zerv tests its shared workflows at the commit under test, not at a released pin
    return tuple(
        replace(job, text=SELF_REPO_USES.sub(r"\g<head>$/\g<path>", job.text)) for job in jobs
    )


class ZervFlowMixin(ZervFlowGitHubActionsSpace):
    # every pull request builds all targets once; its deploys still wait for the label
    ci_build = "always"
    zerv_flow = ZervFlowJobs(
        ci=ZervFlowWorkflow(
            versioning=_call_self_repo(ZERV_CI_VERSIONING),
            checks=ZervFlowSection(shown=True),
            deploy_without_env=ZervFlowSection(shown=True),
        ),
        cd=ZervFlowWorkflow(
            versioning=_call_self_repo(ZERV_CD_VERSIONING),
            checks=ZervFlowSection(shown=True),
            deploy_without_env=ZervFlowSection(shown=True),
        ),
        # build.yml alone: zerv keeps its own test.yml, so not ZERV_PYTHON_LIB_WORKFLOWS
        workflows={BUILD.path: BUILD.template},
    )
