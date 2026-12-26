"""Build a source-bound mathematical age shift with literal cereal observations."""

from __future__ import annotations

from fractions import Fraction
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.native_elements import (
    is_native_pollen,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence

from .authorized_claims import reconcile_authorized_claims
from .authorized_support import reconcile_authorized_support
from .scenarios import uniform_shift_scenario


def source_scenario(
    evidence: NeotomaEvidence,
    age_fields: dict[str, Any],
    observations: dict[int, Any],
    *,
    chronology_id: str,
    shift: Fraction,
    edges: tuple[int, ...],
) -> dict[str, Any]:
    """Reconcile selected fields before one coherent, unselected model shift.

    Call only inside the joint source-use transaction. A literal pollen count
    is not a terrestrial denominator or an admitted reconstruction.
    """
    if not observations or any(type(k) is not int or k <= 0 for k in observations):
        raise ValueError("Selected observation roster is invalid")
    ids = {f"neotoma:sample:{key}" for key in observations}
    samples = [
        value
        for row in evidence.rows("samples")
        if (value := row.payload()).get("sample_id") in ids
    ]
    claims = [
        value
        for row in evidence.rows("age_claims")
        if (value := row.payload()).get("subject_type") == "sample"
        and value.get("subject_id") in ids
    ]
    models = [
        value
        for row in evidence.rows("chronologies")
        if (value := row.payload()).get("chronology_id") == chronology_id
    ]
    if len(models) != 1 or {row["sample_id"] for row in samples} != ids:
        raise ValueError("Selected source sample or model roster differs")
    reconcile_authorized_claims(age_fields, claims)
    reconcile_authorized_support(age_fields, samples, models[0])
    by_sample = {row["sample_id"]: row for row in samples}
    selected_claims = [
        row for row in claims if row.get("chronology_id") == chronology_id
    ]
    entries = [(by_sample[row["subject_id"]], row) for row in selected_claims]
    model_source_id = models[0]["source_payload"]["chronologyid"]
    expected = frozenset(
        f"neotoma:sample:{sid}"
        for sid, field in age_fields["sample_ages"].items()
        if field["present"]
        and isinstance(field["value"], list)
        and any(
            isinstance(age, dict)
            and type(age.get("chronologyid")) is int
            and age["chronologyid"] == model_source_id
            for age in field["value"]
        )
    )
    scenario = uniform_shift_scenario(
        entries, model=models[0], expected_sample_ids=expected, shift=shift, edges=edges
    )
    cereals = []
    for sample_id, rows in sorted(observations.items()):
        if not isinstance(rows, list):
            raise ValueError("Selected native observations are unavailable")
        named = [
            row
            for row in rows
            if isinstance(row, dict)
            and row.get("variablename") == "Poaceae (Cerealia-type)"
            and row.get("units") == "NISP"
        ]
        matches = [
            row
            for row in named
            if is_native_pollen(row.get("element"), row.get("elementtype"))
        ]
        unqualified = len(named) != len(matches)
        if (
            len(matches) > 1
            or any(
                type(row.get("value")) is not int or row["value"] < 0 for row in matches
            )
            or (matches and unqualified)
        ):
            raise ValueError("Literal cereal source observation is ambiguous")
        cereals.append(
            {
                "sample_id": f"neotoma:sample:{sample_id}",
                "status": "reported"
                if matches
                else "source_label_unqualified"
                if unqualified
                else "not_reported",
                "count": matches[0]["value"] if matches else None,
            }
        )
    return {
        "scenario": scenario,
        "literal_cereal_observations": cereals,
        "scope": "private source observations; not a terrestrial denominator or scientific admission",
    }
