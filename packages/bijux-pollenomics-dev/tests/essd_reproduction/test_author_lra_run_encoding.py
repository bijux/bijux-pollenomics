"""Author LRA inputs retain source labels independently of the locale."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize("altered", [False, True])
def test_verified_json_input_under_ascii_locale(tmp_path: Path, altered: bool) -> None:
    inputs = tmp_path / "sjö"
    inputs.mkdir()
    raw = json.dumps({"label": "sjö"}, ensure_ascii=False).encode("utf-8")
    (inputs / "experiment.json").write_bytes(raw)
    source = {
        "schema_version": "author-lra-development-inputs.v1",
        "experiment_sha256": "0" * 64 if altered else hashlib.sha256(raw).hexdigest(),
        "description": "Svenska sjöar",
    }
    (inputs / "source-report.json").write_bytes(
        json.dumps(source, ensure_ascii=False).encode("utf-8")
    )
    script = r"""
import locale, sys
from pathlib import Path
from types import SimpleNamespace
from bijux_pollenomics_dev.essd_reproduction import author_lra_run as module
assert locale.getpreferredencoding(False).lower() in {'ascii', 'ansi_x3.4-1968', 'us-ascii'}
def consume(payload, **kwargs):
    assert payload['label'] == 'sj\u00f6'
    return SimpleNamespace(directory=Path('checked'), manifest_sha256='verified')
module.prepare_experiment_predictions = consume
sys.argv = ['author_lra_run', '--inputs', sys.argv[1], '--cache-root', sys.argv[2], '--output', sys.argv[3]]
module.main()
"""
    environment = {
        **os.environ,
        "LC_ALL": "C",
        "PYTHONUTF8": "0",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONPATH": os.pathsep.join(
            str(ROOT / path)
            for path in (
                "packages/bijux-pollenomics/src",
                "packages/bijux-pollenomics-dev/src",
            )
        ),
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(inputs),
            str(tmp_path / "cache"),
            str(tmp_path / "out"),
        ],
        env=environment,
        capture_output=True,
        check=False,
    )
    if altered:
        assert result.returncode != 0
        assert b"Author development input schema differs" in result.stderr
    else:
        assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
        assert result.stdout == b"checked verified\n"
