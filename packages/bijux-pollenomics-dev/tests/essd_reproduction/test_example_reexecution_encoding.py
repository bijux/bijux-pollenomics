"""Replay receipt decoding is independent of the process locale."""

import os
from pathlib import Path
import subprocess
import sys


def test_receipt_label_reaches_schema_validation_in_ascii_locale(
    tmp_path: Path,
) -> None:
    """A valid UTF-8 receipt need not use JSON's optional ASCII escapes."""
    receipt = tmp_path / "Sjö.json"
    receipt.write_bytes('{"schema_version":"fel", "site":"Sjö"}'.encode())
    code = """
import locale, sys
from pathlib import Path
from bijux_pollenomics_dev.essd_reproduction.example_reexecution import verify_report
assert locale.getpreferredencoding(False).lower() in ('ansi_x3.4-1968', 'ascii', 'us-ascii')
try:
    verify_report(Path(sys.argv[1]))
except ValueError as error:
    assert str(error) == 'Unexpected example reexecution report schema'
else:
    raise AssertionError('invalid schema was accepted')
"""
    env = dict(os.environ, LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    subprocess.run(
        [sys.executable, "-c", code, str(receipt)], env=env, check=True, timeout=30
    )
