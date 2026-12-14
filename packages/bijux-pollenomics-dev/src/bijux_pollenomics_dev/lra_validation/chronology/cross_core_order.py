"""Finite point-age ordering certificates for two retained Neotoma cores."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
from typing import Any

SOURCE_PATH = Path(
    "docs/report/source-relations/neotoma/legacyage-chronology/sample-depth-join.csv"
)
SOURCE_SHA256 = "00fb70fc6201b07873d2ec13ea59ec6018c656ae5f680f881c055d1a0a4b4ac6"
_OWNERS = {"ABBO": ("19913", "13338", 0), "DALMUT": ("20034", "13388", 1)}


@dataclass(frozen=True)
class SampleOrder:
    """One source sample's two represented point ages and declared core."""

    sample: int
    core: int
    first: int
    second: int


def _validate(rows: tuple[SampleOrder, ...]) -> None:
    if not rows or len(rows) > 200:
        raise ValueError("source sample roster is empty or exceeds the checker limit")
    if any(
        type(row.sample) is not int
        or row.sample <= 0
        or type(row.core) is not int
        or row.core not in (0, 1)
        or type(row.first) is not int
        or type(row.second) is not int
        for row in rows
    ):
        raise ValueError("sample identity, core and point ages must be exact integers")
    if {row.core for row in rows} != {0, 1}:
        raise ValueError("both declared cores must be represented")
    for field in ("sample", "first", "second"):
        if len({getattr(row, field) for row in rows}) != len(rows):
            raise ValueError(f"ambiguous sample identity or tied {field}")


def retained_rows(repository: Path) -> tuple[SampleOrder, ...]:
    """Read the exact retained join; its digest does not authenticate collection."""
    path = repository / SOURCE_PATH
    if path.is_symlink():
        raise ValueError("retained chronology join must be a regular file")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("retained chronology join source differs")
    rows = []
    for item in csv.DictReader(StringIO(raw.decode("utf-8"))):
        owner = _OWNERS.get(item["core"])
        identity = re.fullmatch(r"neotoma:sample:([1-9][0-9]*)", item["sample_id"])
        if (
            owner is None
            or identity is None
            or (item["dataset_id"], item["site_id"]) != owner[:2]
        ):
            raise ValueError("retained chronology sample or core owner differs")
        rows.append(
            SampleOrder(
                int(identity.group(1)),
                owner[2],
                int(item["neotoma_age_cal_bp"]),
                int(item["legacyage_mean_cal_bp"]),
            )
        )
    result = tuple(rows)
    _validate(result)
    if len(result) != 178 or sum(row.core == 0 for row in result) != 107:
        raise ValueError("retained chronology sample population differs")
    return result


def order_witness(rows: tuple[SampleOrder, ...]) -> dict[str, Any]:
    """Find a common strict chain and disjoint cross-core reversals.

    A witness is emitted only when the lower and upper finite bounds meet;
    otherwise this routine refuses to claim an optimum.
    """
    _validate(rows)
    ordered = sorted(rows, key=lambda row: row.first)
    length = [1] * len(ordered)
    previous: list[int | None] = [None] * len(ordered)
    for end, current in enumerate(ordered):
        for start in range(end):
            if (
                ordered[start].second < current.second
                and length[start] + 1 > length[end]
            ):
                length[end] = length[start] + 1
                previous[end] = start
    cursor: int | None = max(range(len(ordered)), key=lambda index: length[index])
    kept: list[int] = []
    while cursor is not None:
        kept.append(ordered[cursor].sample)
        cursor = previous[cursor]
    kept.reverse()
    left = sorted((row for row in rows if row.core == 0), key=lambda row: row.sample)
    right = sorted((row for row in rows if row.core == 1), key=lambda row: row.sample)
    edges = {
        a.sample: [
            b.sample for b in right if (a.first - b.first) * (a.second - b.second) < 0
        ]
        for a in left
    }
    partner: dict[int, int] = {}

    def augment(sample: int, seen: set[int]) -> bool:
        for other in edges[sample]:
            if other in seen:
                continue
            seen.add(other)
            if other not in partner or augment(partner[other], seen):
                partner[other] = sample
                return True
        return False

    for row in left:
        augment(row.sample, set())
    pairs = sorted((sample, other) for other, sample in partner.items())
    if len(kept) + len(pairs) != len(rows):
        raise ValueError("common-chain and disjoint-reversal bounds do not meet")
    return {
        "rows": [
            {
                "sample": row.sample,
                "core": row.core,
                "first": row.first,
                "second": row.second,
            }
            for row in rows
        ],
        "kept": kept,
        "pairs": [list(pair) for pair in pairs],
    }


def check_order_witness(witness: dict[str, Any], checker: Path) -> bool:
    """Submit the represented witness to a caller-trusted Lean checker."""
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(witness, separators=(",", ":")).encode(),
        capture_output=True,
        timeout=120,
        check=False,
    )
    if (result.returncode, result.stdout) == (0, b"accepted\n"):
        return True
    if (result.returncode, result.stdout) == (1, b"rejected\n"):
        return False
    raise ValueError("cross-core order checker failed")


def retained_comparison(repository: Path, checker: Path) -> dict[str, Any]:
    """Check the retained point-age result without changing source observations."""
    rows = retained_rows(repository)
    witness = order_witness(rows)
    if not check_order_witness(witness, checker):
        raise ValueError("cross-core ordering witness was rejected")
    by_id = {row.sample: row for row in rows}
    first_core = [row for row in rows if row.core == 0]
    second_core = [row for row in rows if row.core == 1]
    inversions = sum(
        (first.first - second.first) * (first.second - second.second) < 0
        for first in first_core
        for second in second_core
    )
    return {
        "source_path": SOURCE_PATH.as_posix(),
        "source_sha256": SOURCE_SHA256,
        "sample_count": len(rows),
        "cross_core_pair_count": len(first_core) * len(second_core),
        "cross_core_reversals": inversions,
        "retained_count": len(witness["kept"]),
        "minimum_exclusions": len(witness["pairs"]),
        "retained_sample_ids": [f"neotoma:sample:{item}" for item in witness["kept"]],
        "disjoint_reversals": [
            {
                "first_sample_id": f"neotoma:sample:{a}",
                "second_sample_id": f"neotoma:sample:{b}",
                "neotoma_age_gap_bp": by_id[a].first - by_id[b].first,
                "legacyage_mean_gap_bp": by_id[a].second - by_id[b].second,
            }
            for a, b in witness["pairs"]
        ],
        "checker_status": "accepted_by_caller_supplied_checker",
        "limitations": (
            "The result is conditional on the two supplied point-age orderings. "
            "It does not validate source collection, the Python encoding or the "
            "caller-supplied checker, and is not a posterior chronology or a "
            "recommendation to exclude observations. Tied ages are refused."
        ),
    }


def main() -> None:
    """Print the retained point-age comparison checked by a supplied executable."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path, help="Pollenomics repository root")
    parser.add_argument("checker", type=Path, help="Caller-trusted Lean checker")
    args = parser.parse_args()
    print(json.dumps(retained_comparison(args.repository, args.checker), indent=2))


if __name__ == "__main__":
    main()
