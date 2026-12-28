# CLI

`zerv --help` and `zerv <command> --help` list the commands, options and defaults. This page holds how they fit together.

- `zerv version` computes a version from the source and the options.
- `zerv flow` wraps `zerv version` and works out the prerelease part from the branch.
- `zerv check` validates a version string.
- `zerv render` converts or reformats a version string.

`--source` decides where the version data comes from:

- `git` reads the repository.
- `stdin` reads Zerv RON, and is the only source that reads standard input.
- `none` reads nothing. The override options give all the data.

`--schema` takes a preset name from `rust/src/schema/names.rs`, and `--schema-ron` a custom schema.

## Add a flag

1. Add the clap field under `rust/src/cli/<command>/args/`, or `rust/src/cli/common/args/` when commands share it. A `flow` flag that `version` must receive also goes through `rust/src/cli/flow/args/version_args.rs`.
2. Add its id to `arg_ids` in `rust/src/utils/constants.rs`. When zerv, not clap, checks a fixed set of values, list them in `validated_values` in `rust/src/cli/describe_args.rs`.
3. Add the field to the command's options struct and `*_argv` function in `rust/src/api/mod.rs`, and to its `every_*_option` function in `rust/src/api/parity_tests.rs`, which fails until both cover every flag.
4. Run `bake codegen`, which regenerates the Python and TypeScript wrappers. A wrapper name that differs from the flag goes in `scripts/bakefile/codegen/overrides.py`.
5. Test all three suites: `rust/tests/integration_tests/<command>/`, `python/tests/test_<command>.py` and `nodejs/tests/<command>.test.ts`.
6. Document it on `docs/site/cli/<command>.mdx`, with a test as `docs/reference/documentation-maintenance.md` says.
