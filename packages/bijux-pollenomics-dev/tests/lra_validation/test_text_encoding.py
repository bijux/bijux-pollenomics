"""Scientific replay readers use UTF-8 independently of process locale."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys


def test_replay_readers_accept_utf8_paths_and_labels_under_c_locale(
    tmp_path: Path,
) -> None:
    root = tmp_path / "Björk"
    root.mkdir()
    (root / "observations.csv").write_text("site,taxon\nSäve,Björk\n", encoding="utf-8")
    environment = os.environ.copy()
    environment.update(LC_ALL="C", PYTHONCOERCECLOCALE="0", PYTHONUTF8="0")
    script = """
import json, locale, sys
from pathlib import Path
from bijux_pollenomics.analysis.lra_validation.experiments.reconstruction import _table
root = Path(sys.argv[1])
print(json.dumps({'encoding': locale.getpreferredencoding(False), 'table': _table(root / 'observations.csv')}))
"""
    completed = subprocess.run(
        [sys.executable, "-c", script, str(root)],
        check=True,
        capture_output=True,
        text=True,
        encoding="ascii",
        env=environment,
        timeout=30,
    )
    result = json.loads(completed.stdout)
    assert result["encoding"].lower() in {"ascii", "ansi_x3.4-1968", "us-ascii"}
    assert result["table"] == [{"site": "Säve", "taxon": "Björk"}]


def test_experiment_output_declares_encoding_under_ascii_locale(tmp_path: Path) -> None:
    root = tmp_path / "Björk"
    root.mkdir()
    environment = os.environ.copy()
    environment.update(
        LC_ALL="C",
        PYTHONCOERCECLOCALE="0",
        PYTHONUTF8="0",
        PYTHONWARNDEFAULTENCODING="1",
    )
    script = """
import sys, warnings
from pathlib import Path
from bijux_pollenomics.analysis.lra_validation.experiments.outputs import write_json
warnings.simplefilter('error', EncodingWarning)
write_json(Path(sys.argv[1]), 'observations.json', {'site': 'Björk'})
"""
    subprocess.run(
        [sys.executable, "-c", script, str(root)],
        check=True,
        capture_output=True,
        env=environment,
        timeout=30,
    )
    assert json.loads((root / "observations.json").read_bytes()) == {"site": "Björk"}
