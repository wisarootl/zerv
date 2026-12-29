# Testing Standards Overview

## Environment Variables

- `ZERV_TEST_NATIVE_GIT` (default `false`): use native Git instead of Docker Git. CI sets it to `true`.
- `ZERV_TEST_DOCKER` (default `true`): run the Docker-dependent tests.

## Configuration

Centralized config in `rust/src/config/env.rs`:

- Loads environment variables (`ZERV_TEST_NATIVE_GIT`, `ZERV_TEST_DOCKER`)
- Single source of truth for environment configuration

## Running Tests

```bash
# Run all tests, Docker tests included
cargo test

# Run one test: --exact needs the full module path
cargo test --lib config::env::tests::test_default_config -- --exact
cargo test --test integration integration_tests::help_flags::test_main_help_contains_examples -- --exact
```

## Running without Docker

`bake test` needs no Docker: its Rust unit tests use the host's `git`, and `NativeGit` ignores your global Git config. Docker-gated unit tests return early there and count as passed, so CI's Linux job can still find a failure in them. For the crate's whole suite, set both variables, for `cargo test` or the crate's step of `bake test`:

```bash
ZERV_TEST_DOCKER=false ZERV_TEST_NATIVE_GIT=true bake test --no-tiers --include rust-crate
```

`ZERV_TEST_DOCKER=false` alone is not enough: the Git test helpers still run Git in Docker until `ZERV_TEST_NATIVE_GIT=true` points them at the host's `git`. The Docker-gated tests return early and count as passed, so this run covers less than CI's Linux job.

## rstest Testing Framework

**STANDARD: Use rstest for all test fixture and parameterization needs.**

### rstest Fixtures (Not Helper Functions)

```rust
use rstest::{fixture, rstest};

#[fixture]
fn tier_1_fixture() -> ZervFixture {
    ZervFixture::new()
        .with_version(1, 0, 0)
}

#[rstest]
fn test_something(tier_1_fixture: ZervFixture) {
    let zerv_ron = tier_1_fixture.build().to_string();
    let output = TestCommand::run_with_stdin("version --source stdin", zerv_ron);
    assert_eq!(output, "1.0.0");
}
```

**Why fixtures are better**:

- Automatic injection by rstest
- Better test isolation
- Less boilerplate
- Can be combined with `#[case]` parameters

### rstest Parameterization

Use `#[case]` attributes for testing multiple variations of the same logic:

```rust
#[rstest]
#[case::semver("semver", "1.0.0")]
#[case::pep440("pep440", "1.0.0")]
#[case::zerv("zerv", "1.0.0")]
fn test_output_formats(#[case] format: &str, #[case] expected: &str) {
    let zerv_ron = ZervFixture::new()
        .with_version(1, 0, 0)
        .build()
        .to_string();

    let output = TestCommand::run_with_stdin(
        &format!("version --source stdin --output-format {}", format),
        zerv_ron,
    );

    assert_eq!(output, expected);
}
```

The `::name` syntax after `#[case]` provides descriptive test names in output.

### Test Organization with Modules

```rust
mod output_format_basic {
    //! Tests for basic format conversions (semver ↔ pep440 ↔ zerv)
    use super::*;

    #[rstest]
    #[case::semver("semver", "1.2.3")]
    #[case::pep440("pep440", "1.2.3")]
    fn test_format(#[case] format: &str, #[case] expected: &str) {
        // Test implementation
    }
}
```

**Module documentation**: Use `//!` inner doc comments to explain what each test module covers.

## Code Reuse Standards

**MANDATORY: Always check existing utilities before creating new ones.**

1. **Check `rust/src/test_utils/` first** before creating test utilities
2. **Reuse existing infrastructure**: `TestDir`, `GitOperations`, `GitRepoFixture`
3. **Use `get_git_impl()`** for environment-aware Git operations
4. **Prefer `GitOperations` trait methods** over direct Docker/Native calls
5. **Check behaviour with a test on an isolated fixture**, run through `cargo test` or `bake test`, never with an ad-hoc Git repo or test script
