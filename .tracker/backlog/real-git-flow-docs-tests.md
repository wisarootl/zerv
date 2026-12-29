# Assert the `zerv flow` docs examples on real git

Status: needs-triage

Move the tests in `rust/tests/integration_tests/flow/docs/` from `TestScenario` to `GitRepoFixture`, then delete `test_utils.rs` and the `TestScenario` words in `docs/reference/documentation-maintenance.md`.

Why: `TestScenario` chooses the schema from its input before `flow` runs, so a test can pass on output real git never prints.

Cost: real-git tests are Docker-gated, so these examples would no longer be checked without Docker (the quick `bake test` already skips integration tests).
