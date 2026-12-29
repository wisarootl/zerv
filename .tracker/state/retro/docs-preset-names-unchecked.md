# Preset names in the docs are checked on one page only

- **Automated checks**: only the unknown-schema page's preset names are tested. Proposed fix: `examples_guard.rs` checks every `--schema <name>` in `README.md` and `docs/site/`.

Seen: 2026-12-23
