use rstest::rstest;
use zerv::{
    CheckFormat,
    CheckOptions,
};

use crate::util::TestCommand;

fn cli_args(version: &str, format: Option<CheckFormat>) -> String {
    match format {
        Some(f) => format!("check {version} --format {f}"),
        None => format!("check {version}"),
    }
}

#[rstest]
#[case::auto_detect("1.2.3", None)]
#[case::semver("1.2.3-alpha.1", Some(CheckFormat::Semver))]
#[case::pep440_normalized("1.2.3alpha1", Some(CheckFormat::Pep440))]
fn check_matches_cli(#[case] version: &str, #[case] format: Option<CheckFormat>) {
    let expected = TestCommand::run(&cli_args(version, format));

    let actual = zerv::check(
        version,
        CheckOptions {
            format,
            ..Default::default()
        },
    )
    .expect("library check must succeed where the CLI does");

    assert_eq!(actual, expected);
}

#[rstest]
#[case::invalid_version("not-a-version", None)]
#[case::not_semver("1.2.3alpha1", Some(CheckFormat::Semver))]
fn check_error_matches_cli(#[case] version: &str, #[case] format: Option<CheckFormat>) {
    let cli_stderr = TestCommand::run_expect_fail(&cli_args(version, format));

    let err = zerv::check(
        version,
        CheckOptions {
            format,
            ..Default::default()
        },
    )
    .expect_err("library check must fail where the CLI does");

    assert_eq!(format!("error: {err}"), cli_stderr);
}

#[test]
fn check_version_starting_with_dash_is_positional() {
    let err = zerv::check("-1.2.3", CheckOptions::default())
        .expect_err("a leading dash must reach check as the version, not a flag");

    assert!(
        err.to_string().contains("-1.2.3"),
        "error {err} must name the version"
    );
}
