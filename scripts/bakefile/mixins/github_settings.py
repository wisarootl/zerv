from bakelib import GitHubLabel, ZervFlowGitHubSettingsSpace


class GitHubSettingsMixin(ZervFlowGitHubSettingsSpace):
    def _get_github_labels(self) -> list[GitHubLabel]:
        return [
            *super()._get_github_labels(),
            GitHubLabel("deploy", "c5def5", "Related to deployment; no workflow reads it"),
            GitHubLabel("deploy-d", "c5def5", "Run the shared workflow tests for environment d"),
            GitHubLabel("deploy-n", "c5def5", "Run the shared workflow tests for environment n"),
        ]
