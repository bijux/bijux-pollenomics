"""Check owned Lean dependency identity and proof-to-command closure."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.formal.dependency_graph import (
    owned_dependencies,
    validate_proof_graph,
)


def test_multihop_command_import_reports_path() -> None:
    graph = {
        "Pollenomics.lean": ["Pollenomics/Proof.lean"],
        "Pollenomics/Proof.lean": ["Pollenomics/Shared.lean"],
        "Pollenomics/Shared.lean": ["Pollenomics/Commands/Check.lean"],
    }
    with pytest.raises(
        ValueError,
        match="Pollenomics.lean -> Pollenomics/Proof.lean -> Pollenomics/Shared.lean -> Pollenomics/Commands/Check.lean",
    ):
        validate_proof_graph(graph, ["Pollenomics.lean"])


def test_missing_owned_graph_node_refuses() -> None:
    with pytest.raises(ValueError, match="dependency is absent"):
        validate_proof_graph({"Pollenomics.lean": ["Pollenomics/Missing.lean"]})


def test_public_export_and_cycle_without_command_pass() -> None:
    graph = {
        "Pollenomics.lean": ["Pollenomics/Public.lean"],
        "Pollenomics/Public.lean": ["Pollenomics/Proof.lean"],
        "Pollenomics/Proof.lean": ["Pollenomics/Public.lean"],
    }
    validate_proof_graph(graph)


def test_dependency_objects_and_source_ownership(tmp_path: Path) -> None:
    obj = tmp_path / ".lake/build/lib/lean/Pollenomics/Proof.olean"
    obj.parent.mkdir(parents=True)
    obj.touch()
    source = tmp_path / "Pollenomics/Proof.lean"
    source.parent.mkdir(parents=True)
    source.touch()
    assert owned_dependencies(
        tmp_path, {"Pollenomics/Proof.lean"}, "Pollenomics.lean", str(obj)
    ) == ["Pollenomics/Proof.lean"]
    with pytest.raises(ValueError, match="selected proof source"):
        owned_dependencies(tmp_path, set(), "Pollenomics.lean", str(obj))
    source.unlink()
    with pytest.raises(ValueError, match="no owned source"):
        owned_dependencies(
            tmp_path, {"Pollenomics/Proof.lean"}, "Pollenomics.lean", str(obj)
        )
    obj.unlink()
    with pytest.raises(ValueError, match="object is missing"):
        owned_dependencies(
            tmp_path, {"Pollenomics/Proof.lean"}, "Pollenomics.lean", str(obj)
        )


def test_invalid_dependency_output_refuses(tmp_path: Path) -> None:
    for output in ("", "relative.olean\n"):
        with pytest.raises(ValueError, match="Invalid Lean"):
            owned_dependencies(tmp_path, set(), "Pollenomics.lean", output)


def test_owned_dependency_with_unexpected_extension_refuses(tmp_path: Path) -> None:
    unexpected = tmp_path / ".lake/build/lib/lean/Pollenomics/Proof.ilean"
    with pytest.raises(ValueError, match="Invalid owned Lean dependency"):
        owned_dependencies(tmp_path, set(), "Pollenomics.lean", str(unexpected))


def test_command_namespace_root_is_refused() -> None:
    with pytest.raises(ValueError, match="Pollenomics/Commands.lean"):
        validate_proof_graph({"Pollenomics.lean": ["Pollenomics/Commands.lean"]})
