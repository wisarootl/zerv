# One folder per language, driven by one root Bakebook

zerv ships one Rust core three ways: a crate on crates.io, a wheel on PyPI and a package on npm. Each gets its own top-level folder with the same inner shape: `rust/` (`Cargo.toml`, `src/`, `tests/`), `python/` (`pyproject.toml`, `src/zerv/`, `tests/`) and `nodejs/` (`package.json`, `src/`, `tests/`). The root holds only repo-wide things: a virtual Cargo workspace (`members = ["rust"]`) so `Cargo.lock` and `target/` stay shared, a non-published `pyproject.toml` that is the environment for bakefile itself and a uv workspace root for `python/`, plus docs, CI and tooling. The JS package uses bun as package manager, with no root `package.json`, and its tests run on Node because that is what users run.

The repo keeps a single root `bakefile.py` whose Bakebook inherits `RustSpace`, `PythonSpace` and `BunSpace`. Each Space is pointed at its folder through bakelib's Project folders (`rust_project_dir`, `python_project_dir`, `node_project_dir`). zerv-specific commands live as mixins in `scripts/bakefile/mixins/` (not `bake`, which would shadow the bake import package), so `bakefile.py` only composes them.

## Considered Options

- **Everything at the root (sentry-cli):** no moves, but Rust, Python and npm files share one folder, so a reader cannot tell which files belong to which package, and the crate needs a long exclude list to keep the others out of crates.io.
- **Core at the root, wrapper folders beside it (git-cliff `pypi/` + `npm/`):** fewer moves, but Rust is shaped differently from the other two, and the user asked for one consistent shape.
- **Folder names:** in 9 repos that ship one Rust core to crates.io, PyPI and npm, `nodejs/` was the most common JS folder name (lancedb, opendal), against `node/`, `npm/<pkg>/`, `javascript/` and `js/`. `npm/` is mostly used for generated per-platform packages, not the main package. lancedb's `nodejs/` holds handwritten TypeScript.
- **A root MetaBakebook with one Non-root bakebook per folder:** tried in a proof of concept (2026-12-07). Each folder ran well on its own, but the root lost what inheriting the Spaces gives for free. Generated CI had empty cache paths, `hashFiles('')`, no install step and no Python matrix. `_get_consistent_version` failed on the virtual root `Cargo.toml`. `bake test` and `bake lint` did not fan out without hand-written steps, flags such as `--tier` did not pass through, and each folder repeated setup-dev's platform and tool steps.
- **One root Bakebook with a project dir per Space (chosen):** tried in a second proof of concept the same day. `bake lint` and `bake test` passed, and generated CI, `.gitignore` and the version check across Rust, Python and npm came out right once the paths were. It took about 270 lines of subclasses, half of them copies of bakelib method bodies where bakelib has no hook yet. `bake test` timing matched the MetaBakebook version (about 3.7 s warm).

## Consequences

- zerv relies on bakelib for a `cwd=` on lint steps, a Project folder per Space, lockfile lookup that walks up to the workspace root and a `package.json` version source (bakefile `>=0.0.103b1.post1`).
- A Space linting `python/` no longer sees the root Python files (`bakefile.py`, `scripts/`, `tests/`), so the root adds its own lint step for them.
- Commands with the same name in two Spaces collide in one Bakebook (`build` resolves to one of them), so zerv names its own commands per language where that matters.
- The crate publishes from an allowlist (`include`), like clap, so crates.io gets only `src/`, `Cargo.toml`, `Cargo.lock`, `README.md` and `LICENSE` (a symlink to the root file).
