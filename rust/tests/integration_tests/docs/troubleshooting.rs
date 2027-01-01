use zerv::test_utils::{
    GitRepoFixture,
    TestDir,
    should_run_docker_tests,
};

use crate::util::TestCommand;

#[test]
fn test_troubleshooting_unknown_schema_message() {
    // --source none keeps VCS out of the picture; the schema name is the failure
    let stderr = TestCommand::run_expect_fail(
        "version --source none --tag-version 1.0.0 --schema standard-bse",
    );
    assert!(
        stderr.contains("Unknown schema: standard-bse"),
        "expected Unknown schema message, got: {stderr}"
    );
}

#[test]
fn test_troubleshooting_unknown_schema_fix_presets() {
    for schema in ["standard", "standard-base"] {
        TestCommand::new()
            .args_from_str(format!(
                "version --source none --tag-version 1.0.0 --schema {schema}"
            ))
            .assert_success();
    }
    TestCommand::run_expect_fail("flow --source none --tag-version 1.0.0 --schema calver-base");
}

#[test]
fn test_troubleshooting_conflicting_options_message() {
    let stderr = TestCommand::run_expect_fail(
        r#"render "1.2.3" --output-template "v{{major}}" --output-prefix "v""#,
    );
    assert!(
        stderr.contains("Conflicting options"),
        "expected Conflicting options message, got: {stderr}"
    );
    assert!(
        stderr.contains("Cannot use --output-template with --output-prefix"),
        "expected the template/prefix conflict detail, got: {stderr}"
    );
}

#[test]
fn test_troubleshooting_piped_input_with_source_stdin() {
    if !should_run_docker_tests() {
        return;
    }
    let repo = GitRepoFixture::tagged("v1.2.3")
        .expect("Failed to create tagged git fixture")
        .commit("second");
    let outside_git = TestDir::new().expect("Failed to create test directory");

    let piped = TestCommand::run_in(repo.path(), &["version", "--output-format", "zerv"]);
    let output = TestCommand::new()
        .current_dir(outside_git.path())
        .args(["version", "--source", "stdin"])
        .stdin(piped)
        .assert_success();

    assert_eq!(
        output.stdout().trim(),
        TestCommand::run_in(repo.path(), &["version"])
    );
}

mod no_version_tags_reachable {
    use super::*;

    const DISTANCE_TEMPLATE: &str = "{{major}}.{{minor}}.{{patch}}+{{distance}}";

    #[test]
    fn test_troubleshooting_no_tags_create_first_tag() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged()
            .expect("Failed to create untagged git fixture")
            .create_tag("v0.1.0");
        assert_eq!(
            TestCommand::run_in(
                repo.path(),
                &[
                    "version",
                    "--output-template",
                    "{{major}}.{{minor}}.{{patch}}"
                ]
            ),
            "0.1.0"
        );
    }

    #[test]
    fn test_troubleshooting_no_tags_fallback_tag_version() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        assert_eq!(
            TestCommand::run_in(
                repo.path(),
                &[
                    "version",
                    "--fallback-tag-version",
                    "0.0.0",
                    "--output-template",
                    DISTANCE_TEMPLATE,
                ]
            ),
            "0.0.0+3"
        );
    }

    #[test]
    fn test_troubleshooting_no_tags_seed_tag_version() {
        if !should_run_docker_tests() {
            return;
        }
        let repo = GitRepoFixture::untagged().expect("Failed to create untagged git fixture");
        assert_eq!(
            TestCommand::run_in(
                repo.path(),
                &[
                    "version",
                    "--tag-version",
                    "v0.1.0",
                    "--output-template",
                    DISTANCE_TEMPLATE,
                ]
            ),
            "0.1.0+3"
        );
    }

    #[test]
    fn test_troubleshooting_no_tags_shallow_clone() {
        if !should_run_docker_tests() {
            return;
        }
        let origin = GitRepoFixture::tagged("v0.1.0")
            .expect("Failed to create tagged origin fixture")
            .commit("second")
            .commit("third");
        for args in [
            ["clone", "--no-local", "--depth", "1", ".", "shallow"].as_slice(),
            &["clone", "--no-local", ".", "full"],
        ] {
            origin.execute_git(args).unwrap_or_else(|e| panic!("{e}"));
        }

        let stderr = TestCommand::new()
            .current_dir(origin.path().join("shallow"))
            .args(["version", "--fallback-tag-version", "0.0.0"])
            .assert_failure()
            .stderr()
            .to_string();
        assert!(
            stderr.contains("error: Shallow repository: no version tag is reachable from HEAD, ")
                && stderr.contains("fetch-depth: 0"),
            "got: {stderr}"
        );

        assert_eq!(
            TestCommand::run_in(
                origin.path().join("full"),
                &["version", "--output-template", DISTANCE_TEMPLATE]
            ),
            "0.1.0+2",
            "full history brings the tag back"
        );
    }
}
