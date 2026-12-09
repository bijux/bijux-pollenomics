"""Native algal observations retain distinct source roles and missingness."""

from copy import deepcopy
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_algal_observations,
    summarize_algal_observations,
)


def datum(taxon: int, value: int) -> dict[str, Any]:
    generic = taxon == 202
    element = "spore" if generic else "cell"
    return {
        "taxonid": taxon,
        "variablename": "Pediastrum" if generic else "Pseudopediastrum boryanum",
        "element": element,
        "elementtype": element,
        "units": "NISP",
        "context": None,
        "value": value,
    }


def test_all_native_presence_cases_and_explicit_zero() -> None:
    samples: list[dict[str, Any]] = [
        {"sampleid": 1, "datum": [datum(202, 2), datum(33383, 3)]},
        {"sampleid": 2, "datum": [datum(202, 0)]},
        {"sampleid": 3, "datum": [datum(33383, 4)]},
        {"sampleid": 4, "datum": []},
    ]
    result = summarize_algal_observations(samples, [2])
    assert result["presence_counts"] == {
        "both": 1,
        "generic_only": 1,
        "species_only": 1,
        "neither": 1,
    }
    assert result["samples"][1]["generic"]["state"] == "reported_zero"
    assert result["samples"][1]["species"]["state"] == "not_reported"
    assert result["samples"][1]["species"]["count"] is None
    assert result["samples"][0]["generic"]["element"] == "spore"
    assert result["samples"][0]["species"]["element"] == "cell"
    assert result["summation_supported"] is False
    assert result["samples"][0]["generic"]["units"] == "NISP"
    assert result["samples"][0]["generic"]["taxon_id"] == 202
    for broken in (
        "duplicate",
        "wrong_element",
        "wrong_unit",
        "bad_value",
        "alias",
        "duplicate_owner",
    ):
        changed = deepcopy(samples)
        if broken == "duplicate":
            changed[0]["datum"].append(datum(202, 1))
        elif broken == "wrong_element":
            changed[0]["datum"][0]["element"] = "cell"
        elif broken == "wrong_unit":
            changed[0]["datum"][0]["units"] = "unknown"
        elif broken == "duplicate_owner":
            changed[1]["sampleid"] = changed[0]["sampleid"]
        elif broken == "bad_value":
            changed[0]["datum"][0]["value"] = None
        else:
            changed[0]["datum"][0]["taxonid"] = 999
        with pytest.raises(ValueError):
            summarize_algal_observations(changed, [2])


def test_pinned_public_bokesjon_observations() -> None:
    value = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if value is None:
        pytest.skip("public source checkout was not selected")
    result = read_algal_observations(Path(value))
    assert result["presence_counts"] == {
        "both": 2,
        "generic_only": 7,
        "species_only": 3,
        "neither": 40,
    }
    assert result["source_sample_count"] == 52
    assert result["pilot_sample_ids"] == [552419, 552422, 552421]
    assert result["summation_supported"] is False
    assert result["pollen_denominator_admission"] is False
    assert "CC BY 4.0" in result["rights"]
    assert "Local Contexts" in result["rights"]


def test_missing_or_wrong_source_and_protocol_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(FileNotFoundError):
        read_algal_observations(tmp_path)
    protocol = tmp_path / sample_contributions.PROTOCOL
    protocol.parent.mkdir(parents=True)
    protocol.write_text("{}")
    with pytest.raises(ValueError, match="protocol identity"):
        read_algal_observations(tmp_path)
    value = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if value is None:
        pytest.skip("public source checkout was not selected")
    filename, size, _digest, dataset, unit, chronology = sample_contributions.SOURCES[
        "BOKE"
    ]
    monkeypatch.setitem(
        sample_contributions.SOURCES,
        "BOKE",
        (filename, size, "0" * 64, dataset, unit, chronology),
    )
    with pytest.raises(ValueError):
        read_algal_observations(Path(value))
