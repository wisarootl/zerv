from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from typing import Literal, NamedTuple

from zerv._errors import ERROR_FORMAT_ENV, ERROR_FORMAT_JSON, parse_error, strip_error_line
from zerv._find_zerv import find_zerv_bin

FlagKind = Literal["switch", "value", "optional_value", "repeated"]


class Flag(NamedTuple):
    flag: str
    kind: FlagKind


def build_args(
    command: str,
    flags: Mapping[str, Flag],
    positionals: Sequence[str],
    options: Mapping[str, object],
) -> list[str]:
    args = [command]
    for name, value in options.items():
        if value is None or value is False:
            continue

        flag, kind = flags[name]
        if kind == "switch" or (kind == "optional_value" and value is True):
            args.append(flag)
        elif kind == "repeated":
            items = [value]
            if isinstance(value, Sequence) and not isinstance(value, str):
                items = list(value)
            for item in items:
                args.append(f"{flag}={item}")
        else:
            args.append(f"{flag}={value}")

    if positionals:
        # `--` keeps a version like "-1.2.3" from being read as a flag
        args.extend(["--", *positionals])
    return args


def run_subcommand(
    command: str,
    flags: Mapping[str, Flag],
    *,
    positionals: Sequence[str] = (),
    options: Mapping[str, object],
    stdin: str | None = None,
) -> str:
    if stdin is not None and options.get("source") is None:
        options = {**options, "source": "stdin"}
    return _run_zerv_command(
        build_args(command, flags, positionals, options),
        stdin=stdin,
        forward_logs=bool(options.get("verbose")),
    )


def _run_zerv_command(
    args: list[str], stdin: str | None = None, *, forward_logs: bool = False
) -> str:
    zerv_bin = find_zerv_bin()
    result = subprocess.run(
        [zerv_bin, *args],
        input=stdin or "",
        capture_output=True,
        text=True,
        check=False,
        # NO_COLOR beats an inherited CLICOLOR_FORCE: callers get text without escape codes
        env={**os.environ, ERROR_FORMAT_ENV: ERROR_FORMAT_JSON, "NO_COLOR": "1"},
    )
    if forward_logs:
        sys.stderr.write(strip_error_line(result.stderr))
    if result.returncode != 0:
        raise parse_error(result.stderr)
    return result.stdout.strip()
