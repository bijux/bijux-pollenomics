"""Place the default pytest cache under this checkout's artifact root."""

import os
from pathlib import Path

from pytest import Config


def pytest_load_initial_conftests(early_config: Config) -> None:
    """Bind the INI default before pytest creates its cache provider.

    Command-line ``-o cache_dir=...`` retains pytest's normal precedence.
    """
    overrides = early_config.known_args_namespace.override_ini or []
    if any(item.partition("=")[0].strip() == "cache_dir" for item in overrides):
        return
    configured = early_config.inicfg.get("cache_dir")
    if not isinstance(configured, str) or not configured.strip():
        return
    repository = Path(__file__).resolve().parents[2]
    cache_path = Path(os.path.expandvars(os.path.expanduser(configured)))
    early_config.inicfg["cache_dir"] = str(repository / cache_path)
