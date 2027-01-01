"""Compatibility alias module for bijux-pollenomics."""

from __future__ import annotations

from importlib import import_module, metadata
from typing import Any

from .runtime_alias import install_runtime_aliases

_ALIAS_PACKAGE = "pollenomics"
_RUNTIME_PACKAGE = "bijux_pollenomics"
_LOCAL_SUBMODULES = frozenset(
    {"__main__", "cli", "command_line", "reporting", "runtime_alias"}
)
try:
    _runtime_module = import_module(_RUNTIME_PACKAGE)
except ModuleNotFoundError as error:
    if error.name != _RUNTIME_PACKAGE:
        raise
    raise ModuleNotFoundError(
        "pollenomics requires the bijux-pollenomics runtime distribution",
        name=_RUNTIME_PACKAGE,
    ) from error

install_runtime_aliases(
    alias_package=_ALIAS_PACKAGE,
    runtime_package=_RUNTIME_PACKAGE,
    local_submodules=_LOCAL_SUBMODULES,
)

try:
    __version__ = metadata.version(_ALIAS_PACKAGE)
except metadata.PackageNotFoundError:
    __version__ = "0.1.5"

__all__ = list(getattr(_runtime_module, "__all__", ()))


def __getattr__(name: str) -> Any:
    """Forward top-level compatibility lookups to the canonical runtime package."""
    return getattr(_runtime_module, name)


def __dir__() -> list[str]:
    """Expose the canonical runtime attributes in interactive discovery."""
    return sorted(set(globals()) | set(dir(_runtime_module)))
