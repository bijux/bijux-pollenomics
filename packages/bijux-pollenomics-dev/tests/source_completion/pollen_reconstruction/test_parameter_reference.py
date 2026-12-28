"""Exercise the new reference comparison on its retained Swedish source case."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference import (
    __main__ as workflow,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference.covariance import (
    compare_bussjosjon,
    cycle_error,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference.historical import (
    _printed_parameter,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference.sources import (
    PARAMETER_SHA256,
    Transfer,
    checked_bytes,
    read_transfer,
)


@pytest.fixture(scope="module")
def retained_transfer() -> Transfer:
    """Use exact tracked source owner, parameters and Swedish case bytes."""
    return read_transfer(Path(__file__).resolve().parents[5])


@pytest.fixture(scope="module")
def bussjosjon(retained_transfer: Transfer) -> dict[str, Any]:
    """Execute the maintained covariance API and its independent numerical comparison."""
    return compare_bussjosjon(retained_transfer.case)


def test_retained_reference_cycle_and_shared_denominator(
    bussjosjon: dict[str, Any],
) -> None:
    """Keep every response and demonstrate that diagonalization changes its result."""
    assert bussjosjon["source_reference"] == "Poaceae"
    assert bussjosjon["target_reference"] == "Betula"
    assert bussjosjon["same_profile_cycle"]["absolute_error"] == "0"
    axes = bussjosjon["taxon_axis"]
    covariance = bussjosjon["conditional_target_ppe_covariance"]
    assert covariance[axes.index("Betula")] == [0] * len(axes)
    assert covariance[axes.index("Cerealia-t")][axes.index("Poaceae")] == pytest.approx(
        0.000249881292434286
    )
    windows = bussjosjon["windows"]
    assert len(windows) == 21
    assert sum(window["native_sample_count"] for window in windows) == 66
    assert len({window["source_support_key"] for window in windows}) == 21
    assert {len(window["responses"]) for window in windows} == {5}
    assert all(
        response["diagonal_only_ppe_covariance_max_abs_error"] > 1e-10
        for window in windows
        for response in window["responses"]
    )
    first = windows[0]["responses"][0]
    assert first["cerealia_proxy_cover_fraction"] == pytest.approx(0.041353140898702484)
    assert first["cerealia_proxy_ppe_only_sd_fraction"] == pytest.approx(
        0.008145746838137264
    )
    assert first["cerealia_proxy_diagonal_only_ppe_sd_fraction"] == pytest.approx(
        0.008659632094217835
    )
    assert windows[0]["assumed_zero_parameter_cells"] == 7
    assert windows[0]["actual_explicit_zero_rows"] == 0
    assert bussjosjon["regional_open_land_and_cereal_effect"]["status"] == "unavailable"


def test_exact_cycle_distinguishes_consistency_from_conflict() -> None:
    """A compatible cycle closes and a conflicting direct estimate leaves a residual."""
    assert cycle_error(Fraction(6), Fraction(2), Fraction(3)) == 0
    assert cycle_error(Fraction(7), Fraction(2), Fraction(3)) == 1
    with pytest.raises(ValueError, match="positive"):
        cycle_error(Fraction(6), Fraction(0), Fraction(3))


def test_same_study_printed_row_must_be_unique() -> None:
    """Refuse repeated or absent printed labels before correspondence."""
    line = "Secale cereale 0.06 3.04 x x x"
    assert str(_printed_parameter(line, "Secale cereale")) == "3.04"
    with pytest.raises(ValueError, match="absent or ambiguous"):
        _printed_parameter(f"{line}\n{line}", "Secale cereale")
    with pytest.raises(ValueError, match="absent or ambiguous"):
        _printed_parameter(line, "Cerealia")


def test_parameter_edition_must_match(tmp_path: Path) -> None:
    """Refuse a different source edition before decoding matching-looking values."""
    changed = tmp_path / "parameters.csv"
    changed.write_text("Poaceae,1\nBetula,5.106\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Source edition differs"):
        checked_bytes(changed, PARAMETER_SHA256)


def test_response_roster_excludes_a_substituted_profile(
    retained_transfer: Transfer,
) -> None:
    """Reject a same-size response roster with a different archived identity."""
    case = deepcopy(retained_transfer.case)
    case["results"][0]["numerical_profiles"][0]["transport_profile"] = (
        "half_metadata_radius_wind_3"
    )
    with pytest.raises(ValueError, match="response scope or profile identity"):
        compare_bussjosjon(case)


@pytest.mark.parametrize("surface", ["target_reference", "taxon_axis", "input_hash"])
def test_private_reader_rejects_relabelled_comparison(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    retained_transfer: Transfer,
    bussjosjon: dict[str, Any],
    surface: str,
) -> None:
    """Reopen the whole result and refuse wrong references, labels and input identity."""
    monkeypatch.setattr(workflow, "read_transfer", lambda _: retained_transfer)
    monkeypatch.setattr(workflow, "compare_bussjosjon", lambda _: bussjosjon)
    monkeypatch.setattr(
        workflow, "compare_historical", lambda *_: {"scope": "controlled caller"}
    )
    output = tmp_path / "artifacts" / "comparison.json"
    args = [
        "--repository",
        str(tmp_path),
        "--table-a1",
        "a1",
        "--table-a2",
        "a2",
        "--hellman",
        "paper",
    ]
    assert workflow.main([*args, "--output", str(output)]) == 0
    assert workflow.main([*args, "--verify", str(output)]) == 0
    report = json.loads(output.read_bytes())
    if surface == "target_reference":
        report["bussjosjon"][surface] = "Secale cereale"
    elif surface == "taxon_axis":
        report["bussjosjon"][surface][:2] = list(
            reversed(report["bussjosjon"][surface][:2])
        )
    else:
        report["inputs"]["parameters"]["sha256"] = "0" * 64
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="independently reopened evidence"):
        workflow.main([*args, "--verify", str(output)])
