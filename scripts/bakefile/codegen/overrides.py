"""Names that differ from what the codegen derives from `zerv describe-args`.

Every entry is a public name a wrapper already ships; removing one renames a public option.
"""

from __future__ import annotations

# arg id -> option name (snake_case; JS derives camelCase from it)
OPTION_NAMES: dict[str, str] = {
    "directory": "repo_path",
}

# (command, arg id) -> name of the string-union type of its allowed values
VALUE_TYPE_NAMES: dict[tuple[str, str], str] = {
    ("version", "pre_release_label"): "VersionPreReleaseLabel",
    ("version", "schema"): "SchemaPreset",
    ("flow", "pre_release_label"): "PreReleaseLabel",
    ("flow", "post_mode"): "FlowPostMode",
    ("flow", "schema"): "StandardSchema",
    ("check", "format"): "CheckFormat",
}
