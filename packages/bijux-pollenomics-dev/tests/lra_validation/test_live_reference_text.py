"""Native reference configuration has a stable text encoding."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def test_makevars_preserves_non_ascii_paths_under_ascii_locale(tmp_path: Path) -> None:
    output = tmp_path / "Makevars"
    code = (
        "import codecs, locale; from pathlib import Path; "
        "assert codecs.lookup(locale.getpreferredencoding(False)).name == 'ascii'; "
        "from bijux_pollenomics_dev.lra_validation.live_reference import _write_makevars; "
        "_write_makevars(Path(__import__('sys').argv[1]), "
        "Path('/compiler/\\u00c5/fortran'), Path('/runtime/\\u00c5'))"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(output)],
        env={
            **os.environ,
            "LC_ALL": "C",
            "PYTHONUTF8": "0",
            "PYTHONCOERCECLOCALE": "0",
        },
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    assert (
        output.read_bytes()
        == (
            "FC = /compiler/Å/fortran\n"
            "F77 = /compiler/Å/fortran\n"
            "FLIBS = -L/runtime/Å -lgfortran -lquadmath\n"
        ).encode()
    )
