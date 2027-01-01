use rstest::rstest;
use zerv::{
    FlowOptions,
    InputFormat,
    OutputFormat,
    PreReleaseLabel,
    RenderOptions,
    Schema,
    Source,
    VersionOptions,
    ZervError,
};

use crate::util::TestCommand;

fn assert_rejected_like_cli(result: Result<String, ZervError>, cli_args: &str) {
    let cli_stderr = TestCommand::run_expect_fail(cli_args);
    let err = result.expect_err("a value the command does not accept must fail");
    let ZervError::InvalidArgument(message) = &err else {
        panic!("expected InvalidArgument, got {err:?}");
    };
    let first_line = cli_stderr.lines().next().unwrap_or_default();
    assert!(
        format!("error: {err}") == cli_stderr || message.starts_with(first_line),
        "library error {err} must match CLI stderr {cli_stderr:?}"
    );
}

#[test]
fn version_rejects_zerv_input_format_like_cli() {
    let result = zerv::version(VersionOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        input_format: Some(InputFormat::Zerv),
        ..Default::default()
    });
    assert_rejected_like_cli(
        result,
        "version --source none --tag-version 1.0.0 --input-format zerv",
    );
}

#[test]
fn flow_rejects_none_label_like_cli() {
    let result = zerv::flow(FlowOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        pre_release_label: Some(PreReleaseLabel::None),
        ..Default::default()
    });
    assert_rejected_like_cli(
        result,
        "flow --source none --tag-version 1.0.0 --pre-release-label none",
    );
}

#[test]
fn flow_rejects_calver_schema_like_cli() {
    let result = zerv::flow(FlowOptions {
        source: Some(Source::None),
        tag_version: Some("1.0.0".to_string()),
        schema: Some(Schema::Calver),
        ..Default::default()
    });
    assert_rejected_like_cli(
        result,
        "flow --source none --tag-version 1.0.0 --schema calver",
    );
}

#[rstest]
#[case::version(zerv::version(VersionOptions {
    source: Some(Source::None),
    tag_version: Some("1.2.3".to_string()),
    verbose: true,
    ..Default::default()
}), "version --source none --tag-version 1.2.3")]
#[case::flow(zerv::flow(FlowOptions {
    source: Some(Source::None),
    tag_version: Some("1.2.3".to_string()),
    verbose: true,
    ..Default::default()
}), "flow --source none --tag-version 1.2.3")]
#[case::check(zerv::check("1.2.3", zerv::CheckOptions {
    verbose: true,
    ..Default::default()
}), "check 1.2.3")]
#[case::render(zerv::render("1.2.3", RenderOptions {
    output_format: Some(OutputFormat::Pep440),
    verbose: true,
    ..Default::default()
}), "render 1.2.3 --output-format pep440")]
fn verbose_keeps_output_unchanged(#[case] result: Result<String, ZervError>, #[case] cli: &str) {
    let actual = result.expect("verbose call must succeed");
    assert_eq!(actual, TestCommand::run(cli));
}
