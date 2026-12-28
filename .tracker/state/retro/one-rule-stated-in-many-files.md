# One rule or message is stated in many files, with no check

- **Repeated work**: two changes were spread by grep, and no check compares the copies. The rule for when stdin is read is in `rust/src/cli/common/args/input.rs`, `scripts/bakefile/codegen/model.py`, four pages of `docs/site/`, `docs/reference/architecture/cli.md` and `.agents/skills/verify-zerv/features/cli.md`. The `VcsNotFound` text of `rust/src/vcs/mod.rs` is in two pages of `docs/site/` and in the Rust, Python and Node tests.

Seen: 2026-12-22
Seen: 2026-12-22
