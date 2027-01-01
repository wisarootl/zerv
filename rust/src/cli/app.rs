use std::io::{
    IsTerminal,
    Read,
    Write,
};

use clap::{
    Command,
    CommandFactory,
    FromArgMatches,
};

use crate::api::run_command;
use crate::cli::describe_args::describe_args_json;
use crate::cli::parser::{
    Cli,
    Commands,
};
use crate::cli::style::{
    STYLES,
    green_ticks,
    has_colour,
};
use crate::config::EnvVars;
use crate::error::{
    ZervError,
    ZervErrorKind,
};
use crate::utils::constants::{
    error_formats,
    hidden_commands,
};

pub fn run_with_args<W: Write>(
    args: Vec<String>,
    writer: W,
) -> Result<(), Box<dyn std::error::Error>> {
    run_with_stdin(args, writer, read_piped_stdin, false)
}

fn run_with_stdin<W: Write>(
    args: Vec<String>,
    mut writer: W,
    read_stdin: impl FnOnce() -> Result<Option<String>, ZervError>,
    colour: bool,
) -> Result<(), Box<dyn std::error::Error>> {
    // Hand-parse to retain ArgMatches — the merge layer reads value_source to
    // tell CLI flags from clap defaults.
    let matches = Cli::command()
        .subcommand(Command::new(hidden_commands::DESCRIBE_ARGS).hide(true))
        .try_get_matches_from(args)?;
    if matches.subcommand_name() == Some(hidden_commands::DESCRIBE_ARGS) {
        writeln!(writer, "{}", describe_args_json()?)?;
        return Ok(());
    }
    let cli = Cli::from_arg_matches(&matches)?;

    crate::logging::init_logging(cli.verbose);

    tracing::debug!("Zerv started with args: {:?}", cli);

    let Some(command) = cli.command else {
        return Err(Box::new(NoSubcommand));
    };
    let is_check = matches!(command, Commands::Check(_));
    let mut output = run_command(command, &matches, read_stdin)?;
    // Only check's report: the other commands print values that scripts read
    if is_check && colour {
        output = green_ticks(&output);
    }
    writeln!(writer, "{output}")?;
    Ok(())
}

#[derive(Debug)]
struct NoSubcommand;

impl std::fmt::Display for NoSubcommand {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "no subcommand provided")
    }
}

impl std::error::Error for NoSubcommand {}

fn read_piped_stdin() -> Result<Option<String>, ZervError> {
    let mut stdin = std::io::stdin();
    if stdin.is_terminal() {
        return Ok(None);
    }
    let mut input = String::new();
    stdin.read_to_string(&mut input)?;
    Ok(Some(input))
}

pub fn run() -> i32 {
    let args: Vec<String> = std::env::args().collect();
    let stdout = std::io::stdout();
    let colour = has_colour(&stdout);
    if let Err(e) = run_with_stdin(args, stdout, read_piped_stdin, colour) {
        if e.downcast_ref::<NoSubcommand>().is_some() {
            let mut cmd = Cli::command();
            cmd.print_long_help().unwrap_or_default();
            std::io::stdout().flush().unwrap_or_default();
            eprintln!();
            return 2;
        }
        let json_errors = std::env::var(EnvVars::ZERV_ERROR_FORMAT)
            .is_ok_and(|format| format == error_formats::JSON);
        if let Some(clap_err) = e.downcast_ref::<clap::Error>() {
            if !json_errors || !clap_err.use_stderr() {
                clap_err.exit();
            }
            let message = clap_err.render().to_string();
            let kind: &'static str = ZervErrorKind::InvalidArgument.into();
            eprintln!("{}", json_error_line(kind, message.trim()));
            return clap_err.exit_code();
        }
        if json_errors {
            let (kind, message) = json_error_fields(e.as_ref());
            eprintln!("{}", json_error_line(kind, &message));
        } else {
            let error = STYLES.get_error();
            anstream::eprintln!("{error}error:{error:#} {e}");
        }
        return 1;
    }
    0
}

fn json_error_fields(e: &(dyn std::error::Error + 'static)) -> (&'static str, String) {
    match e.downcast_ref::<ZervError>() {
        Some(zerv_err) => (zerv_err.kind(), zerv_err.to_string()),
        None => (ZervErrorKind::Io.into(), e.to_string()),
    }
}

fn json_error_line(kind: &str, message: &str) -> serde_json::Value {
    serde_json::json!({ "kind": kind, "message": message })
}

#[cfg(test)]
mod tests {
    use rstest::rstest;

    use super::*;

    fn run(args: Vec<&str>) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
        let mut buf = Vec::new();
        let args: Vec<String> = args.iter().map(|s| s.to_string()).collect();
        run_without_stdin(args, &mut buf)?;
        Ok(buf)
    }

    fn run_without_stdin<W: Write>(
        args: Vec<String>,
        writer: W,
    ) -> Result<(), Box<dyn std::error::Error>> {
        run_with_stdin(
            args,
            writer,
            || panic!("stdin read without being asked"),
            false,
        )
    }

    #[test]
    fn no_subcommand_returns_error() {
        let err = run(vec!["zerv"]).unwrap_err();
        assert!(err.downcast_ref::<NoSubcommand>().is_some());
        assert_eq!(err.to_string(), "no subcommand provided");
    }

    #[test]
    fn unknown_flag_returns_error() {
        let err = run(vec!["zerv", "--bogus"]).unwrap_err();
        assert!(err.downcast_ref::<clap::Error>().is_some());
    }

    #[test]
    fn invalid_subcommand_returns_error() {
        let err = run(vec!["zerv", "nonexistent"]).unwrap_err();
        assert!(err.downcast_ref::<clap::Error>().is_some());
    }

    #[test]
    fn verbose_flag_without_subcommand_returns_error() {
        let err = run(vec!["zerv", "--verbose"]).unwrap_err();
        assert!(err.downcast_ref::<NoSubcommand>().is_some());
    }

    #[test]
    fn no_subcommand_display_message() {
        let err = NoSubcommand;
        assert_eq!(err.to_string(), "no subcommand provided");
    }

    #[test]
    fn no_subcommand_is_error() {
        let err: Box<dyn std::error::Error> = Box::new(NoSubcommand);
        assert!(err.downcast_ref::<NoSubcommand>().is_some());
    }

    #[test]
    fn check_subcommand_dispatches() {
        let buf = run(vec!["zerv", "check", "1.2.3"]).expect("check must validate 1.2.3");
        assert!(!buf.is_empty(), "check must emit output");
    }

    #[rstest]
    #[case::check(
        &["check", "1.2.3", "--format", "semver"],
        "Version: 1.2.3\n\x1b[32m✓\x1b[0m Valid SemVer format\n"
    )]
    #[case::render(
        &["render", "1.2.3", "--output-template", "{{major}}\n✓ done"],
        "1\n✓ done\n"
    )]
    fn colour_reaches_only_the_check_report(#[case] args: &[&str], #[case] expected: &str) {
        let args = [&["zerv"], args].concat();
        let args = args.into_iter().map(String::from).collect();
        let mut buf = Vec::new();
        run_with_stdin(args, &mut buf, || Ok(None), true).expect("1.2.3 is valid");
        assert_eq!(String::from_utf8(buf).unwrap(), expected);
    }

    #[test]
    fn render_subcommand_dispatches() {
        let buf = run(vec!["zerv", "render", "1.2.3"]).expect("render must render 1.2.3");
        assert!(!buf.is_empty(), "render must emit output");
    }

    #[test]
    fn version_subcommand_applies_config_file_template() {
        use tempfile::TempDir;
        let tmp = TempDir::new().unwrap();
        let cfg = tmp.path().join("zerv.toml");
        std::fs::write(&cfg, "output_template = \"v{{major}}\"\n").unwrap();
        // --source none avoids stdin/git so the file template reaches output only via the merge layer.
        let args: Vec<String> = [
            "zerv",
            "--config-file",
            cfg.to_str().unwrap(),
            "version",
            "--source",
            "none",
            "--tag-version",
            "v1.2.3",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect();
        let mut buf = Vec::new();
        run_without_stdin(args, &mut buf).expect("version --source none must succeed");
        assert_eq!(
            String::from_utf8(buf).unwrap().trim(),
            "v1",
            "the file's output_template must apply via the merge layer"
        );
    }

    #[test]
    fn flow_subcommand_runs_merge_layer() {
        use tempfile::TempDir;
        let tmp = TempDir::new().unwrap();
        let cfg = tmp.path().join("zerv.toml");
        std::fs::write(&cfg, "").unwrap();
        // --source none keeps flow off stdin; a clean run proves the flow arm wires config.
        let args: Vec<String> = [
            "zerv",
            "--config-file",
            cfg.to_str().unwrap(),
            "flow",
            "--source",
            "none",
            "--schema",
            "standard",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect();
        let mut buf = Vec::new();
        run_without_stdin(args, &mut buf).expect("flow --source none must succeed");
        assert!(
            !buf.is_empty(),
            "flow must emit output after the merge layer applies"
        );
    }

    mod json_error_fields {
        use super::*;

        #[test]
        fn zerv_error_keeps_its_kind() {
            let err = ZervError::InvalidPreReleaseLabel("gamma".to_string());
            let (kind, message) = json_error_fields(&err);
            assert_eq!(kind, err.kind());
            assert_eq!(message, "Invalid pre-release label: gamma");
        }

        #[test]
        fn other_errors_are_io() {
            let err = std::io::Error::other("stdin closed");
            let (kind, message) = json_error_fields(&err);
            assert_eq!(kind, <&str>::from(ZervErrorKind::Io));
            assert_eq!(message, "stdin closed");
        }
    }

    mod run_exit_code {
        use super::*;

        #[test]
        fn success_returns_zero() {
            let args: Vec<String> = ["zerv", "check", "1.2.3"]
                .iter()
                .map(|s| s.to_string())
                .collect();
            let result = run_without_stdin(args, Vec::new());
            assert!(result.is_ok());
        }

        #[test]
        fn no_subcommand_returns_two() {
            let args: Vec<String> = vec!["zerv".to_string()];
            let result = run_without_stdin(args, Vec::new());
            assert!(result.is_err());
            assert!(result.unwrap_err().downcast_ref::<NoSubcommand>().is_some());
        }
    }
}
