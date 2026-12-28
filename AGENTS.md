<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# AGENTS.md

Zerv is a dynamic versioning CLI in Rust that generates a version for any commit from git (SemVer, PEP440, CalVer), shipped as a crate, a Python wheel and an npm package. The crate lives in `rust/`, but the root `Cargo.toml` is a virtual workspace, so run cargo and `bake` from the root. The npm package in `nodejs/` installs and runs its scripts with bun, and its tests run on Node.

## Commands

- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake test`. Leave `bake lint --all-tiers` to the pull request's CI. Run it locally only to reproduce a CI failure or when CI does not run it.
- Read `CONTRIBUTING.md` before running any other command.

## Read before

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file.
- Read `docs/reference/architecture/pipeline.md`, `docs/reference/architecture/modules.md` and `docs/reference/architecture/cli.md` before changing the pipeline, the module layout or the CLI.
- Read `docs/reference/standards/code-style.md`, `docs/reference/standards/error-handling.md`, `docs/reference/standards/logging.md` and `docs/reference/standards/constants.md` before writing or reviewing Rust code.
- Read `docs/reference/testing/overview.md`, `docs/reference/testing/unit-tests.md` and `docs/reference/testing/integration-tests.md` before writing or changing a test, or checking behaviour by hand.
- Read `docs/reference/documentation-maintenance.md` before adding or changing a code example in `README.md` or the docs.

## Rules

- During work, run only the related test: `cargo +nightly test --lib <name>` or `cargo +nightly test --test integration -- <filter>`.
- Run `bake -c lint test` once per milestone, captured as `bake -c lint test > /tmp/zerv_bake.log 2>&1; echo "EXIT=$?"`, and grep that log instead of running it again.
- Use GitHub Issues on `wislertt/zerv` only when the maintainer asks for one.

## Agent skills

- **Issue tracker**: local markdown in `.tracker/`, committed. Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket.
- **Triage labels**: canonical names, unchanged. Read `docs/agents/triage-labels.md` before labelling a ticket.
- **Domain docs**: multi-context. Read `docs/agents/domain.md` before naming a new class, command, option or step, or exploring code.
- **Debrief**: every session that changes the repo writes one before it reports its work done, unless it has no fact to report. Read `docs/agents/debrief.md` before writing it.
- **Retro**: read "Running a retro" in `docs/agents/steering.md` before acting on "run retro", and follow it. When the `retro` skill is installed, first open its skill file and do its step 1 (load `writing-for-agents`). "Running a retro" replaces its steps 2 to 4. Without the skill, follow "Running a retro" alone.
