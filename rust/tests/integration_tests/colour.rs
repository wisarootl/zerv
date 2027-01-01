use rstest::rstest;
use zerv::config::EnvVars;
use zerv::utils::constants::error_formats;

use crate::util::TestCommand;

const ESC: char = '\x1b';
const GREEN_BOLD_USAGE: &str = "\x1b[1m\x1b[32mUsage:\x1b[0m";
const RED_BOLD_ERROR: &str = "\x1b[1m\x1b[31merror:\x1b[0m";
const GREEN_TICK: &str = "\x1b[32m✓\x1b[0m";

// Raw bytes: `TestOutput` strips escape codes
fn run(args: &str, env: &[(&str, &str)]) -> (String, String) {
    let mut cmd = TestCommand::new();
    cmd.args_from_str(args);
    for (key, value) in env {
        cmd.env(key, value);
    }
    let output = cmd.output().expect("zerv must run");
    let text = |bytes| String::from_utf8(bytes).expect("output is UTF-8");
    (text(output.stdout), text(output.stderr))
}

const FORCED: &[(&str, &str)] = &[("CLICOLOR_FORCE", "1")];
const PIPED: &[(&str, &str)] = &[];
const NO_COLOR: &[(&str, &str)] = &[("CLICOLOR_FORCE", "1"), ("NO_COLOR", "1")];

#[rstest]
#[case("--help")]
#[case("version --help")]
fn test_help_is_coloured_on_a_terminal(#[case] args: &str) {
    let (stdout, _) = run(args, FORCED);
    assert!(stdout.contains(GREEN_BOLD_USAGE), "{stdout:?}");
    assert!(
        stdout.contains("\x1b[1m\x1b[36m--help\x1b[0m"),
        "{stdout:?}"
    );
}

#[test]
fn test_help_without_subcommand_is_coloured_on_a_terminal() {
    let (stdout, _) = run("", FORCED);
    assert!(stdout.contains(GREEN_BOLD_USAGE), "{stdout:?}");
}

#[test]
fn test_own_error_starts_red_on_a_terminal() {
    let (_, stderr) = run("check invalid", FORCED);
    assert!(
        stderr.starts_with(&format!("{RED_BOLD_ERROR} Invalid version:")),
        "{stderr:?}"
    );
}

#[test]
fn test_check_tick_is_green_on_a_terminal() {
    let (stdout, _) = run("check 1.2.3", FORCED);
    assert_eq!(
        stdout,
        format!(
            "Version: 1.2.3\n{GREEN_TICK} Valid PEP440 format\n{GREEN_TICK} Valid SemVer format\n"
        )
    );
}

#[rstest]
fn test_no_escape_codes_when_piped_or_no_color(
    #[values(
        "--help",
        "flow --help",
        "check 1.2.3",
        "check invalid",
        "--bogus",
        "-v check 1.2.3"
    )]
    args: &str,
    #[values(PIPED, NO_COLOR)] env: &[(&str, &str)],
) {
    let (stdout, stderr) = run(args, env);
    assert!(!stdout.contains(ESC), "{stdout:?}");
    assert!(!stderr.contains(ESC), "{stderr:?}");
}

#[test]
fn test_own_error_is_plain_lowercase_when_piped() {
    let (_, stderr) = run("check invalid", PIPED);
    assert!(stderr.starts_with("error: Invalid version:"), "{stderr:?}");
}

#[rstest]
#[case("version --source none --tag-version 1.2.3", "1.2.3\n")]
#[case("flow --source none --tag-version 1.2.3", "1.2.3\n")]
#[case("render 1.2.3-rc.1 --output-format pep440", "1.2.3rc1\n")]
fn test_values_stay_byte_for_byte_when_colour_is_forced(
    #[case] args: &str,
    #[case] expected: &str,
    #[values(PIPED, FORCED)] env: &[(&str, &str)],
) {
    let (stdout, _) = run(args, env);
    assert_eq!(stdout, expected);
}

#[rstest]
#[case("check invalid")]
#[case("--bogus")]
fn test_json_error_stays_plain_when_colour_is_forced(#[case] args: &str) {
    const JSON: &[(&str, &str)] = &[
        ("CLICOLOR_FORCE", "1"),
        (EnvVars::ZERV_ERROR_FORMAT, error_formats::JSON),
    ];
    let (_, stderr) = run(args, JSON);
    assert!(stderr.starts_with("{\"kind\":"), "{stderr:?}");
    assert!(
        !stderr.contains(ESC) && !stderr.contains("\\u001b"),
        "{stderr:?}"
    );
}

#[test]
fn test_examples_heading_looks_like_the_other_headings() {
    let (stdout, _) = run("--help", FORCED);
    assert!(
        stdout.contains("\x1b[1m\x1b[32mEXAMPLES:\x1b[0m"),
        "{stdout:?}"
    );
}

#[test]
fn test_library_run_with_args_writes_plain_check_report() {
    let args = ["zerv", "check", "1.2.3", "--format", "semver"].map(String::from);
    let mut out = Vec::new();
    zerv::cli::run_with_args(args.to_vec(), &mut out).expect("check must pass");
    assert_eq!(out, "Version: 1.2.3\n✓ Valid SemVer format\n".as_bytes());
}
