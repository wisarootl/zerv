# Essential Commands

## Development Setup

[mise](https://mise.jdx.dev/installing-mise.html) installs `bake` and the other tools listed in `.mise.toml`. In a fresh clone:

```bash
mise trust      # .mise.toml has [settings], so read it, then trust it
mise install    # installs Rust, bake and the other listed tools
bake setup-dev  # installs the dependencies and the pre-commit hooks
```

To run `bake` by name, [activate mise](https://mise.jdx.dev/getting-started.html) or put its shims on `PATH`. Without either, run `mise exec -- bake <command>`.

| Command             | Runs                                                                               |
| ------------------- | ---------------------------------------------------------------------------------- |
| `bake setup-dev`    | the tool steps and the project steps                                               |
| `bake setup-dev -f` | the project steps only, for when the tools are already installed                   |
| `bake setup-dev -s` | also the platform steps: Homebrew installs mise and upgrades packages (macOS only) |

`bake setup-dev --plan` lists the steps. Its project steps include `clean`, which removes gitignored files other than the default excludes.

mise does not supply:

- git, to clone the repo.
- A C compiler, before `mise install`: cargo-built tools such as `cargo-sort` fail without one.
- Docker, for the Docker tests in `bake test --tier unit`. To run without it, see [Running without Docker](../testing/overview.md#running-without-docker).
- `libatomic1` on a minimal Linux such as a bare Debian image: the node that mise installs needs it. Install it with the system's package manager.

## Testing

```bash
bake test       # Quick tests: Rust unit tests with native Git, Python, npm and bakefile tests
bake test --tier unit  # Every test: the crate's whole suite with Docker and coverage, Python, npm and bakefile tests
bake test --no-tiers --include rust-crate  # The crate's whole suite only
```

**Coverage Analysis**: See @docs/reference/workflows/coverage.md for detailed coverage workflow

## Code Quality

```bash
bake lint       # Formatting and the fast checks, without clippy
bake lint --all-tiers  # Adds clippy and the online and docs link checks
bake update     # Update mise's tools, Rust, dependencies and managed files
bake update -f  # Project only: dependencies and managed files
bake update -s  # Adds Homebrew's packages (macOS only)
bake codegen    # Regenerate python/src/zerv/_generated.py and nodejs/src/generated.ts (CI runs --check)
```
