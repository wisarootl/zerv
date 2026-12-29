# Retro fixes

One line per fix: its number, the fix and how the next retro sees it held.

- 1: `zerv flow` docs examples are asserted on real git (`docs/reference/documentation-maintenance.md`). Held if no debrief reports a docs example that differs from real git.
- 2: the docs say which examples have no test (same file). Held if there is no `Stale steering` line on its first paragraph.
- 3: `rust-toolchain.toml` says to run `mise lock rust` after a change. Held if no debrief or CI failure reports "is not in the lockfile" after a hand-made Rust bump.
- 4: the docs pin the shared workflows at `@v1` (`docs/site/cicd/github-actions.mdx`, `docs/site/cicd/semantic-release.mdx`). Held if no debrief reports a stale version pin in the docs.
