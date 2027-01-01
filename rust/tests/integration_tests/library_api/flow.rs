use rstest::rstest;
use zerv::test_utils::{
    GitRepoFixture,
    should_run_docker_tests,
};
use zerv::{
    FlowOptions,
    OutputFormat,
    PostMode,
    PreReleaseLabel,
    Schema,
    Source,
};

use crate::util::TestCommand;

#[rstest]
#[case::feature_branch(
    "flow --source none --tag-version 1.0.0 --distance 2 --bumped-branch feature/login \
     --bumped-commit-hash abc1234 --schema standard-base-prerelease-post",
    FlowOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        distance: Some(2),
        bumped_branch: Some("feature/login".to_string()),
        bumped_commit_hash: Some("abc1234".to_string()),
        schema: Some(Schema::StandardBasePrereleasePost),
        ..Default::default()
    }
)]
#[case::explicit_label_and_post_mode(
    "flow --source none --tag-version 1.0.0 --distance 3 --bumped-branch develop \
     --pre-release-label beta --pre-release-num 2 --post-mode commit --output-format pep440",
    FlowOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        distance: Some(3),
        bumped_branch: Some("develop".to_string()),
        pre_release_label: Some(PreReleaseLabel::Beta),
        pre_release_num: Some(2),
        post_mode: Some(PostMode::Commit),
        output_format: Some(OutputFormat::Pep440),
        ..Default::default()
    }
)]
#[case::hash_branch_len(
    "flow --source none --tag-version 2.1.0 --distance 1 --bumped-branch feature/x \
     --hash-branch-len 3 --schema standard-base-prerelease",
    FlowOptions {
        source: Some(Source::None),
        tag_version: Some("2.1.0".to_string()),
        distance: Some(1),
        bumped_branch: Some("feature/x".to_string()),
        hash_branch_len: Some(3),
        schema: Some(Schema::StandardBasePrerelease),
        ..Default::default()
    }
)]
fn flow_matches_cli(#[case] cli_args: &str, #[case] options: FlowOptions) {
    let expected = TestCommand::run(cli_args);
    let actual = zerv::flow(options).expect("library flow must succeed where the CLI does");
    assert_eq!(actual, expected);
}

#[test]
fn flow_stdin_matches_cli() {
    let ron = TestCommand::run(
        "version --source none --tag-version 1.4.0 --distance 2 --bumped-branch main \
         --output-format zerv",
    );
    let expected =
        TestCommand::run_with_stdin("flow --source stdin --schema standard-base", ron.clone());

    let actual = zerv::flow(FlowOptions {
        source: Some(Source::Stdin),
        stdin: Some(ron),
        schema: Some(Schema::StandardBase),
        ..Default::default()
    })
    .expect("library flow must read the stdin option");

    assert_eq!(actual, expected);
}

#[test]
fn flow_stdin_without_source_is_read() {
    let ron = TestCommand::run("version --source none --tag-version 1.4.0 --output-format zerv");
    let expected = TestCommand::run_with_stdin("flow --source stdin", ron.clone());

    let actual = zerv::flow(FlowOptions {
        stdin: Some(ron),
        ..Default::default()
    })
    .expect("library flow must read the stdin option without a source");

    assert_eq!(actual, expected);
}

#[test]
fn flow_stdin_with_another_source_keeps_that_source() {
    let ron = TestCommand::run("version --source none --tag-version 1.4.0 --output-format zerv");

    let actual = zerv::flow(FlowOptions {
        source: Some(Source::None),
        stdin: Some(ron),
        tag_version: Some("7.8.9".to_string()),
        ..Default::default()
    })
    .expect("library flow must keep the source none");

    assert_eq!(actual, "7.8.9");
}

#[test]
fn flow_empty_stdin_without_source_is_a_stdin_error() {
    let err = zerv::flow(FlowOptions {
        stdin: Some(String::new()),
        ..Default::default()
    })
    .expect_err("library flow must refuse an empty stdin");

    assert_eq!(err.kind(), "StdinError");
}

#[test]
fn flow_error_matches_cli() {
    let cli_stderr = TestCommand::run_expect_fail(
        "flow --source none --tag-version 1.0.0 --schema standard --schema-ron (core:[])",
    );

    let err = zerv::flow(FlowOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        schema: Some(Schema::Standard),
        schema_ron: Some("(core:[])".to_string()),
        ..Default::default()
    })
    .expect_err("schema and schema_ron must conflict");

    assert_eq!(format!("error: {err}"), cli_stderr);
}

mod git {
    use super::*;

    #[test]
    fn flow_git_branch_matches_cli() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::with_distance("v1.2.3", 1)
            .expect("create git fixture")
            .with_branch("feature/api")
            .with_checkout("feature/api");
        let dir = repo.path().to_string_lossy().to_string();

        let expected =
            TestCommand::run(&format!("flow -C {dir} --schema standard-base-prerelease"));
        let actual = zerv::flow(FlowOptions {
            repo_path: Some(dir),
            schema: Some(Schema::StandardBasePrerelease),
            ..Default::default()
        })
        .expect("library flow must read the git repo");

        assert_eq!(actual, expected);
    }

    #[test]
    fn flow_fallback_tag_version_matches_cli() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::empty()
            .expect("create untagged git fixture")
            .commit("second");
        let dir = repo.path().to_string_lossy().to_string();

        let expected = TestCommand::run(&format!(
            "flow -C {dir} --fallback-tag-version 0.0.0 --schema standard-base-prerelease-post"
        ));
        let actual = zerv::flow(FlowOptions {
            repo_path: Some(dir),
            fallback_tag_version: Some("0.0.0".to_string()),
            schema: Some(Schema::StandardBasePrereleasePost),
            ..Default::default()
        })
        .expect("library flow must count from the fallback in an untagged repo");

        assert_eq!(actual, expected);
    }
}
