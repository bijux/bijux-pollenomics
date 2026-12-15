"""Check captured SEAD source-key ranges against their named payload rows."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any, cast

from bijux_pollenomics.collection.sources.sead.evidence.source_keys import (
    decode_positive_integer_ranges,
    encode_positive_integer_ranges,
    validate_sead_source_key_ledger,
)


def check_table(table: dict[str, Any], raw: bytes, checker: Path) -> int:
    """Check a named payload's unique keys against its declared range roster."""
    if sha256(raw).hexdigest() != table["payload"]["sha256"].removeprefix("sha256:"):
        raise ValueError("SEAD payload digest differs")
    payload = json.loads(raw)
    if payload.get("table") != table["table"] or not isinstance(
        payload.get("rows"), list
    ):
        raise ValueError("SEAD payload table identity differs")
    keys = [row[table["primary_key"]] for row in payload["rows"]]
    ranges = encode_positive_integer_ranges(keys)
    declared_ranges = table["key_ranges"]
    row_count = table["row_count"]
    if (
        ranges != declared_ranges
        or type(row_count) is not int
        or len(keys) != row_count
    ):
        raise ValueError("SEAD payload key roster differs from its ledger")
    # Equality alone accepts JSON numeric aliases such as true and 1.0 as 1.
    if decode_positive_integer_ranges(declared_ranges) != sorted(keys):
        raise ValueError("SEAD payload key roster differs from its ledger")
    request = json.dumps(
        {"table": table["table"], "ranges": ranges, "roster": sorted(keys)},
        separators=(",", ":"),
    ).encode()
    if len(request) > 16 * 1024 * 1024:
        raise ValueError("SEAD key certificate is too large")
    response = subprocess.run(
        [str(checker)], input=request, capture_output=True, check=False, timeout=60
    )
    if (response.returncode, response.stdout) != (0, b"accepted\n"):
        raise ValueError("SEAD range checker refused the supplied roster")
    return len(keys)


def check_ledger(
    ledger: Path, acquisition: Path, expected_sha256: str, checker: Path
) -> dict[str, object]:
    """Check every ledger table against payload bytes and the selected checker.

    The caller owns the expected digest and checker identity. Hash comparisons,
    JSON decoding and the Python encoder are host-side, not part of the proof.
    The checker compares the Python ranges with a separate right-fold Lean
    encoder for these supplied rosters; it does not prove Python refinement.
    """
    raw = ledger.read_bytes()
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("SEAD source-key ledger digest differs")
    validated = validate_sead_source_key_ledger(json.loads(raw))
    tables = cast(list[dict[str, Any]], validated["tables"])
    total = 0
    for table in tables:
        payload = acquisition / table["payload"]["path"]
        total += check_table(table, payload.read_bytes(), checker)
    if total != validated["distinct_primary_key_count"]:
        raise ValueError("SEAD source-key total differs")
    return {
        "ledger_sha256": expected_sha256,
        "table_count": len(tables),
        "key_count": total,
        "range_count": validated["key_range_count"],
        "scope": "represented payload keys and ranges; digest authority, JSON decoding, Python encoding and checker identity remain host assumptions",
    }
