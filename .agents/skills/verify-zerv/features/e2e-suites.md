# Repo test suites

## Sub-features

- The Rust integration suite, the Python suite and the Node suite, each run with the installed binary.

## How to get to it (user POV)

A maintainer runs `bake test -s`, which tests the checkout's own build. These recipes put the installed binary in its place.

## Driving it with the test runners

Python, with the wheel installed in its own venv:

```bash
. "$RUN/env.sh"
uv venv --quiet --clear "$RUN/pytest"
uv pip install --quiet --python "$RUN/pytest/bin/python" "$WHEEL" pytest
cd "$RUN/src/python"
"$RUN/pytest/bin/python" -c 'import zerv; print(zerv.__file__)'
"$RUN/pytest/bin/python" -m pytest tests --noconftest -q
```

Node:

```bash
. "$RUN/env.sh"
cd "$RUN/src/nodejs"
ZERV_BIN="$ZERV" node --test "tests/**/*.test.ts"
```

Rust, where the compiled suite runs the file cargo built it beside, so the installed binary replaces that file:

```bash
. "$RUN/env.sh"
cd "$RUN/src"
suite=$(cargo test --release --test integration --no-run --message-format=json | jq -r 'select(.target.name == "integration") | .executable // empty')
cp "$ZERV" target/release/zerv
(cd rust && ZERV_TEST_NATIVE_GIT=true ZERV_TEST_DOCKER=false "$suite")
cmp "$ZERV" target/release/zerv
```

Pass: no failed test in any suite, the Python module path is under `$RUN/pytest/`, and `cmp` prints nothing: cargo did not rebuild over the installed binary.

## Gotchas

- `--noconftest` is needed: `python/tests/conftest.py` replaces the venv's `zerv` with the checkout's build.
- The Node tests import `zerv-version` from the source tree's own `dist/`, so they prove the binary; `npm.md` proves the package.
- Run the compiled Rust suite directly: `cargo test` could rebuild `target/release/zerv` over the installed binary.
- `ZERV_TEST_DOCKER=false` makes the Docker-gated tests return early, and they still count as passed.
