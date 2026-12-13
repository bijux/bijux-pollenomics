"""Chronology comparison confidence summarizes all contributing localities."""

from pathlib import Path
from types import SimpleNamespace
from typing import cast

from bijux_pollenomics.reporting.adna.public_outputs.chronology_comparisons import (
    _build_animal_human_chronology_overlap,
    _build_animal_pollen_chronology_overlap,
)
from bijux_pollenomics.reporting.models import CountryReport


def test_comparison_confidence_is_independent_of_locality_order(tmp_path: Path) -> None:
    common = {
        "species_latin_name": "Bos taurus",
        "species_common_name": "cattle",
        "animal_scope": "domestic",
        "time_start_bp": 100,
        "time_end_bp": 200,
    }
    exact = common | {"country_assignment_confidence": "exact_country"}
    regional = common | {"country_assignment_confidence": "regional_projection"}
    report = cast(CountryReport, SimpleNamespace(country="Sweden", localities=()))

    def products(rows: list[dict[str, object]]) -> tuple[dict[str, object], ...]:
        payload = [{"country": "Sweden", "localities": rows}]
        return (
            _build_animal_human_chronology_overlap(payload, (report,)),
            _build_animal_pollen_chronology_overlap(payload, tmp_path),
        )

    mixed = products([exact, regional])
    assert mixed == products([regional, exact])
    for product in mixed:
        rows = cast(list[dict[str, object]], product["rows"])
        assert rows[0]["assignment_confidence"] == "exact_country;regional_projection"
    for product in products([exact]):
        rows = cast(list[dict[str, object]], product["rows"])
        assert rows[0]["assignment_confidence"] == "exact_country"
