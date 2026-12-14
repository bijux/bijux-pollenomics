"""The necessary-band result remains tied to represented source samples."""

from dataclasses import replace
from fractions import Fraction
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
    for site, count, maximum, required, refused in (
        ("12", 131, 15, 6, 4),
        ("3009", 28, 6, 2, 0),
    ):
        result = retained_necessity(ROOT, f"neotoma:site:{site}", checker)
        assert result["comparable_count"] == count
        assert result["maximum_chain_length"] == maximum
        assert len(result["refused_sample_ids"]) == refused
        assert (
            sum(row["status"] == "in_every_maximum" for row in result["samples"])
            == required
        )
        assert "does not distinguish sometimes from never" in result["limitations"]
