"""The necessary-band result remains tied to represented source samples."""

from dataclasses import replace
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.lra_validation.chronology.band_necessity import (
    SOURCE_PATH,
    SOURCE_SHA256,
    check_necessity,
    necessity_requests,
    retained_necessity,
)
from bijux_pollenomics_dev.lra_validation.depth_chronology import (
    Band,
    retained_alternative,
    retained_alternative_evidence,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)


def _diamond() -> tuple[Band, ...]:
    return tuple(
        Band(f"sample-{index}", f"claim-{index}", Fraction(index), lower, upper)
        for index, (lower, upper) in enumerate(((1, 1), (2, 3), (3, 4), (5, 5)))
    )


def test_diamond_keeps_required_and_nonrequired_distinct() -> None:
    requests = necessity_requests(_diamond())
    assert [row["needed"] for row in requests] == [True, False, False, True]
    assert [len(row["reducedIndices"]) for row in requests] == [2, 3, 3, 2]


def test_duplicate_bands_and_sample_owners_are_refused() -> None:
    bands = _diamond()
    with pytest.raises(ValueError, match="duplicate age bands"):
        necessity_requests(
            (bands[0], bands[1], replace(bands[2], lower=2, upper=3), bands[3])
        )
    with pytest.raises(ValueError, match="distinct sample"):
        necessity_requests(
            (
                bands[0],
                bands[1],
                replace(bands[2], sample_id=bands[1].sample_id),
                bands[3],
            )
        )


def test_retained_roster_is_source_bound() -> None:
    raw = (ROOT / SOURCE_PATH).read_bytes()
    for site, count, refused in (("12", 131, 4), ("3009", 28, 0)):
        bands, rejected = retained_alternative(
            raw, SOURCE_SHA256, f"neotoma:site:{site}"
        )
        assert len(bands) == count
        assert len(rejected) == refused
        assert len({(row.lower, row.upper) for row in bands}) == count
    with pytest.raises(ValueError, match="digest differs"):
        retained_alternative(raw + b" ", SOURCE_SHA256, "neotoma:site:12")


@pytest.mark.parametrize("unit", [None, "neotoma:collection-unit:other"])
def test_mixed_or_missing_collection_unit_is_refused(unit: str | None) -> None:
    report = json.loads((ROOT / SOURCE_PATH).read_bytes())
    site = next(
        item for item in report["sites"] if item["site_id"] == "neotoma:site:12"
    )
    site["sample_universe"][0]["collection_unit_id"] = unit
    raw = json.dumps(report).encode()
    with pytest.raises(ValueError, match="one identified collection unit"):
        retained_alternative_evidence(
            raw, hashlib.sha256(raw).hexdigest(), "neotoma:site:12"
        )


@pytest.mark.parametrize("field", ["source_age_type", "source_age_unit"])
def test_missing_comparable_age_metadata_is_refused(field: str) -> None:
    report = json.loads((ROOT / SOURCE_PATH).read_bytes())
    site = next(
        item for item in report["sites"] if item["site_id"] == "neotoma:site:12"
    )
    entry = next(
        item
        for item in site["chronology_claim_ledger"]
        if item.get("claim")
        and item["claim"].get("is_default_chronology") is False
        and item["claim"].get("comparability_status") == "comparable"
    )
    entry["claim"][field] = None
    raw = json.dumps(report).encode()
    with pytest.raises(ValueError, match="source age metadata is invalid"):
        retained_alternative_evidence(
            raw, hashlib.sha256(raw).hexdigest(), "neotoma:site:12"
        )


def test_malformed_chronology_identity_is_refused() -> None:
    report = json.loads((ROOT / SOURCE_PATH).read_bytes())
    site = next(
        item for item in report["sites"] if item["site_id"] == "neotoma:site:12"
    )
    entry = next(
        item
        for item in site["chronology_claim_ledger"]
        if item.get("claim") and item["claim"].get("is_default_chronology") is False
    )
    entry["claim"]["chronology_id"] = []
    raw = json.dumps(report).encode()
    with pytest.raises(ValueError, match="chronology identity is missing or ambiguous"):
        retained_alternative_evidence(
            raw, hashlib.sha256(raw).hexdigest(), "neotoma:site:12"
        )


@pytest.mark.parametrize("owner", ["roster", "claim"])
def test_malformed_sample_identity_is_refused(owner: str) -> None:
    report = json.loads((ROOT / SOURCE_PATH).read_bytes())
    site = next(
        item for item in report["sites"] if item["site_id"] == "neotoma:site:12"
    )
    if owner == "roster":
        site["sample_universe"][0]["sample_id"] = []
    else:
        entry = next(
            item
            for item in site["chronology_claim_ledger"]
            if item.get("claim") and item["claim"].get("is_default_chronology") is False
        )
        entry["sample_id"] = []
    raw = json.dumps(report).encode()
    with pytest.raises(ValueError, match="sample identities are invalid"):
        retained_alternative_evidence(
            raw, hashlib.sha256(raw).hexdigest(), "neotoma:site:12"
        )


def test_compiled_necessity_checker_binds_retained_sites_and_refuses_mutations() -> (
    None
):
    selected = os.environ.get("BIJUX_LRA_DEPTH_NECESSITY_CHECKER")
    if not selected:
        pytest.skip("Compiled depth necessity checker was not selected")
    checker = Path(selected)
    requests = necessity_requests(_diamond())
    assert all(check_necessity(request, checker) for request in requests)
    wrong_flag = {**requests[0], "needed": False}
    wrong_index = {**requests[0], "targetIndex": 999}
    duplicate = {**requests[0], "bands": [requests[0]["bands"][0]] * 4}
    wrong_reduced = {**requests[0], "reducedTicks": []}
    for invalid in (wrong_flag, wrong_index, duplicate, wrong_reduced):
        assert not check_necessity(invalid, checker)
    for site, unit, chronology, count, maximum, required, refused in (
        ("12", "12", "25792", 131, 15, 6, 4),
        ("3009", "3798", "25730", 28, 6, 2, 0),
    ):
        result = retained_necessity(ROOT, f"neotoma:site:{site}", checker)
        assert result["comparable_count"] == count
        assert result["maximum_chain_length"] == maximum
        assert result["collection_unit_id"] == f"neotoma:collection-unit:{unit}"
        assert result["chronology_id"] == f"neotoma:chronology:{unit}:{chronology}"
        assert result["comparable_source_age_types"] == [
            "Calibrated radiocarbon years BP"
        ]
        assert result["comparable_source_age_units"] == ["year"]
        assert result["age_band_unit"] == "years BP" and result["depth_unit"] is None
        assert len(result["refused_sample_ids"]) == refused
        assert (
            sum(row["status"] == "in_every_maximum" for row in result["samples"])
            == required
        )
        assert "does not distinguish sometimes from never" in result["limitations"]
