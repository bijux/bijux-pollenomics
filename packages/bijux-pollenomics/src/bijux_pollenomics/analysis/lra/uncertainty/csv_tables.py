"""Read child tables without silently conflating named columns."""

import csv
from pathlib import Path


def read_child_rows(path: Path) -> list[dict[str, str]]:
    """Read a child table only when its named columns are unambiguous."""
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames
        if not fields or len(set(fields)) != len(fields):
            raise ValueError(f"Ambiguous child table columns: {path.name}")
        return list(reader)
