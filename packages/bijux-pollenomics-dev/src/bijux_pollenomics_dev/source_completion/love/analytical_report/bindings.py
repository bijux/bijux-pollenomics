"""Check the finite owned helper closure declared by the executed report source."""

from __future__ import annotations

import ast
from collections.abc import Iterator
import contextlib
from functools import lru_cache
import importlib
import importlib.util
from pathlib import Path
import sys
from types import CodeType, FunctionType, ModuleType
from typing import Any

from .custody import runtime_bytes

PREFIX = "bijux_pollenomics_lra"
_CACHE_TYPE = type(lru_cache(maxsize=1)(lambda: None))


def _context_probe() -> Iterator[None]:
    """Identify the standard contextmanager factory without entering a context."""
    yield None


_CONTEXT_CODE = contextlib.contextmanager(_context_probe).__code__
Binding = tuple[str, str, int, int]


def _owned(name: str) -> bool:
    """Select report helpers, engine modules and the actual publication boundary."""
    return (
        name == __package__
        or name.startswith(
            (__package__ + ".", PREFIX + ".", "bijux_pollenomics.core.filesystem")
        )
        or name == "bijux_pollenomics.core.owned_tree"
    )


def _statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Read module-level declarations without entering function or class bodies."""
    for node in body:
        yield node
        if isinstance(node, (ast.If, ast.Try, ast.With)):
            yield from _statements(node.body)
            if isinstance(node, (ast.If, ast.Try)):
                yield from _statements(node.orelse)
            if isinstance(node, ast.Try):
                yield from _statements(node.finalbody)
                for handler in node.handlers:
                    yield from _statements(handler.body)


def _imports(
    module: ModuleType, nodes: list[ast.stmt]
) -> Iterator[tuple[str, str, str | None]]:
    """Resolve only declared owned import bindings that exist at runtime."""
    for node in _statements(nodes):
        if isinstance(node, ast.ImportFrom):
            owner = (
                importlib.util.resolve_name(
                    "." * node.level + (node.module or ""), str(module.__package__)
                )
                if node.level
                else str(node.module)
            )
            for alias in node.names:
                name = alias.asname or alias.name
                if hasattr(module, name) and (
                    _owned(owner) or _owned(owner + "." + alias.name)
                ):
                    yield name, owner, alias.name
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if _owned(alias.name):
                    name = alias.asname or alias.name.split(".")[0]
                    if hasattr(module, name):
                        yield (
                            name,
                            alias.name if alias.asname else alias.name.split(".")[0],
                            None,
                        )


def source_modules() -> tuple[ModuleType, ...]:
    """Derive the finite helper population from source, not live function tags.

    The root package's eager API initializer is byte-inventoried separately.
    This closure follows the report's owned declarations; external Python and
    native-library implementations are outside its authentication scope.
    """
    waiting = [
        __package__ + "." + name
        for name in ("computation", "publication", "reading", "custody", "bindings")
    ]
    seen: dict[str, ModuleType] = {}
    while waiting:
        name = waiting.pop()
        if name in seen:
            continue
        if len(seen) >= 2000:
            raise ValueError("Owned helper closure exceeds its module bound")
        module = importlib.import_module(name)
        if module.__file__ is None:
            raise ValueError("Owned helper source is unavailable")
        seen[name] = module
        nodes = ast.parse(
            runtime_bytes(Path(module.__file__)), filename=module.__file__
        ).body
        for _, owner, attribute in _imports(module, nodes):
            if _owned(owner):
                waiting.append(owner)
            elif attribute is not None and _owned(owner + "." + attribute):
                waiting.append(owner + "." + attribute)
    return tuple(seen[name] for name in sorted(seen))


def _codes(code: CodeType) -> list[CodeType]:
    """Keep every source code object, including conditional duplicate names."""
    result = [code]
    for value in code.co_consts:
        if isinstance(value, CodeType):
            result.extend(_codes(value))
    return result


def _function(
    value: Any, module: ModuleType, qualified: str, codes: list[CodeType]
) -> Binding:
    """Validate an owned definition and supported standard-library decorators."""
    outer = value
    if isinstance(value, (staticmethod, classmethod)):
        value = value.__func__
    elif isinstance(value, property):
        value = value.fget
    if type(value) is _CACHE_TYPE:
        value = value.__wrapped__
    elif isinstance(value, FunctionType) and value.__code__ == _CONTEXT_CODE:
        wrapped = getattr(value, "__wrapped__", None)
        if (
            value.__globals__ is not vars(contextlib)
            or value.__closure__ is None
            or len(value.__closure__) != 1
            or value.__closure__[0].cell_contents is not wrapped
        ):
            raise ValueError("Owned context manager wrapper differs")
        value = wrapped
    if (
        not isinstance(value, FunctionType)
        or value.__module__ != module.__name__
        or value.__globals__ is not vars(module)
        or value.__code__.co_qualname != qualified
        or not any(value.__code__ == code for code in codes)
    ):
        raise ValueError(
            "Source-declared callable binding differs: "
            + module.__name__
            + "."
            + qualified
        )
    return module.__name__, qualified, id(outer), id(value.__code__)


def _definitions(
    module: ModuleType, nodes: list[ast.stmt], codes: list[CodeType]
) -> Iterator[Binding]:
    """Check source-defined functions/methods without treating generated methods as source."""
    for node in _statements(nodes):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and hasattr(
            module, node.name
        ):
            yield _function(getattr(module, node.name), module, node.name, codes)
        elif isinstance(node, ast.ClassDef) and hasattr(module, node.name):
            cls = getattr(module, node.name)
            if (
                not isinstance(cls, type)
                or cls.__module__ != module.__name__
                or cls.__name__ != node.name
            ):
                raise ValueError("Source-declared class binding differs: " + node.name)
            yield module.__name__, node.name, id(cls), 0
            for method in node.body:
                if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield _function(
                        vars(cls).get(method.name),
                        module,
                        node.name + "." + method.name,
                        codes,
                    )


def capture_bindings(modules: tuple[ModuleType, ...]) -> tuple[Binding, ...]:
    """Bind owned definitions and imports independently of mutated module tags."""
    result: list[Binding] = []
    for module in modules:
        filename = str(module.__file__)
        raw = runtime_bytes(Path(filename))
        nodes = ast.parse(raw, filename=filename).body
        codes = _codes(
            compile(
                raw, filename, "exec", dont_inherit=True, optimize=sys.flags.optimize
            )
        )
        result.append((module.__name__, "<module>", id(module), 0))
        result.extend(_definitions(module, nodes, codes))
        for name, owner_name, attribute in _imports(module, nodes):
            owner = importlib.import_module(owner_name)
            expected = owner if attribute is None else getattr(owner, attribute)
            value = getattr(module, name)
            if value is not expected:
                raise ValueError(
                    "Source-declared import binding differs: "
                    + module.__name__
                    + "."
                    + name
                )
            result.append((module.__name__, "import:" + name, id(value), 0))
    return tuple(sorted(result))
