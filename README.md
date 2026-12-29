[![tests](https://img.shields.io/github/actions/workflow/status/wislertt/zerv/cd.yml?branch=main&label=tests&logo=github)](https://github.com/wislertt/zerv/actions/workflows/cd.yml)
[![release](https://img.shields.io/github/actions/workflow/status/wislertt/zerv/cd.yml?branch=main&label=release&logo=github)](https://github.com/wislertt/zerv/actions/workflows/cd.yml)
[![quality-gate-status](https://sonarcloud.io/api/project_badges/measure?project=wislertt_zerv&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=wislertt_zerv)
[![security-rating](https://sonarcloud.io/api/project_badges/measure?project=wislertt_zerv&metric=security_rating)](https://sonarcloud.io/summary/new_code?id=wislertt_zerv)
[![vulnerabilities](https://sonarcloud.io/api/project_badges/measure?project=wislertt_zerv&metric=vulnerabilities)](https://sonarcloud.io/summary/new_code?id=wislertt_zerv)
[![codecov](https://codecov.io/gh/wislertt/zerv/graph/badge.svg?token=549GL6LQBX)](https://codecov.io/gh/wislertt/zerv)
[![ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json&color=green)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ty/main/assets/badge/v0.json&color=green)](https://github.com/astral-sh/ty)
[![crates.io](https://img.shields.io/crates/v/zerv?color=green)](https://crates.io/crates/zerv)
[![pypi](https://img.shields.io/pypi/v/zerv-version.svg?color=blue)](https://pypi.python.org/pypi/zerv-version)
[![status](https://img.shields.io/pypi/status/zerv-version)](https://pypi.python.org/pypi/zerv-version)
[![license](https://img.shields.io/pypi/l/zerv-version)](https://pypi.python.org/pypi/zerv-version)
[![downloads](https://static.pepy.tech/personalized-badge/zerv-version?period=total&units=international_system&left_color=grey&right_color=blue&left_text=pypi%20downloads)](https://pepy.tech/projects/zerv-version)
[![python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue?logo=python)](https://github.com/wislertt/zerv/)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://cdn.jsdelivr.net/gh/wislertt/zerv@main/docs/site/img/brand/zerv-lockup-dark.svg">
    <img src="https://cdn.jsdelivr.net/gh/wislertt/zerv@main/docs/site/img/brand/zerv-lockup.svg" width="360" alt="zerv logo">
  </picture>
</p>

# zerv

Dynamic versioning from git. Every commit gets its version. Keep semantic-release on main. Let zerv prerelease every other branch.

Documentation: **[zerv.wisl.dev](https://zerv.wisl.dev)**

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/wislertt/zerv@main/docs/site/img/preview/zerv-preview.gif" width="720" alt="zerv flow on tagged main, develop, a feature branch, and a dirty working directory">
</p>

## Why zerv?

- **Runs next to [semantic-release](https://zerv.wisl.dev/cicd/semantic-release)** - semantic-release decides releases on main; zerv versions every other build: any commit on any branch, even with uncommitted changes. No build is ever unversioned.
- **Two modes** - [`zerv flow`](https://zerv.wisl.dev/concepts/flow) automates pre-release management from Git branch patterns; [`zerv version`](https://zerv.wisl.dev/concepts/version) gives full manual control with schemas, overrides, and templates.
- **Any output format** - SemVer, PEP440, CalVer, or [Tera templates](https://zerv.wisl.dev/concepts/formats-and-templates). Generate every format your pipelines need from a single ZERV RON payload.

See how zerv compares to semantic-release, setuptools-scm, dunamai, and `git describe` in [Why zerv](https://zerv.wisl.dev/getting-started/why-zerv).

## Installation

```bash
# Python (uv) - Recommended
uv tool install zerv-version

# Python (pip)
pip install zerv-version

# Node (npm)
npm install zerv-version

# Rust (cargo)
cargo install zerv

# Installation script (latest, or `bash -s vX.X.X` for a specific version)
curl -sSL https://raw.githubusercontent.com/wislertt/zerv/main/scripts/install.sh | bash

# Pre-built binaries
# https://github.com/wislertt/zerv/releases
```

The PyPI wheel also exposes a [Python binding](https://zerv.wisl.dev/getting-started/installation#use-from-python): `import zerv`.
The npm package also exposes a [JavaScript and TypeScript API](https://zerv.wisl.dev/library/javascript): `import { version } from "zerv-version"`.

## Quick Start

**Version any Git state**: `zerv flow` generates meaningful SemVer versions from any Git state, no manual configuration required.

```bash
# The current branch determines the output
zerv flow
# → 1.0.0 (at the v1.0.0 tag)
# → 1.0.1-rc.1.post.3 (on release branch with pre-release tag)
# → 1.0.1-beta.1.post.3+develop.3.gf297dd0 (on develop branch)
# → 1.0.1-alpha.59394.post.1+feature.new.auth.1.g4e9af24 (on feature branch)
# → 1.0.1-alpha.17015.post.1.dev.1764382150+feature.dirty.work.1.g54c499a (on dirty feature branch)
```

<!-- Corresponding test: rust/tests/integration_tests/flow/docs/quick_start.rs:test_quick_start_documentation_examples -->

Fan one ZERV RON payload out to every format your pipelines need in the [quickstart](https://zerv.wisl.dev/getting-started/quickstart).

## Documentation

Full documentation lives at [zerv.wisl.dev](https://zerv.wisl.dev):

- [Why zerv](https://zerv.wisl.dev/getting-started/why-zerv) - positioning vs semantic-release, setuptools-scm, dunamai, `git describe`
- [Quickstart](https://zerv.wisl.dev/getting-started/quickstart) - one ZERV RON payload to every format
- [Concepts](https://zerv.wisl.dev/concepts/flow) - flow, version, schema system, formats and templates, config file
- [CI/CD](https://zerv.wisl.dev/cicd/github-actions) - GitHub Actions usage, coexisting with semantic-release
- [CLI reference](https://zerv.wisl.dev/cli/zerv) - `zerv version`, `zerv flow`, `zerv check`, `zerv render`
- [Python binding](https://zerv.wisl.dev/getting-started/installation#use-from-python) - `import zerv` from the PyPI wheel
- [JavaScript and TypeScript API](https://zerv.wisl.dev/library/javascript) - async and sync calls from the npm package
- [Troubleshooting](https://zerv.wisl.dev/troubleshooting)

## Development

Install [mise](https://mise.jdx.dev/installing-mise.html), git and a C compiler first, and [activate mise](https://mise.jdx.dev/getting-started.html) in your shell so that it finds `bake`. [Development Setup](/docs/reference/workflows/commands.md#development-setup) covers running `bake` without activation, what mise cannot supply and testing without Docker.

```bash
git clone https://github.com/wislertt/zerv.git
cd zerv

mise trust            # .mise.toml has settings, so mise asks for trust
mise install          # Rust, bake and the other tools listed in .mise.toml
bake setup-dev        # Dependencies and pre-commit hooks

bake test             # Quick tests, without Docker or the crate's integration and doc tests
bake test -s          # Every test, with coverage, needs Docker running
bake test --plan      # The test steps and their tiers
bake lint             # Formatting and the fast checks
bake lint --all-tiers # Adds clippy and the link checks, run before a pull request
bake codegen          # Regenerate the Python and TypeScript wrappers from the CLI arguments
bake docs             # Local Mintlify docs dev server
```

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](/CONTRIBUTING.md): setup, the checks to run before a pull request, and how releases are cut.

## Author

Wisaroot Lertthaweedech – [wisl.dev](https://wisl.dev)

## License

Licensed under the Apache License 2.0. See [LICENSE](/LICENSE) for the full text.

The wordmark in `docs/site/img/brand/` uses outlined paths from [Sora](https://fonts.google.com/specimen/Sora), licensed under the [SIL Open Font License 1.1](https://openfontlicense.org/open-font-license-official-text/).
