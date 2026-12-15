"""Compare captured centre outputs with checker-bound exact field fractions."""

from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.captured_centres import (
    captured_centre_evidence,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
SOURCE = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/result.json"
)
DIGEST = "012b5fdaa1a918c8a88858ada5b8d1f2a09cd512cb3e27ef513aeb52cb063e69"
CORES = ("BOKE", "BUS", "SOLSOE83")
TAXA = ("Betula", "Ulmus")


def test_captured_centre_evidence() -> None:
    binary = os.environ.get("BIJUX_LRA_POINTWISE_FIELD_CHECKER")
    if binary is None:
        pytest.skip("governed pointwise field checker was not selected")
    checker = Path(binary)
    raw = SOURCE.read_bytes()
    evidence = captured_centre_evidence(raw, DIGEST, CORES, TAXA, checker)
    assert len(evidence) == 6
    assert {(item.core, item.taxon) for item in evidence} == {
        (c, t) for c in CORES for t in TAXA
    }
    assert all(item.source_sha256 == DIGEST for item in evidence)
    assert all(sum(item.checked_weights) == 1 for item in evidence)
    # This regression describes the captured data, not an acceptance tolerance.
    assert all(max(item.absolute_errors) < Fraction(1, 10**15) for item in evidence)
    with pytest.raises(ValueError, match="digest"):
        captured_centre_evidence(raw + b" ", DIGEST, CORES, TAXA, checker)
    value = json.loads(raw)
    value["geometry"][0]["anchor_order"].reverse()
    changed = json.dumps(value).encode()
    with pytest.raises(ValueError, match="anchor order"):
        captured_centre_evidence(
            changed, sha256(changed).hexdigest(), CORES, TAXA, checker
        )
    value = json.loads(raw)
    value["geometry"].pop()
    changed = json.dumps(value).encode()
    with pytest.raises(ValueError, match="incomplete"):
        captured_centre_evidence(
            changed, sha256(changed).hexdigest(), CORES, TAXA, checker
        )
    value = json.loads(raw)
    value["geometry"][0]["centre_weights"][0] = 0.5
    changed = json.dumps(value).encode()
    with pytest.raises(ValueError, match="differs between taxa"):
        captured_centre_evidence(
            changed, sha256(changed).hexdigest(), CORES, TAXA, checker
        )
    value = json.loads(raw)
    for row in value["geometry"]:
        if row["core"] == "BOKE":
            row["centre_weights"][0] = 0.5
    changed = json.dumps(value).encode()
    changed_evidence = captured_centre_evidence(
        changed, sha256(changed).hexdigest(), CORES, TAXA, checker
    )
    assert changed_evidence[0].absolute_errors[0] > 0.4
