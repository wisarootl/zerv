//! zerv reads standard input only for `--source stdin` or `source = "stdin"` in zerv.toml.

use std::fs::{
    self,
    File,
};
use std::io::{
    Read,
    Write,
};
use std::process::{
    Command,
    Stdio,
};
use std::thread::sleep;
use std::time::{
    Duration,
    Instant,
};

use rstest::rstest;
use tempfile::TempDir;
use zerv::test_utils::ZervFixture;

use crate::util::TestCommand;

const TIME_LIMIT: Duration = Duration::from_secs(30);

fn piped_ron() -> String {
    ZervFixture::new()
        .with_version(987, 654, 321)
        .with_branch("main".to_string())
        .build()
        .to_string()
}

/// Run zerv with a piped stdin that stays open, and return its stdout.
fn run_with_open_stdin(args: &[&str]) -> String {
    let mut child = Command::new(env!("CARGO_BIN_EXE_zerv"))
        .args(args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("spawn zerv");
    let open_stdin = child.stdin.take().expect("stdin is piped");

    let deadline = Instant::now() + TIME_LIMIT;
    while child.try_wait().expect("poll zerv").is_none() {
        if Instant::now() > deadline {
            child.kill().expect("kill zerv");
            child.wait().expect("reap zerv");
            panic!("zerv {args:?} was still waiting on stdin after {TIME_LIMIT:?}");
        }
        sleep(Duration::from_millis(20));
    }
    drop(open_stdin);

    let output = child.wait_with_output().expect("collect zerv output");
    assert!(
        output.status.success(),
        "zerv {args:?} failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    String::from_utf8(output.stdout).expect("stdout is UTF-8")
}

#[rstest]
#[case::version(&["version"])]
#[case::version_git(&["version", "--source", "git"])]
#[case::version_none(&["version", "--source", "none", "--tag-version", "1.2.3"])]
#[case::flow(&["flow", "--bumped-branch", "main"])]
#[case::check(&["check", "1.2.3"])]
#[case::render(&["render", "1.2.3"])]
fn test_open_stdin_does_not_block(#[case] args: &[&str]) {
    assert!(!run_with_open_stdin(args).trim().is_empty());
}

#[test]
fn test_cli_source_over_config_stdin_does_not_block() {
    let tmp = TempDir::new().expect("create temp dir");
    let config = tmp.path().join("zerv.toml");
    fs::write(&config, "source = \"stdin\"\n").expect("write config");
    let config = config.to_str().expect("config path is UTF-8");

    let output = run_with_open_stdin(&[
        "--config-file",
        config,
        "version",
        "--source",
        "none",
        "--tag-version",
        "1.2.3",
    ]);

    assert_eq!(output.trim(), "1.2.3");
}

#[rstest]
#[case::version(&["version"])]
#[case::flow(&["flow", "--bumped-branch", "main"])]
#[case::check(&["check", "1.2.3"])]
#[case::render(&["render", "1.2.3"])]
fn test_shared_file_handle_keeps_its_remaining_lines(#[case] args: &[&str]) {
    let tmp = TempDir::new().expect("create temp dir");
    let path = tmp.path().join("lines.txt");
    let mut file = File::create(&path).expect("create file");
    file.write_all(b"first\nsecond\nthird\n")
        .expect("write file");
    drop(file);

    let mut shared = File::open(&path).expect("open file");
    let mut first = [0; 6];
    shared.read_exact(&mut first).expect("read first line");

    let output = Command::new(env!("CARGO_BIN_EXE_zerv"))
        .args(args)
        .stdin(shared.try_clone().expect("share file handle"))
        .output()
        .expect("run zerv");
    assert!(
        output.status.success(),
        "zerv {args:?} failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );

    let mut rest = String::new();
    shared
        .read_to_string(&mut rest)
        .expect("read remaining lines");
    assert_eq!(rest, "second\nthird\n");
}

#[rstest]
#[case::version("version")]
#[case::flow("flow --bumped-branch main")]
fn test_piped_ron_without_source_reads_git(#[case] command: &str) {
    let template = r#"--output-template "{{ major }}.{{ minor }}.{{ patch }}""#;
    let from_git = TestCommand::run(&format!("{command} --source git {template}"));

    let output = TestCommand::run_with_stdin(&format!("{command} {template}"), piped_ron());

    assert_eq!(output, from_git);
    assert_ne!(output, "987.654.321");
}

#[rstest]
#[case::version("version --source stdin")]
#[case::flow("flow --source stdin")]
fn test_piped_ron_with_source_stdin_is_read(#[case] command: &str) {
    let template = r#"--output-template "{{ major }}.{{ minor }}.{{ patch }}""#;
    let output = TestCommand::run_with_stdin(&format!("{command} {template}"), piped_ron());
    assert_eq!(output, "987.654.321");
}

#[rstest]
#[case::version("version --source stdin")]
#[case::flow("flow --source stdin")]
fn test_empty_stdin_with_source_stdin_is_an_error(#[case] command: &str) {
    let stderr = TestCommand::run_with_stdin_expect_fail(command, String::new());
    assert_eq!(
        stderr.trim(),
        "error: Stdin error: Empty input provided. When using --source stdin, pipe valid Zerv RON \
         format, such as the output of 'zerv version --output-format zerv'."
    );
}
