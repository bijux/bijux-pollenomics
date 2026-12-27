"""Private review artifacts preserve missing values and source boundaries."""

from copy import deepcopy
import csv
from fractions import Fraction
from io import StringIO
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.landclim_cereal_screen.source import EDGES
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.collection_dates import (
    collection_year_relation,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.products import (
    endpoint_shifts_svg,
    recent_extension_csv,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.review import (
    review_signed_claims,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.scenarios import (
    uniform_shift_scenario,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.windows import (
    recent_window,
)

from .test_claims import claim
from .test_review import fixture
from .test_scenarios import ROSTER, _entries, _model


def test_csv_keeps_signed_points_missing_bounds_and_no_grant_claim() -> None:
    samples, decisions, claims = fixture()
    review = review_signed_claims(samples, decisions, claims)
    by_id = {c["chronology_claim_id"]: c for c in claims}
    for sample in review["samples"]:
        for row in sample["claims"]:
            source = by_id[row["claim_id"]]
            row["point_window"] = recent_window(source)
            row["collection_year_relation"] = collection_year_relation(
                source["source_age_value"], "1997-02-01"
            )
    data = recent_extension_csv(review).decode()
    rows = list(csv.DictReader(StringIO(data)))
    assert len(rows) == 2
    assert rows[0]["point_bp"] == "-7.4"
    assert (
        rows[0]["younger_bp"] == "" and rows[0]["younger_bound_status"] == "unreported"
    )
    assert (
        rows[1]["younger_bp"] == "-2" and rows[1]["younger_bound_status"] == "reported"
    )
    assert {row["source_use_status"] for row in rows} == {
        "caller_must_verify_scoped_use"
    }
    assert {row["scientific_admission"] for row in rows} == {"not_admitted"}
    transfer = {"sites": [{"signed_claims": [{"claim_id": "c1"}]}]}
    rows = list(
        csv.DictReader(
            StringIO(recent_extension_csv(review, transfer=transfer).decode())
        )
    )
    assert [row["transfer_role"] for row in rows] == [
        "signed_transfer_lead",
        "other_source_claim",
    ]
    with pytest.raises(ValueError, match="differ from the recent review"):
        recent_extension_csv(
            review, transfer={"sites": [{"signed_claims": [{"claim_id": "missing"}]}]}
        )
    changed = deepcopy(review)
    changed["samples"][0]["site_id"] = "=malicious()"
    with pytest.raises(ValueError, match="Unsafe spreadsheet"):
        recent_extension_csv(changed)
    changed = deepcopy(review)
    changed["lra_admitted_samples"] = False
    with pytest.raises(ValueError, match="unadmitted"):
        recent_extension_csv(changed)


def test_csv_retains_each_mixed_claim_without_turning_bounds_into_a_point() -> None:
    samples, decisions, claims = fixture()
    bounded = {
        **claim(None, -20, 40),
        **{
            key: samples[0][key]
            for key in ("site_id", "collection_unit_id", "dataset_id", "country_code")
        },
        "subject_type": "sample",
        "subject_id": "one",
        "chronology_claim_id": "c3",
        "chronology_id": "m",
    }
    claims.append(bounded)
    review = review_signed_claims(samples, decisions, claims)
    by_id = {item["chronology_claim_id"]: item for item in claims}
    for sample in review["samples"]:
        for row in sample["claims"]:
            source = by_id[row["claim_id"]]
            row["point_window"] = recent_window(source)
            row["collection_year_relation"] = (
                {
                    "source_calendar_year_approximate": None,
                    "collection_date": "1997-02-01",
                    "relation": "source_point_unavailable",
                    "chronology_selected": False,
                    "scientific_admission": False,
                }
                if source["source_age_value"] is None
                else collection_year_relation(source["source_age_value"], "1997-02-01")
            )
    rows = {
        row["claim_id"]: row
        for row in csv.DictReader(StringIO(recent_extension_csv(review).decode()))
    }
    assert rows["c1"]["point_bp"] == "-7.4"
    assert rows["c3"]["point_bp"] == ""
    assert rows["c3"]["younger_bp"] == "-20"
    assert rows["c3"]["older_bp"] == "40"
    assert rows["c1"]["route"] == rows["c3"]["route"] == "unresolved_source_interval"
    assert rows["c3"]["point_window"] == "unresolved"
    assert rows["c3"]["collection_year_relation"] == "source_point_unavailable"
    assert all(row["scientific_admission"] == "not_admitted" for row in rows.values())


def test_svg_labels_unselected_uniform_shift_and_rejects_mutation() -> None:
    scenario = uniform_shift_scenario(
        _entries(),
        model=_model(),
        expected_sample_ids=ROSTER,
        shift=Fraction(26),
        edges=EDGES,
    )
    body = endpoint_shifts_svg(scenario, ("0", "1", "2", "3"))
    root = ET.fromstring(body)
    text = " ".join(root.itertext())
    assert "not a fitted or selected chronology" in text
    assert "74 → 100" in text
    cereal = [
        {"sample_id": sid, "status": "reported", "count": count}
        for sid, count in zip(("0", "1", "2", "3"), (13, 13, 3, 2), strict=True)
    ]
    with_counts = endpoint_shifts_svg(
        scenario, ("0", "1", "2", "3"), cereal_observations=cereal
    )
    assert "NISP: 13" in " ".join(ET.fromstring(with_counts).itertext())
    unqualified = deepcopy(cereal)
    unqualified[0]["status"] = "source_label_unqualified"
    unqualified[0]["count"] = None
    labelled = endpoint_shifts_svg(scenario, ("0",), cereal_observations=unqualified)
    assert "NISP: unqualified" in " ".join(ET.fromstring(labelled).itertext())
    changed_cereal = deepcopy(cereal)
    changed_cereal[0]["count"] = True
    with pytest.raises(ValueError, match="cereal observation"):
        endpoint_shifts_svg(scenario, ("0",), cereal_observations=changed_cereal)
    changed = deepcopy(scenario)
    changed["samples"][1]["shifted_point_bp"] = "101"
    with pytest.raises(ValueError, match="coherent shift"):
        endpoint_shifts_svg(changed, ("0", "1", "2", "3"))
    changed = deepcopy(scenario)
    changed["samples"][3]["shifted_point_bp"] = "999"
    with pytest.raises(ValueError, match="coherent shift"):
        endpoint_shifts_svg(changed, ("0", "1"))
