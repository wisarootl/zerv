# Docs examples and their tests

Every code example in `README.md` and the site pages (`docs/site/**/*.mdx`) that shows zerv's output has a test whose output it matches exactly: version numbers, branch names, hash length, arguments and formatting. A commit hash or timestamp value is illustrative. Workflow YAML and release config examples have no test.

## Order of work

Change the test first, run it, then copy its output into the example. When the test moved or was renamed, update the comment.

## The comment

Put it right after the code block or section it covers, with the full test path and the test function.

In Markdown:

```html
<!-- Corresponding test: rust/tests/integration_tests/flow/docs/quick_start.rs:test_quick_start_documentation_examples -->
```

In `.mdx`, which rejects HTML comments, the same text goes in a JSX comment on one line: `{/* Corresponding test: <path>:<test_fn> */}`.

## Where the test goes

- An example a test already covers: point at that test, wherever it lives.
- A README example of a command: `rust/tests/integration_tests/<command>/docs/` (`flow/`, `version/`). Config file examples: `rust/tests/integration_tests/config_file/`.
- An example only a site page has: `rust/tests/integration_tests/docs/`, one file per page.
- A Python API example: `python/tests/`. A JavaScript one: `nodejs/tests/docs.test.ts`.
- A `zerv flow` example: assert it on a real git repo (`GitRepoFixture`), not `TestScenario` or `--source stdin`, which choose the schema from their input before `flow` runs and can print what real git never does.
