"""Parse the variant 15 language, resolve constants, and produce XML."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import TypeAlias
from xml.etree import ElementTree as element_tree

from lark import Lark, Transformer, UnexpectedInput, v_args

GRAMMAR = r"""
start: statement*
?statement: const_decl | root_value
const_decl: NAME ":=" value ";"
root_value: dictionary
dictionary: "{" pair* "}"
pair: NAME ":" value ";"
?value: NUMBER        -> number
      | STRING        -> string
      | dictionary
      | const_ref
const_ref: "#(" NAME ")"

%import common.WS
%ignore WS
%ignore /%[^\n]*/
NAME: /[a-zA-Z][_a-zA-Z0-9]*/
NUMBER.2: /-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?/
STRING: /\[\[(?s:.*?)\]\]/
"""

PARSER = Lark(GRAMMAR, parser="lalr", start="start")


@dataclass(frozen=True)
class Number:
    """Numeric literal retaining its source spelling."""

    value: str


@dataclass(frozen=True)
class Text:
    """String literal without its [[ ]] delimiters."""

    value: str


@dataclass(frozen=True)
class ConstantRef:
    """Reference to a compile-time constant."""

    name: str


Value: TypeAlias = Number | Text | ConstantRef | dict[str, "Value"]


@v_args(inline=True)
class BuildTree(Transformer):
    """Convert Lark's parse tree into simple Python values."""

    def start(self, *statements):
        return list(statements)

    def number(self, token):
        return Number(str(token))

    def string(self, token):
        return Text(str(token)[2:-2])

    def const_ref(self, name):
        return ConstantRef(str(name))

    def pair(self, name, value):
        return (str(name), value)

    def dictionary(self, *pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                message = f"повтор ключа: {key}"
                raise TranslationError(message)
            result[key] = value
        return result

    def const_decl(self, name, value):
        return ("constant", str(name), value)

    def root_value(self, value):
        return ("root", value)


class TranslationError(ValueError):
    """A syntax or semantic error in the source configuration."""


def _parse(source: str) -> list[tuple]:
    """Parse source and return declarations and the root dictionary."""
    try:
        tree = PARSER.parse(source)
        result = BuildTree().transform(tree)
    except UnexpectedInput as error:
        context = error.get_context(source, span=35).strip()
        raise TranslationError(
            "синтаксическая ошибка, "
            f"строка {error.line}, "
            f"столбец {error.column}: {context}"
        ) from error
    except TranslationError:
        raise
    except Exception as error:
        if isinstance(getattr(error, "orig_exc", None), TranslationError):
            raise error.orig_exc from error
        message = f"ошибка разбора: {error}"
        raise TranslationError(message) from error
    return list(result or [])


def _resolve(
    value: Value, constants: dict[str, Value], stack: tuple[str, ...]
) -> Value:
    """Resolve references and detect unknown or cyclic constants."""
    if isinstance(value, ConstantRef):
        if value.name not in constants:
            message = f"неизвестная константа: {value.name}"
            raise TranslationError(message)
        if value.name in stack:
            cycle = " -> ".join((*stack, value.name))
            message = f"цикл констант: {cycle}"
            raise TranslationError(message)
        return _resolve(constants[value.name], constants, (*stack, value.name))
    if isinstance(value, dict):
        return {
            key: _resolve(item, constants, stack) for key, item in value.items()
        }
    return value


def _append_value(parent: element_tree.Element, value: Value) -> None:
    """Append one typed language value to its XML parent."""
    if isinstance(value, Number):
        try:
            Decimal(value.value)
        except InvalidOperation as error:
            raise TranslationError(
                f"некорректное число: {value.value}"
            ) from error
        node = element_tree.SubElement(parent, "number")
        node.text = value.value
        return
    if isinstance(value, Text):
        node = element_tree.SubElement(parent, "string")
        node.text = value.value
        return
    if isinstance(value, dict):
        node = element_tree.SubElement(parent, "dictionary")
        for key, item in value.items():
            entry = element_tree.SubElement(node, "entry", {"name": key})
            _append_value(entry, item)
        return
    message = f"неподдерживаемое значение: {value!r}"
    raise TranslationError(message)


def translate(source: str) -> str:
    """Translate one root dictionary into a formatted XML document."""
    constants: dict[str, Value] = {}
    root_values = []
    for statement in _parse(source):
        if statement[0] == "constant":
            _, name, value = statement
            if name in constants:
                raise TranslationError(f"повтор константы: {name}")
            constants[name] = value
        else:
            root_values.append(statement[1])
    if len(root_values) != 1:
        raise TranslationError(
            f"ожидался один словарь, найдено: {len(root_values)}"
        )
    resolved = _resolve(root_values[0], constants, ())
    root = element_tree.Element("configuration")
    _append_value(root, resolved)
    element_tree.indent(root, space="  ")
    return element_tree.tostring(root, encoding="unicode", xml_declaration=True)
