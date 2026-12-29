# CI/CD

The workflows in `.github/workflows/` are the source for jobs and their order. This page holds what they do not say.

## Checks

- `test.yml` runs the Rust, Python and npm tests, and uploads coverage and the Sonar scan. Every OS uses native Git; only Linux runs the Docker tests, so a Docker-gated test that passes on macOS or Windows did nothing.
- `pre-commit.yml` runs the pre-commit hooks and the slow lint. It runs no tests.
- `security.yml` runs the security scans.

GitHub never overwrites a cache key, so a cache that must save on every run ends its key in `run_id` and `run_attempt`, and `restore-keys` finds the last one. In `test.yml` the cargo cache restores and saves in separate steps, the save with `if: always()`, so a failed test keeps the compiled code. Installs that are fast to repeat (uv, bun) use one `actions/cache` step.

## What publishes when

- **Every CI run on a pull request from this repo, and every CD release**: `deploy-local-npm`, the Rehearsal. It does not gate `deploy-npm`, so read its result yourself.
- **A pull request with the `pre-release` label**: TestPyPI, from any branch of this repo.
- **A release candidate** (that label, on a `release/*`, `beta/*` or `develop` branch): also a real prerelease on PyPI, npm and crates.io, and a prerelease git tag (`tag-pre-release` in `ci.yml`). Every other pull request only dry-runs the crate.
- **A pull request from a fork**: nothing is published or tagged, and no coverage goes to Codecov. The jobs that need this repo's write access or identity are skipped.
- **A push to `main` that cuts a release**: every channel. `deploy-crates` waits for `deploy-github-release`, so a failure there leaves crates.io a version behind.

When any step of the `deploy-test-pypi` job fails, the job shows red but the run stays green, since TestPyPI is not reliable. A failed deploy to any other registry fails the run.

## The GitHub release starts as a draft

semantic-release pushes the tag and creates the GitHub release as a draft (`draftRelease` in `.releaserc.mjs`). `deploy-github-release` uploads the binaries to it, then publishes it. Until then `releases/latest`, which `scripts/install.sh` reads, stays on the previous release.

- **A build or the upload fails**: the release stays a draft. Re-run the failed jobs to publish it.
- **A draft published after a newer release**: it does not become Latest.
- **A prerelease deployed by hand**: it never becomes Latest.
- **A redeploy of a public release**: it replaces the files and leaves Latest alone.

## npm dist-tags

npm versions get the dist-tag `latest` for a release and `pre-release` for a prerelease.

## npm trusted publishing

No npm token is stored. Each of the 9 packages trusts this repo in its settings on npmjs.com:

- GitHub owner `wislertt` (the npm user is `wisl`), repo `zerv`, no environment, allowed action `npm publish`.
- Two workflows, `ci.yml` and `cd.yml`. npm checks the calling workflow, so do not trust `deploy-npm.yml`.
- The publishing job runs on a GitHub-hosted runner. npm refuses trusted publishing from a self-hosted one.

npm has no branch field, so the job's `if:` is the only gate on a publish from a pull request.

To add a package:

1. Publish a Placeholder by hand with `npm publish --access public`. npm configures trust only for a package that exists.
2. Configure trust for both workflows. A new configuration must publish successfully within 2 days.
3. Deprecate the Placeholder, and turn on "Require two-factor authentication and disallow bypass 2fa tokens". Trusted publishing keeps working.

## npm serves a version late

npm accepts a publish with `202` and serves it minutes later, out of order. So the deploy waits until npm serves every Platform package before it uploads the Main package (a lookup every 10 seconds, for at most 600 seconds), or an install in between would miss its binary. Pass `--prefer-online` to `npm view`, or its cache answers with an old 404.

A re-run of a failed upload skips the versions npm already serves. A published version number can never be used again.
