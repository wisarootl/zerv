use rstest::rstest;
use tempfile::TempDir;
use zerv::test_utils::{
    GitRepoFixture,
    should_run_docker_tests,
};
use zerv::{
    OutputFormat,
    PreReleaseLabel,
    Schema,
    Source,
    VersionOptions,
};

use crate::util::TestCommand;

fn zerv_ron(tag_version: &str) -> String {
    TestCommand::run(&format!(
        "version --source none --tag-version {tag_version} --output-format zerv"
    ))
}

#[rstest]
#[case::none_source_pep440(
    "version --source none --tag-version v1.2.3 --distance 3 --bumped-branch main \
     --bumped-commit-hash abc1234 --output-format pep440",
    VersionOptions {
        source: Some(Source::None),
        tag_version: Some("v1.2.3".to_string()),
        distance: Some(3),
        bumped_branch: Some("main".to_string()),
        bumped_commit_hash: Some("abc1234".to_string()),
        output_format: Some(OutputFormat::Pep440),
        ..Default::default()
    }
)]
#[case::field_bumps_and_overrides(
    "version --source none --tag-version 1.2.3 --bump-minor 2 --patch 9 \
     --pre-release-label rc --pre-release-num 4 --schema standard-base-prerelease",
    VersionOptions {
        source: Some(Source::None),
        tag_version: Some("1.2.3".to_string()),
        bump_minor: Some(2.into()),
        patch: Some(9.into()),
        pre_release_label: Some(PreReleaseLabel::Rc.into()),
        pre_release_num: Some(4.into()),
        schema: Some(Schema::StandardBasePrerelease),
        ..Default::default()
    }
)]
#[case::bump_pre_release_label(
    "version --source none --tag-version 1.2.3-alpha.2 --bump-pre-release-label beta",
    VersionOptions {
        source: Some(Source::None),
        tag_version: Some("1.2.3-alpha.2".to_string()),
        bump_pre_release_label: Some(PreReleaseLabel::Beta.into()),
        ..Default::default()
    }
)]
#[case::repeated_schema_overrides(
    "version --source none --tag-version 1.2.3 --schema standard-base \
     --core 0=5 --core 2=7 --output-prefix v",
    VersionOptions {
        source: Some(Source::None),
        tag_version: Some("1.2.3".to_string()),
        schema: Some(Schema::StandardBase),
        core: vec!["0=5".to_string(), "2=7".to_string()],
        output_prefix: Some("v".to_string()),
        ..Default::default()
    }
)]
#[case::dirty_with_bump_context(
    "version --source none --tag-version 2.0.0 --distance 4 --dirty --bump-context",
    VersionOptions {
        source: Some(Source::None),
        tag_version: Some("2.0.0".to_string()),
        distance: Some(4),
        dirty: true,
        bump_context: true,
        ..Default::default()
    }
)]
fn version_matches_cli(#[case] cli_args: &str, #[case] options: VersionOptions) {
    let expected = TestCommand::run(cli_args);
    let actual = zerv::version(options).expect("library version must succeed where the CLI does");
    assert_eq!(actual, expected);
}

#[test]
fn version_stdin_matches_cli() {
    let ron = zerv_ron("1.4.0");
    let expected =
        TestCommand::run_with_stdin("version --source stdin --output-format pep440", ron.clone());

    let actual = zerv::version(VersionOptions {
        source: Some(Source::Stdin),
        stdin: Some(ron),
        output_format: Some(OutputFormat::Pep440),
        ..Default::default()
    })
    .expect("library version must read the stdin option");

    assert_eq!(actual, expected);
}

#[test]
fn version_stdin_without_source_is_read() {
    let ron = zerv_ron("1.4.0");
    let expected = TestCommand::run_with_stdin("version --source stdin", ron.clone());

    let actual = zerv::version(VersionOptions {
        stdin: Some(ron),
        ..Default::default()
    })
    .expect("library version must read the stdin option without a source");

    assert_eq!(actual, expected);
}

#[test]
fn version_stdin_with_another_source_keeps_that_source() {
    let actual = zerv::version(VersionOptions {
        source: Some(Source::None),
        stdin: Some(zerv_ron("1.4.0")),
        tag_version: Some("7.8.9".to_string()),
        ..Default::default()
    })
    .expect("library version must keep the source none");

    assert_eq!(actual, "7.8.9");
}

#[test]
fn version_empty_stdin_without_source_is_a_stdin_error() {
    let err = zerv::version(VersionOptions {
        stdin: Some(String::new()),
        ..Default::default()
    })
    .expect_err("library version must refuse an empty stdin");

    assert_eq!(err.kind(), "StdinError");
}

#[test]
fn version_config_file_matches_cli() {
    let tmp = TempDir::new().expect("create temp dir");
    let config = tmp.path().join("custom.toml");
    std::fs::write(&config, "output_template = \"v{{major}}.{{minor}}\"\n")
        .expect("write config file");
    let config = config.to_string_lossy().to_string();

    let expected = TestCommand::new()
        .arg("--config-file")
        .arg(&config)
        .args_from_str("version --source none --tag-version 3.1.4")
        .assert_success()
        .stdout()
        .trim()
        .to_string();

    let actual = zerv::version(VersionOptions {
        config_file: Some(config),
        source: Some(Source::None),
        tag_version: Some("3.1.4".to_string()),
        ..Default::default()
    })
    .expect("library version must apply the config file");

    assert_eq!(actual, expected);
    assert_eq!(actual, "v3.1");
}

#[test]
fn version_error_matches_cli() {
    let cli_stderr = TestCommand::run_expect_fail(
        "version --source none --tag-version 1.0.0 --dirty --no-dirty",
    );

    let err = zerv::version(VersionOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        dirty: true,
        no_dirty: true,
        ..Default::default()
    })
    .expect_err("dirty and no_dirty must conflict");

    assert_eq!(format!("error: {err}"), cli_stderr);
}

#[test]
fn version_outside_repo_matches_cli() {
    let tmp = TempDir::new().expect("create temp dir");
    let dir = tmp.path().to_string_lossy().to_string();
    let cli_stderr = TestCommand::run_expect_fail(&format!("version --source git -C {dir}"));

    let err = zerv::version(VersionOptions {
        source: Some(Source::Git),
        repo_path: Some(dir),
        ..Default::default()
    })
    .expect_err("a directory without git must fail");

    assert_eq!(format!("error: {err}"), cli_stderr);
}

mod git {
    use super::*;

    #[test]
    fn version_git_repo_matches_cli() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::with_distance("v1.2.3", 2).expect("create git fixture");
        let dir = repo.path().to_string_lossy().to_string();

        let expected = TestCommand::run(&format!(
            "version -C {dir} --output-format pep440 --schema standard"
        ));
        let actual = zerv::version(VersionOptions {
            repo_path: Some(dir),
            output_format: Some(OutputFormat::Pep440),
            schema: Some(Schema::Standard),
            ..Default::default()
        })
        .expect("library version must read the git repo");

        assert_eq!(actual, expected);
    }

    #[test]
    fn version_no_tags_matches_cli() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::empty().expect("create empty git fixture");
        let dir = repo.path().to_string_lossy().to_string();

        let cli_stderr = TestCommand::run_expect_fail(&format!("version -C {dir}"));
        let err = zerv::version(VersionOptions {
            repo_path: Some(dir),
            ..Default::default()
        })
        .expect_err("a repo without tags must fail");

        assert_eq!(format!("error: {err}"), cli_stderr);
    }
}
