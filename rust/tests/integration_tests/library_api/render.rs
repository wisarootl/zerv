use rstest::rstest;
use zerv::{
    InputFormat,
    OutputFormat,
    RenderOptions,
};

use crate::util::TestCommand;

#[rstest]
#[case::semver_to_pep440(
    "render 1.2.3-alpha.1 --output-format pep440",
    "1.2.3-alpha.1",
    RenderOptions {
        output_format: Some(OutputFormat::Pep440),
        ..Default::default()
    }
)]
#[case::template(
    "render 1.2.3 --output-template v{{major}}.{{minor}}",
    "1.2.3",
    RenderOptions {
        output_template: Some("v{{major}}.{{minor}}".to_string()),
        ..Default::default()
    }
)]
#[case::prefix_with_explicit_input(
    "render 1.2.3a1 --input-format pep440 --output-prefix release-",
    "1.2.3a1",
    RenderOptions {
        input_format: Some(InputFormat::Pep440),
        output_prefix: Some("release-".to_string()),
        ..Default::default()
    }
)]
fn render_matches_cli(
    #[case] cli_args: &str,
    #[case] version: &str,
    #[case] options: RenderOptions,
) {
    let expected = TestCommand::run(cli_args);
    let actual =
        zerv::render(version, options).expect("library render must succeed where the CLI does");
    assert_eq!(actual, expected);
}

#[test]
fn render_error_matches_cli() {
    let cli_stderr =
        TestCommand::run_expect_fail("render 1.2.3 --output-template v{{major}} --output-prefix x");

    let err = zerv::render(
        "1.2.3",
        RenderOptions {
            output_template: Some("v{{major}}".to_string()),
            output_prefix: Some("x".to_string()),
            ..Default::default()
        },
    )
    .expect_err("template plus prefix must conflict");

    assert_eq!(format!("error: {err}"), cli_stderr);
}
