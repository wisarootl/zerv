use std::collections::BTreeSet;

use serde_json::Value;
use strum::IntoEnumIterator;
use zerv::config::EnvVars;
use zerv::error::ZervErrorKind;
use zerv::test_utils::{
    GitRepoFixture,
    TestDir,
    should_run_docker_tests,
};
use zerv::utils::constants::error_formats;

use crate::util::TestCommand;

fn parse_json_error(stderr: &str) -> Value {
    let lines: Vec<&str> = stderr.lines().filter(|l| !l.trim().is_empty()).collect();
    assert_eq!(
        lines.len(),
        1,
        "JSON error mode must write exactly one line to stderr. Got: {stderr}"
    );
    serde_json::from_str(lines[0])
        .unwrap_or_else(|e| panic!("stderr is not valid JSON ({e}). Got: {stderr}"))
}

fn assert_json_error(cmd: &mut TestCommand, expected_kind: &str, expected_message: &str) {
    let output = cmd
        .env(EnvVars::ZERV_ERROR_FORMAT, error_formats::JSON)
        .assert_failure();
    let json = parse_json_error(&output.stderr());
    assert_eq!(json["kind"], expected_kind, "Unexpected kind. Got: {json}");
    assert_eq!(
        json["message"], expected_message,
        "Unexpected message. Got: {json}"
    );
    assert_eq!(
        json.as_object().map(|o| o.len()),
        Some(2),
        "JSON error must only have kind and message. Got: {json}"
    );
}

mod json_mode {
    use super::*;

    #[test]
    fn test_vcs_not_found() {
        let test_dir = TestDir::new().expect("Failed to create test directory");
        assert_json_error(
            TestCommand::new()
                .current_dir(test_dir.path())
                .args_from_str("version --source git"),
            "VcsNotFound",
            "VCS not found: Not in a git repository (--source git). Use --source stdin to read piped Zerv RON.",
        );
    }

    #[test]
    fn test_no_tags_found() {
        if !should_run_docker_tests() {
            return;
        }
        let fixture = GitRepoFixture::empty().expect("Failed to create git repository");
        assert_json_error(
            TestCommand::new()
                .current_dir(fixture.path())
                .args_from_str("flow --source git"),
            "NoTagsFound",
            "No version tags are reachable from HEAD",
        );
    }

    #[test]
    fn test_invalid_argument_from_validation() {
        assert_json_error(
            TestCommand::new()
                .args_from_str("flow --source none --tag-version 1.0.0 --hash-branch-len 0"),
            "InvalidArgument",
            "Invalid argument: hash-branch-len must be between 1 and 10, got 0",
        );
    }

    #[test]
    fn test_clap_usage_error_is_invalid_argument() {
        let output = TestCommand::new()
            .args_from_str("version --no-such-flag")
            .env(EnvVars::ZERV_ERROR_FORMAT, error_formats::JSON)
            .output()
            .expect("Failed to run zerv");
        assert_eq!(output.status.code(), Some(2), "clap usage exit code kept");
        let json = parse_json_error(&String::from_utf8_lossy(&output.stderr));
        assert_eq!(json["kind"], "InvalidArgument", "Got: {json}");
        let message = json["message"].as_str().unwrap_or_default();
        assert!(
            message.contains("--no-such-flag"),
            "Message should name the bad flag. Got: {message}"
        );
    }

    #[test]
    fn test_help_still_prints_normally() {
        let output = TestCommand::new()
            .args_from_str("version --help")
            .env(EnvVars::ZERV_ERROR_FORMAT, error_formats::JSON)
            .assert_success();
        assert!(
            output.stdout().contains("Usage"),
            "Help output should be unchanged. Got: {}",
            output.stdout()
        );
    }
}

mod plain_mode {
    use super::*;

    #[test]
    fn test_unset_keeps_plain_output() {
        let test_dir = TestDir::new().expect("Failed to create test directory");
        let output = TestCommand::new()
            .current_dir(test_dir.path())
            .args_from_str("version --source git")
            .assert_failure();
        assert_eq!(
            output.stderr().trim(),
            "error: VCS not found: Not in a git repository (--source git). Use --source stdin to read piped Zerv RON."
        );
    }

    #[test]
    fn test_other_value_keeps_plain_output() {
        let output = TestCommand::new()
            .args_from_str("flow --source none --tag-version 1.0.0 --hash-branch-len 0")
            .env(EnvVars::ZERV_ERROR_FORMAT, "text")
            .assert_failure();
        assert_eq!(
            output.stderr().trim(),
            "error: Invalid argument: hash-branch-len must be between 1 and 10, got 0"
        );
    }
}

mod kind_docs {
    use super::*;

    const DOC_PATH: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../docs/site/cli/zerv.mdx");
    const SECTION: &str = "## Error kinds";
    const WRAPPER_ONLY_KINDS: &[&str] = &["BinaryNotFound"];

    fn documented_kinds() -> BTreeSet<String> {
        let doc = std::fs::read_to_string(DOC_PATH)
            .unwrap_or_else(|e| panic!("Failed to read {DOC_PATH}: {e}"));
        let section = doc
            .split_once(SECTION)
            .map(|(_, rest)| rest)
            .unwrap_or_else(|| panic!("{DOC_PATH} has no '{SECTION}' section"));
        let section = section.split("\n## ").next().unwrap_or_default();
        section
            .lines()
            .filter_map(|line| line.strip_prefix("| `"))
            .filter_map(|rest| rest.split_once('`').map(|(kind, _)| kind.to_string()))
            .collect()
    }

    #[test]
    fn test_every_kind_is_documented() {
        let expected: BTreeSet<String> = ZervErrorKind::iter()
            .map(<&'static str>::from)
            .chain(WRAPPER_ONLY_KINDS.iter().copied())
            .map(str::to_string)
            .collect();
        assert_eq!(
            documented_kinds(),
            expected,
            "The '{SECTION}' table in {DOC_PATH} must list exactly the ZervError variants \
             plus the wrapper-only kinds {WRAPPER_ONLY_KINDS:?}"
        );
    }
}
