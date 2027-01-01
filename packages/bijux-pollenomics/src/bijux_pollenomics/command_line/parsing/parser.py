from __future__ import annotations

import argparse

from ... import __version__
from .subcommands import register_subcommands

__all__ = ["build_parser"]


def build_parser(*, prog: str = "bijux-pollenomics") -> argparse.ArgumentParser:
    """Build the canonical command-line parser."""
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Generate world, regional, and country evidence reports from tracked data sources.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    register_subcommands(subparsers)
    return parser
