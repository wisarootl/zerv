# Numbers in docs diagrams have no check

- **Automated checks**: `examples_guard.rs` checks a branch number only on a line with build context, so numbers in the mermaid diagrams of `docs/site/concepts/flow.mdx` and in `docs/site/library/rust.mdx` are unchecked. Proposed fix: check each diagram number against the diagram's branch names.

Seen: 2026-12-23
Seen: 2026-12-24
