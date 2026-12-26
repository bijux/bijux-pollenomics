"""Declared process edges remain reciprocal and distinct from import edges."""

from dataclasses import replace

import pytest

from bijux_pollenomics.architecture.repository import (
    ArchitectureStage,
    build_repository_architecture_contract,
    validate_stage_graph,
)


def _stage(
    key: str, upstream: tuple[str, ...] = (), downstream: tuple[str, ...] = ()
) -> ArchitectureStage:
    return ArchitectureStage(
        key, "owner", "path", "purpose", (), (), upstream, downstream
    )


def test_checked_in_workflows_are_well_formed() -> None:
    contract = build_repository_architecture_contract()
    validate_stage_graph(contract.lifecycle_stages)
    validate_stage_graph(contract.animal_adna_stages)


def test_workflow_rejects_duplicate_unknown_and_nonreciprocal_edges() -> None:
    a, b = _stage("a", downstream=("b",)), _stage("b", upstream=("a",))
    for stages in (
        (_stage(""),),
        (a, a),
        (replace(a, downstream_stage_keys=("missing",)), b),
        (replace(a, downstream_stage_keys=("b", "b")), b),
        (a, replace(b, upstream_stage_keys=())),
    ):
        with pytest.raises(ValueError):
            validate_stage_graph(stages)


def test_reciprocal_edges_can_still_form_a_process_cycle() -> None:
    stages = (_stage("a", ("b",), ("b",)), _stage("b", ("a",), ("a",)))
    with pytest.raises(ValueError, match="workflow contains a cycle"):
        validate_stage_graph(stages)
