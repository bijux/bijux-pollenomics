"""Compatibility CLI entrypoint for the `pollenomics` distribution."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from typing import Any

import bijux_pollenomics
from bijux_pollenomics.cli import build_parser as build_runtime_parser
from bijux_pollenomics.cli import run_command as dispatch_runtime_command
import pollenomics

__all__ = ["build_parser", "main", "run_command"]


def build_parser() -> argparse.ArgumentParser:
    """Build the canonical command-line parser for the alias package."""
    parser = build_runtime_parser(prog="pollenomics")
    for action in parser._actions:
        if isinstance(action, argparse._VersionAction):
            action.version = (
                f"%(prog)s {pollenomics.__version__} "
                f"(bijux-pollenomics {bijux_pollenomics.__version__})"
            )
    return parser


def run_command(
    args: Any,
    *,
    parser: argparse.ArgumentParser | None = None,
) -> int:
    """Dispatch parsed command-line arguments through runtime handlers."""
    if parser is None:
        parser = build_parser()
    return dispatch_runtime_command(args, parser=parser)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return run_command(args, parser=parser)


if __name__ == "__main__":
    raise SystemExit(main())
