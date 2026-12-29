<!-- managed by bakefile; run `bake mc view <path>` to see what you may edit -->

# Contributing

## Read first

- Read `CODING_STANDARDS.md` before writing code or reviewing a diff.
- Read `docs/agents/steering.md` before editing a Steering file or reviewing a diff to one.
- Read `docs/agents/pstack/comment-sicko.md` and `docs/agents/pstack/unslop.md` before reviewing a diff.
- Read `GLOSSARY-MAP.md` and the glossaries it lists before naming something new.
- Read `docs/adr/` before changing a decision already made.

## Setup and checks

- Install [mise](https://mise.jdx.dev/installing-mise.html), then the `bake` CLI: `mise trust` and `mise install` when the repo's mise config lists bakefile, else `mise use -g uv 'pipx:bakefile[extras=locked]'`. The alternative is `uv tool install "bakefile[locked]"`. [Set up a fresh clone](https://bakefile.wisl.dev/getting-started/installation#set-up-a-fresh-clone) has the details.
- Set up the repo: `bake setup-dev`, which needs only mise. `-s` also updates the machine's own packages (macOS only for now), and `-f` runs only the project steps, once the tools are installed.
- Quick automated checks (before you commit): `bake lint`.
- Automated checks (before you open a pull request): `bake test`. Leave `bake lint --all-tiers` to the pull request's CI. Run it locally only to reproduce a CI failure or when CI does not run it.
- Update tools and dependencies: `bake update`.
- Every other command: `bake --help`.

## Workflow

- Releases are cut from the `main` branch.
- CI gives each pull request a version with zerv.
- On a pull request from a fork, CI skips the generated jobs that deploy or write, such as `tag-pre-release`. A skipped job there is not a failure.
- A push to `main` runs CD: semantic-release cuts the next `vX.Y.Z` tag and a GitHub release when one is due.

## Tickets

Work is tracked as markdown files under `.tracker/`, committed to git. Read `docs/agents/issue-tracker.md` before reading or writing a spec or ticket.

## More to read

- Test the npm package: `bake test --no-tiers --include cargo-build --include bun-install --include npm-package`, then `bake smoke-js`. bun owns `nodejs/bun.lock`, and `bake lint` fails on an npm lockfile there.
- Regenerate `python/src/zerv/_generated.py` and `nodejs/src/generated.ts` from `zerv describe-args` with `bake codegen`; CI runs it with `--check`.
- Add a CLI flag: follow "Add a flag" in `docs/reference/architecture/cli.md`.
- `bake test` runs the quick tests only, without Docker: it skips the crate's integration tests in `rust/tests/`, its doc tests and coverage, its unit tests that need Docker return early, and Python tests marked `slow` are left out. CI runs every test, and `bake test --tier unit` does the same locally. `bake test --no-tiers --include rust-crate` runs only the crate's whole suite, with Docker, and writes `coverage/` (lcov, HTML, cobertura). To analyse it: `docs/reference/workflows/coverage.md`.
- Fresh-clone setup, what mise cannot supply and more commands: `docs/reference/workflows/commands.md`.
- Test without Docker: "Running without Docker" in `docs/reference/testing/overview.md`.
- Title a pull request as a [Conventional Commit](https://www.conventionalcommits.org/), `type(scope): subject` with the scope optional: CI checks the title, which becomes the commit on `main`.
- Release pipeline and semantic-release (maintainers): `docs/reference/workflows/cicd.md`. Every commit type merged to `main` cuts at least a patch release.
- Verify a release on every channel with the `verify-release` skill.
