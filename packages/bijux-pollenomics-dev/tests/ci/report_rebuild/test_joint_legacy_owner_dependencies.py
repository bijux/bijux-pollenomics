"""Keep report producers bound to the legacy joint-product reader."""

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
BASE = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/"
LEGACY = BASE + "uncertainty/legacy_statistics.py"
CONSUMERS = (
    BASE + "uncertainty/reading.py",
    BASE + "source_cases/results.py",
)


def test_joint_legacy_reader_dependencies_are_owned() -> None:
    inventory = json.loads((ROOT / "configs/ci/report-ownership.json").read_bytes())
    for consumer in CONSUMERS:
        source = ast.parse((ROOT / consumer).read_text())
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("legacy_statistics")
            for node in ast.walk(source)
        )
    owners = [
        row
        for row in inventory["owners"]
        if BASE + "uncertainty/statistics.py" in row["producer_paths"]
    ]
    assert owners
    for owner in owners:
        assert LEGACY in owner["producer_paths"], owner["owner_id"]
