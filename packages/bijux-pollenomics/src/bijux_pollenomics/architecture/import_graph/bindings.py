"""Conservative package exports visible during module initialization."""

from __future__ import annotations

import ast
from pathlib import Path


class _Bindings(ast.NodeVisitor):
    def __init__(self) -> None:
        self.names: set[str] = set()
        self.dynamic = False
        self.class_depth = 0

    def visit_Name(self, node: ast.Name) -> None:
        if not self.class_depth and isinstance(node.ctx, (ast.Store, ast.Del)):
            self.names.add(node.id)
            if node.id == "__getattr__":
                self.dynamic = True

    def visit_Call(self, node: ast.Call) -> None:
        # An initializer-time call may mutate package globals, including via
        # imported code. Do not execute or guess the callable's effects.
        self.dynamic = True
        self.generic_visit(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if not self.class_depth:
            self.names.add(node.name)
            if node.name == "__getattr__":
                self.dynamic = True
        if node.decorator_list:
            self.dynamic = True
        for expression in (*node.decorator_list, *node.args.defaults):
            self.visit(expression)
        for default in node.args.kw_defaults:
            if default is not None:
                self.visit(default)
        if node.returns is not None:
            self.visit(node.returns)
        for argument in (
            *node.args.posonlyargs,
            *node.args.args,
            *node.args.kwonlyargs,
        ):
            if argument.annotation is not None:
                self.visit(argument.annotation)
        for variadic in (node.args.vararg, node.args.kwarg):
            if variadic is not None and variadic.annotation is not None:
                self.visit(variadic.annotation)
        # Function bodies do not run merely because a function is defined.

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_Lambda(self, node: ast.Lambda) -> None:
        for expression in node.args.defaults:
            self.visit(expression)
        for default in node.args.kw_defaults:
            if default is not None:
                self.visit(default)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        if not self.class_depth:
            self.names.add(node.name)
        if node.decorator_list or node.bases or node.keywords:
            self.dynamic = True
        for expression in (*node.decorator_list, *node.bases):
            self.visit(expression)
        for keyword in node.keywords:
            self.visit(keyword.value)
        self.class_depth += 1
        for statement in node.body:
            self.visit(statement)
        self.class_depth -= 1

    def visit_Global(self, node: ast.Global) -> None:
        if self.class_depth:
            self.dynamic = True

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if not self.class_depth and node.name:
            self.names.add(node.name)
        self.generic_visit(node)

    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        if not self.class_depth and node.name:
            self.names.add(node.name)
        self.generic_visit(node)

    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        if not self.class_depth and node.name:
            self.names.add(node.name)
        self.generic_visit(node)

    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        if not self.class_depth and node.rest:
            self.names.add(node.rest)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        if not self.class_depth:
            self.names.update(
                alias.asname or alias.name.split(".")[0] for alias in node.names
            )

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias.name == "*":
                self.dynamic = True
            elif not self.class_depth and not (
                node.level == 1
                and node.module is None
                and (alias.asname is None or alias.asname == alias.name)
            ):
                self.names.add(alias.asname or alias.name.split(".")[0])

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self.visit(node.iter)
        for condition in node.ifs:
            self.visit(condition)


def package_bindings(path: Path) -> tuple[frozenset[str], bool]:
    """Exclude deferred locals while retaining ambiguous dynamic exports."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    visitor = _Bindings()
    visitor.visit(tree)
    return frozenset(visitor.names), visitor.dynamic
