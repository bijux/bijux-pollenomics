"""Require explicit optional-source reasons for distributed consumer skips."""

from __future__ import annotations

from xml.etree import ElementTree

from bijux_pollenomics_dev.ci.formal.consumer_shards import _junit_cases

ALLOWED_SKIP_REASONS: dict[str, str] = {
    "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_paired_gain_audit.py::test_retained_profiles_when_selected": "Retained object store not selected",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_projection.py::test_retained_roster_through_actual_source_and_reconciliation": "set BIJUX_AADR_MOMENT_SOURCE to verified retained source snapshot",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/author_preparation_cells/test_cell_correspondence.py::test_retained_author_preparation_cells": "author-reference capsule not provided",
    "packages/bijux-pollenomics-dev/tests/source_completion/land_use/test_hyde_scenario_support.py::test_retained_hyde_native_scenarios": "Retained HYDE source and compiled checker were not supplied",
    "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_forward_mass.py::test_retained_zero_shell_external_trace": "retained detailed source trace not supplied",
    "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_compatibility.py::test_retained_323_id_screen_agrees_with_audit": "set BIJUX_AADR_MOMENT_SOURCE to verified retained source snapshot",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_finite_panel_normalization.py::test_author_example_31_taxon_one_owner": "Pinned author-reference capsule was not selected",
}


def validate_declared_skips(junit: bytes) -> None:
    """Refuse an unexpected skipped node, changed reason, or ambiguous result."""
    _junit_cases(junit)
    root = ElementTree.fromstring(junit)
    for case in root.iter("testcase"):
        skipped = case.findall("skipped")
        if not skipped:
            continue
        if len(skipped) != 1:
            raise ValueError("A consumer has ambiguous skip outcomes")
        node = next(
            item.get("value")
            for item in case.findall("./properties/property")
            if item.get("name") == "formal_nodeid"
        )
        if (
            node not in ALLOWED_SKIP_REASONS
            or skipped[0].get("type") != "pytest.skip"
            or skipped[0].get("message") != ALLOWED_SKIP_REASONS[node]
        ):
            raise ValueError(f"Undeclared consumer skip: {node}")
