"""Public animal comparisons require actual closed interval endpoints."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics.adna.domain.models.chronology import AdnaChronology
from bijux_pollenomics.adna.domain.models.occurrence_support import (
    AdnaSampleChronologySupport,
)
from bijux_pollenomics.reporting.adna.comparison_contracts import (
    govern_animal_comparison_payload,
)

from bijux_pollenomics.reporting.adna.public_outputs.chronology_comparisons import (
    _build_animal_human_chronology_overlap,
    _build_animal_pollen_chronology_overlap,
)
from bijux_pollenomics.reporting.adna.public_outputs.first_appearance import (
    _build_first_appearance_by_country,
    _first_signal_bp,
)
from bijux_pollenomics.reporting.adna.public_outputs.rendering import (
    _render_human_overlap_markdown,
)
from bijux_pollenomics.reporting.models import CountryReport


def test_animal_human_report_separates_envelope_and_owned_sample_support() -> None:
    def support(identifier: str, year: int) -> dict[str, object]:
        chronology = AdnaChronology(
            original_text=f"{year} BP",
            time_start_bp=year,
            time_end_bp=year,
            time_mean_bp=year,
            precision_posture="sample_precise_point",
        )
        return AdnaSampleChronologySupport(identifier, chronology).as_dict()

    base = {
        "species_latin_name": "Bos taurus",
        "species_common_name": "cattle",
        "animal_scope": "domestic",
        "country_assignment_confidence": "exact_country",
        "source_family": "animal",
        "time_start_bp": 1000,
        "time_end_bp": 3000,
        "sample_ids": ["a", "b"],
        "sample_count": 2,
        "sample_chronologies": [support("a", 1000), support("b", 3000)],
    }

    def human(year: int, *, owned: bool = True) -> SimpleNamespace:
        payload = {
            "source_family": "aadr",
            "sample_ids": ["h"],
            "sample_count": 1,
            "sample_chronologies": [support("h", year)] if owned else [],
        }
        return SimpleNamespace(
            time_start_bp=year,
            time_end_bp=year,
            time_mean_bp=year,
            as_dict=lambda: payload,
        )

    report = cast(
        CountryReport,
        SimpleNamespace(
            country="Sweden",
            localities=(
                human(1000),
                human(3000),
                human(2000),
                human(2000, owned=False),
            ),
        ),
    )
    result = _build_animal_human_chronology_overlap(
        [{"country": "Sweden", "localities": [base]}], (report,)
    )
    row = cast(list[dict[str, object]], result["rows"])[0]
    assert row["overlapping_human_localities"] == 4
    assert row["sample_supported_human_localities"] == 2
    assert row["envelope_only_human_localities"] == 1
    assert row["sample_support_unresolved_human_localities"] == 1
    governed = govern_animal_comparison_payload(
        result, contract_id="animal-human-chronology-overlap"
    )
    rendered = _render_human_overlap_markdown(governed)
    assert "| 4 | 4 | 2 | 1 | 1 | 0 | 0 |" in rendered
    assert "not biological co-occurrence" in rendered
    row["sample_supported_human_localities"] = 3
    with pytest.raises(ValueError, match="sample-support overlap partition"):
        govern_animal_comparison_payload(
            result, contract_id="animal-human-chronology-overlap"
        )


@pytest.mark.parametrize(
    ("bounds", "overlap", "noncomparable"),
    [
        pytest.param((None, None), 0, 1, id="mean-only"),
        pytest.param((125, None), 0, 1, id="partial"),
        pytest.param((125, 125), 1, 0, id="explicit-point"),
        pytest.param((136, 150), 1, 0, id="endpoint-contact"),
    ],
)
def test_public_comparisons_require_endpoints_and_include_contact(
    tmp_path: Path,
    bounds: tuple[int | None, int | None],
    overlap: int,
    noncomparable: int,
) -> None:
    row = {
        "species_latin_name": "Bos taurus",
        "species_common_name": "cattle",
        "animal_scope": "domestic",
        "country_assignment_confidence": "exact_country",
        "time_start_bp": bounds[0],
        "time_end_bp": bounds[1],
        "time_mean_bp": 125,
    }
    payload = [{"country": "Sweden", "localities": [row]}]
    human = SimpleNamespace(time_start_bp=116, time_end_bp=136, time_mean_bp=125)
    report = cast(CountryReport, SimpleNamespace(country="Sweden", localities=(human,)))
    (tmp_path / "nordic_pollen_sites.geojson").write_text(
        json.dumps(
            {
                "features": [
                    {
                        "properties": {
                            "country": "Sweden",
                            "time_start_bp": 116,
                            "time_end_bp": 136,
                        }
                    }
                ]
            }
        )
    )
    human_result = _build_animal_human_chronology_overlap(payload, (report,))
    pollen_result = _build_animal_pollen_chronology_overlap(payload, tmp_path)
    human_row = cast(list[dict[str, object]], human_result["rows"])[0]
    pollen_row = cast(list[dict[str, object]], pollen_result["rows"])[0]
    assert (
        human_row["overlapping_human_localities"],
        human_row["noncomparable_human_localities"],
    ) == (overlap, noncomparable)
    assert (
        pollen_row["overlapping_pollen_records"],
        pollen_row["noncomparable_pollen_records"],
    ) == (overlap, noncomparable)


@pytest.mark.parametrize(
    ("start", "end", "mean", "expected"),
    [
        (2200, 130, 100, None),
        (-1, 150, 100, None),
        (None, None, 125, None),
        (125, None, 125, None),
        (125, 125, 125, 125),
        (100, 150, 900, 150),
    ],
)
def test_first_signal_uses_the_admitted_older_endpoint(
    start: int | None, end: int | None, mean: int | None, expected: int | None
) -> None:
    assert (
        _first_signal_bp(
            {"time_start_bp": start, "time_end_bp": end, "time_mean_bp": mean}
        )
        == expected
    )


def test_first_signal_accounts_for_reversed_and_undated_rows() -> None:
    base = {
        "species_latin_name": "Bos taurus",
        "species_common_name": "cattle",
        "animal_scope": "domestic",
        "country_assignment_confidence": "exact_country",
        "time_label": "source",
        "project_accession": "project",
        "locality": "site",
    }
    rows = [
        base | {"time_start_bp": 2200, "time_end_bp": 130},
        base | {"time_start_bp": None, "time_end_bp": None, "time_mean_bp": 125},
        base | {"time_start_bp": 100, "time_end_bp": 150},
    ]
    result = _build_first_appearance_by_country(
        [{"country": "Sweden", "localities": rows}]
    )
    output = cast(list[dict[str, object]], result["rows"])
    assert output[0]["first_signal_bp"] == 150
    assert result["reconciliation"] == {
        "input_locality_count": 3,
        "dated_locality_count": 1,
        "undated_locality_count": 2,
        "refusal_reason_counts": {"chronology_unavailable": 1, "invalid_interval": 1},
    }


def test_oldest_endpoint_tie_uses_stable_representative() -> None:
    base = {
        "species_latin_name": "Bos taurus",
        "species_common_name": "cattle",
        "animal_scope": "domestic",
        "country_assignment_confidence": "exact_country",
        "time_label": "source",
        "time_start_bp": 100,
        "time_end_bp": 150,
    }
    rows = [
        base | {"project_accession": "B", "locality": "Beta"},
        base | {"project_accession": "A", "locality": "Alpha"},
    ]
    first = _build_first_appearance_by_country(
        [{"country": "Sweden", "localities": rows}]
    )
    reverse = _build_first_appearance_by_country(
        [{"country": "Sweden", "localities": list(reversed(rows))}]
    )
    assert first == reverse
    assert cast(list[dict[str, object]], first["rows"])[0]["project_accession"] == "A"
