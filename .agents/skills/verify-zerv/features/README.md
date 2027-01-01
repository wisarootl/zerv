# Feature map

One file per feature. `drive` means run the file's recipe; `not covered` gives the reason. The suites in `e2e-suites.md` hold more cases of the CLI and the Python functions, against the installed binary.

| Feature                                 | Sub-feature                                            | Coverage                                                                                 |
| --------------------------------------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| [Repo test suites](e2e-suites.md)       | Rust, Python and Node suites                           | drive                                                                                    |
|                                         | Docker-gated Rust tests                                | not covered: they run in CI (`test.yml`)                                                 |
| [Wheel install](wheel.md)               | `uv tool install`, `uvx`, `pip install`                | drive                                                                                    |
|                                         | `python -m zerv`, the Python functions                 | drive                                                                                    |
|                                         | Wheels of other platforms, the sdist                   | not covered: a cross build per target is slow; `verify-release` checks the published set |
| [CLI](cli.md)                           | `version` and `flow` in each output format             | drive                                                                                    |
|                                         | `render`, `check`, a pipe between commands             | drive                                                                                    |
|                                         | Colour on a terminal, none in a pipe or `NO_COLOR`     | drive                                                                                    |
|                                         | A pipe that stays open, `source = "stdin"` in a config | drive; the wheel, npm and crate files drive the open pipe too                            |
| [npm package](npm.md)                   | `npx zerv` and the JS functions from a local pack      | drive                                                                                    |
|                                         | Platform packages of other hosts                       | not covered: their binaries are not built here; `verify-release` checks them             |
| [install.sh](install-sh.md)             | Latest release, named version, each failure            | drive                                                                                    |
|                                         | A link or directory in the way, the rate limit, `sh`   | not driven: `tests/unit/scripts/test_install.py` runs in CI                              |
|                                         | Linux and Windows                                      | not covered: needs those hosts; `verify-release` runs it in containers                   |
| [Rust crate](crate.md)                  | The packed crate as a library dependency               | drive                                                                                    |
|                                         | The examples in the API docs                           | drive                                                                                    |
|                                         | `cargo binstall`                                       | not covered: it fetches a published release; `verify-release` checks it                  |
| [Shared workflows](shared-workflows.md) | What callers see, compared with `main`                 | drive                                                                                    |
|                                         | The nine with a test                                   | drive: read the test results of the head commit                                          |
|                                         | `shared-zerv-versioning.yml`, `shared-create-tags.yml` | not covered: they have no test                                                           |
