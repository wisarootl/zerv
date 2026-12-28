# Rust crate

## Sub-features

- The files `cargo package` ships build as a library dependency, and `version`, `flow`, `check` and `render` work from it, also while standard input is a pipe that stays open.
- The examples in the crate's API docs compile and pass.

## How to get to it (user POV)

`cargo add zerv`, then call `zerv::render(...)`.

## Driving it with cargo

```bash
. "$RUN/env.sh"
cd "$RUN/src"
cargo package --quiet --allow-dirty --no-verify -p zerv
rm -rf "$RUN/crate"; mkdir -p "$RUN/crate/app/src"
tar -xzf target/package/zerv-0.0.0.crate -C "$RUN/crate"
cat >"$RUN/crate/app/Cargo.toml" <<TOML
[package]
name = "zerv-consumer"
version = "0.1.0"
edition = "2024"

[dependencies]
zerv = { path = "../zerv-0.0.0" }

[workspace]
TOML
cat >"$RUN/crate/app/src/main.rs" <<'RS'
fn main() -> Result<(), zerv::ZervError> {
    let repo = std::env::args().nth(1);
    let pep440 = zerv::RenderOptions {
        output_format: Some(zerv::OutputFormat::Pep440),
        ..Default::default()
    };
    assert_eq!(zerv::render("1.2.3-rc.1", pep440)?, "1.2.3rc1");
    println!("{}", zerv::version(zerv::VersionOptions { repo_path: repo.clone(), ..Default::default() })?);
    println!("{}", zerv::flow(zerv::FlowOptions { repo_path: repo, ..Default::default() })?);
    println!("{}", zerv::check("1.2.3", Default::default())?);
    Ok(())
}
RS
cd "$RUN/crate/app"
cargo build --quiet
rm -f "$RUN/open-pipe"; mkfifo "$RUN/open-pipe"; exec 3<>"$RUN/open-pipe"
timeout 60 target/debug/zerv-consumer "$RUN/sample" <&3
```

Pass: the first two lines equal `zerv version` and `zerv flow` in `cli.md`, and the third is the output of `zerv check 1.2.3`. Exit 124 is a hang on the open pipe.

```bash
. "$RUN/env.sh"
cd "$RUN/src"
cargo test --doc -p zerv
```

Pass: exit 0. The `rust-crate` step of `bake test -s` runs the same command.

## Gotchas

- `bake build` restores version `0.0.0` in the source tree when it ends, so the packed crate is `0.0.0`.
