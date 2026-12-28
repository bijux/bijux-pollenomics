"""Check release geography ownership, scopes and map generation identity."""

from __future__ import annotations

from .map_publication import assess_maps as assess_maps
from .records import (
    EvidenceFiles,
    EvidenceOutcome,
    _invalid,
    _keyed_rows,
    _missing,
    _outcome,
    _strings,
)


def assess_geography(evidence: EvidenceFiles) -> EvidenceOutcome:
    """Verify the published geography roster, parent links and country coverage."""
    from bijux_pollenomics.reporting.geography import build_published_geography_plan

    try:
        contract = evidence.document(
            "publication_country_onboarding_contract.json",
            "publication-country-onboarding-contract.v1",
        )
        registry = evidence.document(
            "publication_geography_registry.json",
            "publication-geography-registry.v1",
        )
        validation = evidence.document(
            "publication_geography_subset_validation.json",
            "publication-geography-subset-validation.v1",
        )
        countries = _strings(contract.get("published_country_roster"))
        if not countries or not _strings(contract.get("required_surfaces")):
            raise ValueError("The geography contract has no country or surface scope")
        plan = build_published_geography_plan(tuple(countries))
        expected_scopes = {
            scope.label: {
                "key": scope.key,
                "kind": scope.kind,
                "label": scope.label,
                "parent_key": scope.parent_key,
                "countries": list(scope.countries),
                "country_count": len(scope.countries),
                "directory": "/".join(scope.output_dir_parts),
            }
            for scope in plan.all_scopes()
        }
        scopes = _keyed_rows(registry.get("scopes"), "label")
        if scopes != expected_scopes:
            raise ValueError(
                "The geography registry differs from its governed scope tree"
            )
        rows = _keyed_rows(validation.get("rows"), "scope")
        if rows.keys() != scopes.keys() - {plan.world_scope.label}:
            raise ValueError("The geography subset review has a different scope roster")
        for label, row in rows.items():
            parent = scopes.get(str(row.get("parent_scope")), {})
            if parent.get("key") is None or parent.get("key") != scopes[label].get(
                "parent_key"
            ):
                raise ValueError("A geographic subset has a mismatched parent")
            gates = (
                row.get(key)
                for key in (
                    "animal_subset_ok",
                    "country_subset_ok",
                    "human_subset_ok",
                )
            )
            if any(not isinstance(gate, bool) for gate in gates):
                raise ValueError("Geographic subset checks must be Boolean")
    except FileNotFoundError as exc:
        return _missing(exc)
    except ValueError as exc:
        return _invalid(exc)
    return _outcome(
        all(
            row[key] is True
            for row in rows.values()
            for key in ("animal_subset_ok", "country_subset_ok", "human_subset_ok")
        ),
        "The country onboarding roster and subset review agree with the geography registry.",
        "The geography review refuses one or more required subsets.",
    )
