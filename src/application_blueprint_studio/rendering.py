"""Bounded literal substitution in version-one Jinja templates."""

from __future__ import annotations

from html import escape
import keyword
import re
from typing import Any

from jinja2 import StrictUndefined, TemplateError, nodes
from jinja2.sandbox import ImmutableSandboxedEnvironment

from .domain import StudioError, canonical

MAX_TEMPLATE = 1_048_576
MAX_OUTPUT = 32 * 1_048_576
ROOTS = {"project", "options", "targets"}


def _identifier(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", value) or keyword.iskeyword(value):
        raise ValueError("invalid identifier")
    return value


class _Sandbox(ImmutableSandboxedEnvironment):
    def is_safe_attribute(self, obj: Any, attr: str, value: Any) -> bool:
        return False

    def is_safe_callable(self, obj: Any) -> bool:
        return False


ENV = _Sandbox(undefined=StrictUndefined, keep_trailing_newline=True, newline_sequence="\n")
ENV.globals.clear()
ENV.tests.clear()
ENV.filters.clear()
ENV.filters.update(py_literal=repr, json_value=lambda value: canonical(value).decode(),
                   html_text=lambda value: escape(str(value), quote=True), identifier=_identifier)


def _lookup(node: nodes.Node, depth: int = 0) -> bool:
    if depth > 12:
        return False
    if isinstance(node, nodes.Name):
        return node.name in ROOTS
    if isinstance(node, nodes.Getattr):
        return not node.attr.startswith("_") and _lookup(node.node, depth + 1)
    if isinstance(node, nodes.Getitem):
        return (isinstance(node.arg, nodes.Const) and type(node.arg.value) in {int, str}
                and not str(node.arg.value).startswith("_") and _lookup(node.node, depth + 1))
    return False


def _condition(node: nodes.Node) -> bool:
    return (isinstance(node, nodes.Compare) and _lookup(node.expr) and len(node.ops) == 1
            and node.ops[0].op == "eq" and isinstance(node.ops[0].expr, nodes.Const)
            and type(node.ops[0].expr.value) in {str, bool, int, float, type(None)})


def _audit(body: list[nodes.Node], depth: int = 0) -> None:
    if depth > 12 or len(body) > 2048:
        raise ValueError("template complexity")
    for statement in body:
        if isinstance(statement, nodes.Output):
            for item in statement.nodes:
                if isinstance(item, nodes.TemplateData):
                    continue
                if (not isinstance(item, nodes.Filter) or item.name not in ENV.filters or item.args
                        or item.kwargs or item.dyn_args or item.dyn_kwargs or not _lookup(item.node)):
                    raise ValueError("only context lookups with one approved filter may be printed")
        elif isinstance(statement, nodes.If) and _condition(statement.test):
            for branch in (statement.body, statement.elif_, statement.else_):
                _audit(branch, depth + 1)
        else:
            raise ValueError("unsupported template syntax")


def checked_template(raw: bytes, path: str):
    """Parse an audited template with escaped lookup output and static equality branches."""
    try:
        if len(raw) > MAX_TEMPLATE or raw.count(b"{{") + raw.count(b"{%") > 2048:
            raise ValueError("template exceeds source limits")
        source = raw.decode("utf-8")
        tree = ENV.parse(source)
        _audit(tree.body)
        return ENV.from_string(tree)
    except (UnicodeError, ValueError, TemplateError, RecursionError) as exc:
        raise StudioError(2, "template-syntax", f"Unsafe or unsupported UTF-8 template: {path}.") from exc


def render(raw: bytes, path: str, setup: dict) -> bytes:
    """Render only approved JSON context and enforce a per-file output byte budget."""
    template = checked_template(raw, path)
    result = bytearray()
    try:
        for chunk in template.generate({key: setup[key] for key in ROOTS}):
            encoded = chunk.encode("utf-8")
            if len(result) + len(encoded) > MAX_OUTPUT:
                raise ValueError("render limit exceeded")
            result.extend(encoded)
    except (TemplateError, ValueError, TypeError, UnicodeError) as exc:
        raise StudioError(2, "template-render", f"Could not render required escaped values for {path}.") from exc
    return bytes(result)
