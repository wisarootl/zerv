from bakelib import (
    BaseFactory,
    BaseLibSpace,
    BunSpace,
    LocalMarkdownTrackerFactory,
    MintlifySpace,
    PreCommitSpace,
    PythonSpace,
    RenovateSpace,
    RootDeployEventsSpace,
    RustSpace,
    SecurityGitHubActionsSpace,
    UnitDeployEventsSpace,
    ZervFlowFactory,
)

from scripts.bakefile.mixins import (
    CodegenMixin,
    CrateMixin,
    GitHubSettingsMixin,
    NpmMixin,
    RootPythonLintMixin,
    WheelMixin,
    ZervFlowMixin,
    ZervTestMixin,
)


class MyBakebook(
    WheelMixin,
    ZervTestMixin,
    CodegenMixin,
    ZervFlowMixin,
    CrateMixin,
    RootPythonLintMixin,
    RustSpace,
    PythonSpace,
    NpmMixin,
    BunSpace,
    ZervFlowFactory,
    GitHubSettingsMixin,
    SecurityGitHubActionsSpace,
    RenovateSpace,
    RootDeployEventsSpace,
    UnitDeployEventsSpace,
    MintlifySpace,
    PreCommitSpace,
    LocalMarkdownTrackerFactory,
    BaseFactory,
    BaseLibSpace,
):
    bake_manage_content = True
    rust_project_dir = "rust"
    python_project_dir = "python"
    node_project_dir = "nodejs"


bakebook = MyBakebook()
