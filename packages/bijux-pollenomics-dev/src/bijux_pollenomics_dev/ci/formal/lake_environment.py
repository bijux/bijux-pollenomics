"""Capture Lake's process environment without exposing its values."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import cast


def lake_environment(
    build: Path, expected_lean: Path, expected_digest: str
) -> dict[str, str]:
    """Capture the workspace environment and bind it to the selected Lean binary."""
    script = "import json, os; print(json.dumps(dict(os.environ)))"
    result = subprocess.run(
        ["lake", "env", sys.executable, "-I", "-c", script],
        cwd=build,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or len(result.stdout) > 1048576:
        raise ValueError("Unable to obtain the Lake environment")
    try:
        data = json.loads(result.stdout)
    except (ValueError, TypeError):
        raise ValueError("Invalid Lake environment") from None
    if not isinstance(data, dict) or any(
        not isinstance(key, str)
        or not isinstance(value, str)
        or not key
        or "=" in key
        or "\x00" in key
        or "\x00" in value
        for key, value in data.items()
    ):
        raise ValueError("Invalid Lake environment")
    environment = cast(dict[str, str], data)
    if not all(environment.get(key) for key in ("PATH", "LEAN_PATH", "LEAN_SYSROOT")):
        raise ValueError("Incomplete Lake environment")
    if (
        expected_lean.name != "lean"
        or not expected_lean.is_file()
        or expected_lean.is_symlink()
    ):
        raise ValueError("Invalid selected Lean executable")
    if (
        Path(environment["LEAN_SYSROOT"]).resolve()
        != expected_lean.parent.parent.resolve()
    ):
        raise ValueError("Lake environment selects a different Lean toolchain")
    digest = hashlib.sha256(expected_lean.read_bytes()).hexdigest()
    if digest != expected_digest:
        raise ValueError("Selected Lean executable changed")
    return environment
