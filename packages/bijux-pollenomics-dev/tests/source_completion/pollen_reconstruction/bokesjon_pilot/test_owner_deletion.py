"""Owner and occurrence deletion preserve exact source-weighted shares."""

from __future__ import annotations

from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    owner_deletion,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.owner_deletion import (
    OwnerMass,
    certify,
    source_account,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_source_owner_deletion_runs_actual_consumer_and_checker(tmp_path: Path) -> None:
    """Retain native sample owners and check both actions against REVEALS."""
    checker = os.environ.get("BIJUX_LRA_OWNER_DELETION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_OWNER_DELETION_CHECKER is not configured")
    result = source_account(ROOT, tmp_path / "products", checker)
    assert len(result["owner_ids"]) == len(result["source_counts"]) == 3
    assert result["taxon_axis"] == ("Betula", "Ulmus")
    assert len(result["ppe_binary64"]) == len(result["deposition_binary64"]) == 2
    assert (
        result["producer_sha256"]
        and result["source_sha256"]
        and result["request_sha256"]
    )
    assert len(result["comparisons"]) == 6
    assert result["baseline"].owner_word == result["owner_ids"]
    first_one, first_all = result["comparisons"][:2]
    assert first_one.source_rows[0].repetitions == 2
    assert first_one.selected == first_all.selected
    assert first_one.action == "occurrence" and first_all.action == "owner"
    assert first_one.removed_positions == (0,) and first_all.removed_positions == (0, 2)
    assert first_one.after - first_one.included == first_one.difference
    assert first_all.after - first_all.included == first_all.difference


def test_delete_occurrence_or_owner_and_equal_share_invariance() -> None:
    checker = os.environ.get("BIJUX_LRA_OWNER_DELETION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_OWNER_DELETION_CHECKER is not configured")
    rows = (OwnerMass(1, F(1), F(3), 2), OwnerMass(2, F(2), F(2), 1))
    one, whole = (
        certify(rows, 1, "occurrence", checker, owner_word=(1, 2, 1), occurrence=2),
        certify(rows, 1, "owner", checker, owner_word=(1, 2, 1), occurrence=2),
    )
    assert one.owner_word == (1, 2, 1) and one.removed_positions == (2,)
    assert whole.removed_positions == (0, 2)
    assert one.included == whole.included == F(1, 3)
    assert one.after == F(3, 8) and whole.after == F(1, 2)
    assert one.difference == F(1, 24) and whole.difference == F(1, 6)
    remove_high = certify(rows, 2, "owner", checker, owner_word=(1, 2, 1), occurrence=1)
    assert remove_high.after == F(1, 4) and remove_high.difference == F(-1, 12)
    assert one.corrected_mass_weights == (F(2, 3), F(1, 3))
    assert one.equal_owner == F(3, 8) and one.equal_occurrence == F(1, 3)
    with pytest.raises(ValueError, match="selected occurrence"):
        certify(rows, 1, "occurrence", checker, owner_word=(1, 2, 1), occurrence=1)
    with pytest.raises(ValueError, match="selected occurrence"):
        certify(rows, 1, "occurrence", checker, owner_word=(1, 2, 2), occurrence=0)
    invariant = (OwnerMass(1, F(1), F(3), 2), OwnerMass(2, F(2), F(6), 1))
    assert (
        certify(
            invariant, 1, "owner", checker, owner_word=(1, 2, 1), occurrence=2
        ).difference
        == 0
    )
    for invalid in (
        (),
        (OwnerMass(1, F(1), F(3), 1), OwnerMass(1, F(2), F(2), 1)),
        (OwnerMass(True, F(1), F(1), 1),),
        (OwnerMass(1, F(0), F(0), 1),),
    ):
        with pytest.raises(ValueError):
            certify(invalid, 1, "owner", checker, owner_word=(1, 1), occurrence=0)
    with pytest.raises(ValueError, match="all represented mass"):
        certify(
            (OwnerMass(1, F(1), F(1), 2),),
            1,
            "owner",
            checker,
            owner_word=(1, 1),
            occurrence=0,
        )


def test_wrong_acknowledgment_is_refused(tmp_path: Path) -> None:
    checker = tmp_path / "checker"
    checker.write_text("#!/bin/sh\nprintf 'accepted\\n'\n")
    checker.chmod(0o700)
    rows = (OwnerMass(1, F(1), F(3), 2), OwnerMass(2, F(2), F(2), 1))
    with pytest.raises(ValueError, match="checker refused"):
        certify(rows, 1, "occurrence", str(checker), owner_word=(1, 2, 1), occurrence=2)


def test_changed_source_request_is_refused(tmp_path: Path) -> None:
    request = Path(
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
    )
    path = tmp_path / request
    path.parent.mkdir(parents=True)
    path.write_bytes((ROOT / request).read_bytes() + b" ")
    with pytest.raises(ValueError, match="request identity"):
        source_account(tmp_path, tmp_path / "output", "unreachable-checker")


def test_changed_source_after_checker_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = os.environ.get("BIJUX_LRA_OWNER_DELETION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_OWNER_DELETION_CHECKER is not configured")
    original = read_contributions

    def changed(repository: Path, *, sites: tuple[str, ...]) -> dict[str, object]:
        account = original(repository, sites=sites)
        account["sites"]["BOKE"]["sha256"] = "changed"
        return account

    monkeypatch.setattr(owner_deletion, "read_contributions", changed)
    with pytest.raises(ValueError, match="changed during deletion"):
        source_account(ROOT, tmp_path / "products", checker)


def test_checker_refuses_forged_owner_mass_and_multiplicity() -> None:
    checker = os.environ.get("BIJUX_LRA_OWNER_DELETION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_OWNER_DELETION_CHECKER is not configured")
    rows = [
        {"owner": 1, "first": 1, "other": 3, "repetitions": 2},
        {"owner": 2, "first": 2, "other": 2, "repetitions": 1},
    ]
    request = {
        "rows": rows,
        "ownerWord": [1, 2, 1],
        "occurrence": 2,
        "selected": 1,
        "wholeOwner": False,
        "first": 4,
        "total": 12,
        "removedFirst": 1,
        "removedTotal": 4,
        "numerator": 4,
        "denominator": 96,
    }

    def call(value: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [checker],
            input=json.dumps(value),
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

    assert call(request).returncode == 0
    for bad in (
        {**request, "first": 5},
        {**request, "removedTotal": 8},
        {**request, "selected": 3},
        {**request, "occurrence": 1},
        {**request, "ownerWord": [1, 2, 2]},
        {**request, "numerator": 5},
        {**request, "rows": [rows[0], rows[0]]},
        {**request, "wholeOwner": True},
        {**request, "selected": True},
        {**request, "denominator": 0},
    ):
        assert call(bad).returncode != 0


def test_producer_owner_hashes_follow_package_boundaries(tmp_path: Path) -> None:
    import hashlib

    producer = tmp_path / "producer"
    producer.mkdir()
    ordinary = producer / "sample_weighting.py"
    ordinary.write_bytes(b"ordinary")
    custody = (
        tmp_path
        / "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/inputs/lock_custody.py"
    )
    custody.parent.mkdir(parents=True)
    custody.write_bytes(b"custody")
    hashes = {
        "sample_weighting.py": hashlib.sha256(ordinary.read_bytes()).hexdigest(),
        "lra/inputs/lock_custody.py": hashlib.sha256(custody.read_bytes()).hexdigest(),
    }
    assert owner_deletion._producer_files_match(tmp_path, producer, hashes)
    custody.write_bytes(b"changed")
    assert not owner_deletion._producer_files_match(tmp_path, producer, hashes)
    custody.write_bytes(b"custody")
    ordinary.write_bytes(b"changed")
    assert not owner_deletion._producer_files_match(tmp_path, producer, hashes)
