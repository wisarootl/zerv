"""Helpers both emitters share: the option-to-type mapping and help-text trimming."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from scripts.bakefile.codegen.model import Option


@dataclass(frozen=True)
class TypeSyntax:
    """How one target language spells the types an option can take."""

    boolean: str
    integer: str
    templated_integer: str
    string: str
    templated_values: Callable[[str], str]
    repeated: Callable[[str], str]
    optional_value: Callable[[str], str]


def option_type(option: Option, syntax: TypeSyntax) -> str:
    base = _base_type(option, syntax)
    if option.kind == "repeated":
        return syntax.repeated(base)
    if option.kind == "optional_value":
        return syntax.optional_value(base)
    return base


def _base_type(option: Option, syntax: TypeSyntax) -> str:
    if option.value_type == "boolean":
        return syntax.boolean
    if option.values_type_name:
        base = option.values_type_name
        return syntax.templated_values(base) if option.templated else base
    if option.value_type == "integer":
        return syntax.templated_integer if option.templated else syntax.integer
    return syntax.string


def first_line(text: str) -> str:
    return text.splitlines()[0].strip() if text else ""
