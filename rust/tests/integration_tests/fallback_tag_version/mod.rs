//! `--fallback-tag-version`: count from a given base version when git finds no tag.
//! Every test drives a real (Docker-gated) git fixture and early-returns when
//! [`should_run_docker_tests`] is false.

use rstest::rstest;
use zerv::test_utils::{
    GitRepoFixture,
    should_run_docker_tests,
};

use crate::util::TestCommand;

const DISTANCE_TEMPLATE: &str = "{{major}}.{{minor}}.{{patch}}+{{distance}}";

mod untagged {
    use super::*;

    #[test]
    fn version_counts_all_commits_from_fallback() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                "version",
                "--fallback-tag-version",
                "0.0.0",
                "--output-template",
                DISTANCE_TEMPLATE,
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "0.0.0+3");
    }

    #[test]
    fn flow_counts_all_commits_from_fallback() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                "flow",
                "--fallback-tag-version",
                "1.0.0",
                "--schema",
                "standard-base-prerelease-post",
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "1.0.1-alpha.14467.post.3");
    }

    #[rstest]
    #[case::version("version")]
    #[case::flow("flow")]
    fn without_option_still_fails_with_no_tags_found(#[case] command: &str) {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .arg(command)
            .assert_failure();
        assert!(
            out.stderr()
                .contains("error: No version tags are reachable from HEAD"),
            "got: {}",
            out.stderr()
        );
        assert!(
            !out.stderr().contains("shallow"),
            "a full clone must not mention shallowness, got: {}",
            out.stderr()
        );
    }

    #[test]
    fn tag_version_seeds_untagged_repo_with_commit_distance() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                "version",
                "--tag-version",
                "v0.1.0",
                "--output-template",
                DISTANCE_TEMPLATE,
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "0.1.0+3");
    }

    #[test]
    fn distance_and_dirty_overrides_apply_on_top() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                "version",
                "--fallback-tag-version",
                "0.0.0",
                "--distance",
                "7",
                "--dirty",
                "--output-template",
                "{{major}}.{{minor}}.{{patch}}+{{distance}}.{{dirty}}",
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "0.0.0+7.true");
    }
}

mod precedence {
    use super::*;

    #[rstest]
    #[case::version("version")]
    #[case::flow("flow")]
    fn real_tag_beats_fallback(#[case] command: &str) {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::tagged("v1.2.3").expect("Failed to create tagged fixture");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                command,
                "--fallback-tag-version",
                "0.0.0",
                "--output-template",
                DISTANCE_TEMPLATE,
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "1.2.3+0");
    }

    #[rstest]
    #[case::version("version")]
    #[case::flow("flow")]
    fn conflicts_with_tag_version_on_command_line(#[case] command: &str) {
        let stderr = TestCommand::run_expect_fail(&format!(
            "{command} --source none --tag-version 1.0.0 --fallback-tag-version 0.0.0"
        ));
        assert!(
            stderr.contains("cannot be used with")
                && stderr.contains("'--fallback-tag-version <VERSION>'"),
            "expected a clap conflict, got: {stderr}"
        );
    }
}

mod bakefile_equivalence {
    use super::*;

    const BAKEFILE_SCHEMA: &str = "standard-base-prerelease-post-dev";

    /// bakefile's current fallback: `flow --source none --tag-version 0.0.0` fed git facts by hand.
    fn bakefile_fallback(repo: &GitRepoFixture, dirty: bool) -> String {
        let git = |args: &[&str]| {
            repo.git_impl
                .execute_git(&repo.test_dir, args)
                .unwrap_or_else(|e| panic!("git {args:?} failed: {e}"))
                .trim()
                .to_string()
        };
        let distance = git(&["rev-list", "--count", "HEAD"]);
        let branch = git(&["branch", "--show-current"]);
        let hash = git(&["rev-parse", "HEAD"]);
        let dirty_flag = if dirty { "--dirty" } else { "--no-dirty" };
        TestCommand::new()
            .current_dir(repo.path())
            .args([
                "flow",
                "--source",
                "none",
                "--schema",
                BAKEFILE_SCHEMA,
                "--tag-version",
                "0.0.0",
                "--distance",
                &distance,
                "--bumped-branch",
                &branch,
                "--bumped-commit-hash",
                &hash,
                dirty_flag,
            ])
            .assert_success()
            .stdout()
            .trim()
            .to_string()
    }

    fn zerv_fallback(repo: &GitRepoFixture) -> String {
        TestCommand::new()
            .current_dir(repo.path())
            .args([
                "flow",
                "--schema",
                BAKEFILE_SCHEMA,
                "--fallback-tag-version",
                "0.0.0",
            ])
            .assert_success()
            .stdout()
            .trim()
            .to_string()
    }

    #[rstest]
    #[case::main_clean("main", false)]
    #[case::main_dirty("main", true)]
    #[case::feature_clean("feature/login", false)]
    #[case::feature_dirty("feature/login", true)]
    fn matches_bakefile_fallback(#[case] branch: &str, #[case] dirty: bool) {
        if !should_run_docker_tests() {
            return;
        }
        let mut repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        if branch != "main" {
            repo = repo
                .with_branch(branch)
                .with_checkout(branch)
                .commit("on branch");
        }
        if dirty {
            repo = repo.with_dirty();
        }
        let (ours, bakefile) = (zerv_fallback(&repo), bakefile_fallback(&repo, dirty));
        if dirty {
            assert_eq!(
                without_dev_timestamp(&ours),
                without_dev_timestamp(&bakefile),
                "dirty builds may differ only in the run-time dev timestamp"
            );
        } else {
            assert_eq!(ours, bakefile);
        }
    }

    /// Dirty builds stamp `dev` with the time of the run, so two runs differ in it.
    fn without_dev_timestamp(version: &str) -> String {
        let (head, tail) = version
            .split_once(".dev.")
            .unwrap_or_else(|| panic!("dirty version should carry a dev timestamp: {version}"));
        let rest = tail.trim_start_matches(|c: char| c.is_ascii_digit());
        format!("{head}.dev.<timestamp>{rest}")
    }
}

mod sources {
    use super::*;

    #[rstest]
    #[case::version_none("version", "none")]
    #[case::version_stdin("version", "stdin")]
    #[case::flow_none("flow", "none")]
    #[case::flow_stdin("flow", "stdin")]
    fn command_line_fallback_with_non_git_source_is_rejected(
        #[case] command: &str,
        #[case] source: &str,
    ) {
        let stderr = TestCommand::run_expect_fail(&format!(
            "{command} --source {source} --fallback-tag-version 0.0.0"
        ));
        assert!(
            stderr.contains("Conflicting options")
                && stderr.contains("--fallback-tag-version")
                && stderr.contains(&format!("--source {source}")),
            "expected a source conflict, got: {stderr}"
        );
    }

    #[test]
    fn invalid_fallback_value_is_rejected_like_tag_version() {
        let tag_stderr = TestCommand::run_expect_fail("version --source none --tag-version nope");
        let fallback_stderr = TestCommand::run_expect_fail(
            "version --fallback-tag-version nope --directory /nonexistent-zerv-dir",
        );
        assert!(
            fallback_stderr.contains("nope"),
            "the error must name the bad value, got: {fallback_stderr}"
        );
        assert_eq!(
            fallback_stderr.lines().next(),
            tag_stderr.lines().next(),
            "the fallback value must be validated exactly like --tag-version"
        );
    }
}

mod config_file {
    use zerv::utils::constants::config_files::PRIMARY;

    use super::*;

    fn plant_config(repo: &GitRepoFixture, toml: &str) {
        std::fs::write(repo.path().join(PRIMARY), toml).expect("plant zerv.toml at repo root");
    }

    #[rstest]
    #[case::version("version", "0.5.0+3")]
    #[case::flow_bumps_patch_past_base("flow", "0.5.1+3")]
    fn top_level_value_applies_to_untagged_git_repo(#[case] command: &str, #[case] expected: &str) {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        plant_config(&repo, "fallback_tag_version = \"0.5.0\"\n");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([command, "--output-template", DISTANCE_TEMPLATE])
            .assert_success();
        assert_eq!(out.stdout().trim(), expected);
    }

    #[test]
    fn command_line_tag_version_beats_config_fallback() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        plant_config(&repo, "fallback_tag_version = \"0.5.0\"\n");
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args([
                "version",
                "--tag-version",
                "2.0.0",
                "--output-template",
                DISTANCE_TEMPLATE,
            ])
            .assert_success();
        assert_eq!(out.stdout().trim(), "2.0.0+3");
    }

    #[rstest]
    #[case::config_source("source = \"none\"\nfallback_tag_version = \"0.5.0\"\n", &[][..])]
    #[case::cli_source("fallback_tag_version = \"0.5.0\"\n", &["--source", "none"][..])]
    fn not_applied_for_non_git_source(#[case] toml: &str, #[case] extra: &[&str]) {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        plant_config(&repo, toml);
        let out = TestCommand::new()
            .current_dir(repo.path())
            .args(["version", "--tag-version", "1.1.0"])
            .args(extra.iter().copied())
            .args(["--output-template", "{{major}}.{{minor}}.{{patch}}"])
            .assert_success();
        assert_eq!(out.stdout().trim(), "1.1.0");
    }
}

mod shallow {
    use std::path::PathBuf;

    use super::*;

    /// Tag `v1.0.0` on the root commit, two commits on top, then a depth-1 clone that
    /// cuts the tag off. Returns the origin fixture (kept alive) and the clone path.
    fn shallow_clone_without_tag() -> (GitRepoFixture, PathBuf) {
        let origin = GitRepoFixture::tagged("v1.0.0")
            .expect("Failed to create tagged origin fixture")
            .commit("second")
            .commit("third");
        let clone = origin
            .shallow_clone("shallow")
            .expect("Failed to make a depth-1 clone");
        (origin, clone)
    }

    #[rstest]
    #[case::version("version")]
    #[case::flow("flow")]
    fn fallback_refuses_shallow_repository(#[case] command: &str) {
        if !should_run_docker_tests() {
            return;
        }
        let (_origin, clone) = shallow_clone_without_tag();
        let out = TestCommand::new()
            .current_dir(&clone)
            .args([command, "--fallback-tag-version", "0.0.0"])
            .assert_failure();
        let stderr = out.stderr();
        assert!(
            stderr.contains("error: Shallow repository:") && stderr.contains("fetch-depth: 0"),
            "expected a ShallowRepository refusal suggesting fetch-depth: 0, got: {stderr}"
        );
    }

    #[test]
    fn without_fallback_no_tags_found_mentions_shallowness() {
        if !should_run_docker_tests() {
            return;
        }
        let (_origin, clone) = shallow_clone_without_tag();
        let out = TestCommand::new()
            .current_dir(&clone)
            .arg("version")
            .assert_failure();
        let stderr = out.stderr();
        assert!(
            stderr.contains("error: No version tags are reachable from HEAD")
                && stderr.contains("shallow clone")
                && stderr.contains("fetch-depth: 0"),
            "expected NoTagsFound with a shallow hint, got: {stderr}"
        );
    }

    #[test]
    fn detected_from_a_worktree_of_a_shallow_clone() {
        if !should_run_docker_tests() {
            return;
        }
        let (origin, clone) = shallow_clone_without_tag();
        origin
            .git_impl
            .execute_git(
                &origin.test_dir,
                &[
                    "-C",
                    "shallow",
                    "worktree",
                    "add",
                    "--relative-paths",
                    "../shallow-wt",
                ],
            )
            .expect("Failed to add a worktree to the shallow clone");
        let worktree = clone.with_file_name("shallow-wt");
        assert!(
            worktree.join(".git").is_file(),
            "a worktree has a .git file, not a directory"
        );
        let out = TestCommand::new()
            .current_dir(&worktree)
            .args(["version", "--fallback-tag-version", "0.0.0"])
            .assert_failure();
        assert!(
            out.stderr().contains("error: Shallow repository:"),
            "shallowness must be detected from a worktree, got: {}",
            out.stderr()
        );
    }
}

mod empty_repo {
    use zerv::test_utils::{
        TestDir,
        get_git_impl,
    };

    use super::*;

    #[test]
    fn repo_without_commits_still_errors() {
        if !should_run_docker_tests() {
            return;
        }
        let dir = TestDir::new().expect("Failed to create temp dir");
        get_git_impl()
            .init_repo_no_commit(&dir)
            .expect("Failed to init repo without commits");
        let out = TestCommand::new()
            .current_dir(dir.path())
            .args(["version", "--fallback-tag-version", "0.0.0"])
            .assert_failure();
        assert!(
            out.stderr().contains("No commits found in git repository"),
            "got: {}",
            out.stderr()
        );
    }
}
