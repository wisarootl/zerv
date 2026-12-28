"""Language-neutral model of the CLI arguments, built from `zerv describe-args` JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from scripts.bakefile.codegen.overrides import OPTION_NAMES, VALUE_TYPE_NAMES

ValueType = Literal["boolean", "integer", "string"]
FlagKind = Literal["switch", "value", "optional_value", "repeated"]

SOURCE_ARG = "source"
STDIN_OPTION = "stdin"
STDIN_HELP = 'Zerv RON piped to the command. Without a source, giving it sets source to "stdin".'


@dataclass(frozen=True)
class Option:
    name: str
    flag: str | None
    value_type: ValueType
    templated: bool
    kind: FlagKind
    allowed_values: tuple[str, ...] | None
    values_type_name: str | None
    help: str
    positional: bool
    from_stdin: bool = False


@dataclass(frozen=True)
class Command:
    name: str
    about: str
    positionals: tuple[Option, ...]
    options: tuple[Option, ...]

    @property
    def accepts_stdin(self) -> bool:
        return any(option.from_stdin for option in self.options)


@dataclass(frozen=True)
class ValuesType:
    name: str
    values: tuple[str, ...]


@dataclass(frozen=True)
class Model:
    commands: tuple[Command, ...]
    values_types: tuple[ValuesType, ...]


def pascal_case(snake: str) -> str:
    return "".join(part.capitalize() for part in snake.split("_"))


def camel_case(snake: str) -> str:
    head, *rest = snake.split("_")
    return head + "".join(part.capitalize() for part in rest)


def _flag_kind(arg: dict[str, Any]) -> FlagKind:
    if not arg["takes_value"]:
        return "switch"
    if arg["repeatable"]:
        return "repeated"
    if arg["optional_value"]:
        return "optional_value"
    return "value"


def _flag(arg: dict[str, Any]) -> str | None:
    if arg["long"]:
        return f"--{arg['long']}"
    if arg["short"]:
        return f"-{arg['short']}"
    return None


class _ValuesTypeNamer:
    def __init__(self) -> None:
        self.by_values: dict[tuple[str, ...], str] = {}
        self.by_name: dict[str, tuple[str, ...]] = {}

    def name(self, command: str, arg_id: str, values: tuple[str, ...]) -> str:
        override = VALUE_TYPE_NAMES.get((command, arg_id))
        if override is None and values in self.by_values:
            return self.by_values[values]

        name = override or pascal_case(arg_id)
        if self.by_name.get(name, values) != values:
            name = pascal_case(f"{command}_{arg_id}")
        if self.by_name.get(name, values) != values:
            raise ValueError(f"Type name {name!r} is used for two different value sets")

        self.by_name[name] = values
        self.by_values.setdefault(values, name)
        return name

    def types(self) -> tuple[ValuesType, ...]:
        return tuple(ValuesType(name, values) for name, values in self.by_name.items())


def _option(command: str, arg: dict[str, Any], namer: _ValuesTypeNamer) -> Option:
    values = tuple(arg["allowed_values"]) if arg["allowed_values"] else None
    return Option(
        name=OPTION_NAMES.get(arg["id"], arg["id"]),
        flag=_flag(arg),
        value_type=arg["value_type"],
        templated=arg["templated"],
        kind=_flag_kind(arg),
        allowed_values=values,
        values_type_name=namer.name(command, arg["id"], values) if values else None,
        help=(arg["help"] or "").strip(),
        positional=arg["positional"],
    )


def _stdin_option() -> Option:
    return Option(
        name=STDIN_OPTION,
        flag=None,
        value_type="string",
        templated=False,
        kind="value",
        allowed_values=None,
        values_type_name=None,
        help=STDIN_HELP,
        positional=False,
        from_stdin=True,
    )


def _command(raw: dict[str, Any], namer: _ValuesTypeNamer) -> Command:
    name = raw["name"]
    positionals = []
    options = []
    for arg in raw["args"]:
        option = _option(name, arg, namer)
        (positionals if option.positional else options).append(option)
        if arg["id"] == SOURCE_ARG:
            options.append(_stdin_option())

    return Command(
        name=name,
        about=(raw["about"] or "").strip(),
        positionals=tuple(positionals),
        options=tuple(options),
    )


def load_model(describe_args_json: str) -> Model:
    raw = json.loads(describe_args_json)
    namer = _ValuesTypeNamer()
    commands = tuple(_command(command, namer) for command in raw["commands"])
    return Model(commands=commands, values_types=namer.types())
