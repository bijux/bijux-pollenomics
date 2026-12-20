"""Bind conditional counting to the actual outcome-free spatial example."""

from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import (
    canonical_json,
    manifest_sha256,
)
from bijux_pollenomics_dev.lra_validation.predictive_uncertainty import example
from bijux_pollenomics_dev.lra_validation.predictive_uncertainty.finite_counting import (
    PollenAtom,
    finite_counting_mixture,
)
from bijux_pollenomics_dev.lra_validation.predictive_uncertainty.spatial_counting import (
    from_spatial_result,
)
from bijux_pollenomics_lra.workflows.observation import sample_pollen_observations

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "fixtures/predictive_uncertainty/paired-law.json"
)
IDENTITY = "a" * 64


def _recertify(result: dict[str, Any]) -> tuple[dict[str, Any], str]:
    payload = {
        key: value
        for key, value in result.items()
        if key not in {"result_sha256", "canonical_result_json"}
    }
    digest = manifest_sha256(payload)
    return {
        **payload,
        "result_sha256": digest,
        "canonical_result_json": canonical_json(payload),
    }, digest


def test_actual_spatial_example_retains_atoms_and_refusals(tmp_path: Path) -> None:
    """The checked result is a represented source, not field-law evidence."""
    raw = FIXTURE.read_bytes()
    law = tmp_path / "law.json"
    law.write_bytes(raw)
    output = tmp_path / "artifacts/usage"
    example.run_example(
        repository=tmp_path,
        law_path=law,
        expected_sha256=sha256(raw).hexdigest(),
        output=output,
    )
    complete = json.loads((output / "complete.json").read_bytes())
    bound = from_spatial_result(
        complete,
        expected_result_sha256=complete["result_sha256"],
        taxa=("a", "b"),
        effort=4,
        effort_evidence_sha256=IDENTITY,
    )
    assert bound.axis_verified_from_successful_atom
    assert [item.atom_id for item in bound.atom_identities] == complete["draw_ids"]
    assert [item.atom_sha256 for item in bound.atom_identities] == [
        row["atom_sha256"] for row in complete["rows"]
    ]
    assert [item.prediction_sha256 for item in bound.atom_identities] == [
        row["prediction_sha256"] for row in complete["rows"]
    ]
    assert bound.law_evidence_sha256 == sha256(raw).hexdigest()
    assert bound.mixture.status == "complete" and bound.mixture.intervals is None
    for row, atom in zip(complete["rows"], bound.mixture.atoms, strict=True):
        represented = [
            F.from_float(float(value))
            for coordinate, value in zip(row["coordinates"], row["values"], strict=True)
            if coordinate["role"] == "pollen"
        ]
        assert atom.probabilities == tuple(
            value / sum(represented, F()) for value in represented
        )
    # A valid binary64-closed source shape may exceed the exact-model limit.
    wide = deepcopy(complete)
    row = wide["rows"][0]
    pollen_indices = [
        index
        for index, coordinate in enumerate(row["coordinates"])
        if coordinate["role"] == "pollen"
    ]
    row["values"][pollen_indices[0]] = 1.0
    row["values"][pollen_indices[1]] = 1e-100
    wide, wide_id = _recertify(wide)
    with pytest.raises(ValueError, match="bounded exact fractions"):
        from_spatial_result(
            wide,
            expected_result_sha256=wide_id,
            taxa=("a", "b"),
            effort=4,
            effort_evidence_sha256=IDENTITY,
        )
    mixed = json.loads((output / "mixed-refusal.json").read_bytes())
    withheld = from_spatial_result(
        mixed,
        expected_result_sha256=mixed["result_sha256"],
        taxa=("a", "b"),
        effort=4,
        effort_evidence_sha256=IDENTITY,
    )
    assert (
        withheld.mixture.status == "withheld" and withheld.mixture.mean_fraction is None
    )
    assert withheld.atom_identities[1].reason_code == "missing_role_in_bin"
    unavailable = json.loads((output / "all-unavailable.json").read_bytes())
    all_refused = from_spatial_result(
        unavailable,
        expected_result_sha256=unavailable["result_sha256"],
        taxa=("a", "b"),
        effort=4,
        effort_evidence_sha256=IDENTITY,
    )
    assert (
        not all_refused.axis_verified_from_successful_atom
        and all_refused.mixture.status == "withheld"
    )
    changed = deepcopy(complete)
    changed["rows"][0]["values"][-1] = 0.125
    with pytest.raises(ValueError, match="caller-held identity"):
        from_spatial_result(
            changed,
            expected_result_sha256=complete["result_sha256"],
            taxa=("a", "b"),
            effort=4,
            effort_evidence_sha256=IDENTITY,
        )
    bad, bad_id = _recertify(changed)
    with pytest.raises(ValueError):
        from_spatial_result(
            bad,
            expected_result_sha256=bad_id,
            taxa=("a", "b"),
            effort=4,
            effort_evidence_sha256=IDENTITY,
        )
    with pytest.raises(ValueError, match="taxon axis"):
        from_spatial_result(
            complete,
            expected_result_sha256=complete["result_sha256"],
            taxa=("b", "a"),
            effort=4,
            effort_evidence_sha256=IDENTITY,
        )


def test_fixed_atom_matches_actual_observation_consumer() -> None:
    """Exact representable fractions use the maintained fixed-count workflow."""
    observed = sample_pollen_observations(
        {"a": 0.25, "b": 0.75},
        effort=4,
        repeats=8,
        seed=3,
        coverage=0.9,
        prediction_sha256=IDENTITY,
        effort_evidence_sha256=IDENTITY,
    ).as_dict()
    assert observed["declaration"]["effective_pollen_fraction"] == {
        "a": 0.25,
        "b": 0.75,
    }
    assert all(sum(row) == 4 for row in observed["counts"])
    law = finite_counting_mixture(
        ("a", "b"),
        (PollenAtom("fixed", F(1), (F(1, 4), F(3, 4)), IDENTITY),),
        effort=4,
        effort_evidence_sha256=IDENTITY,
    )
    assert law.marginal_count_cdfs is not None and law.marginal_count_cdfs[0][0] == F(
        81, 256
    )
    assert law.intervals is None
