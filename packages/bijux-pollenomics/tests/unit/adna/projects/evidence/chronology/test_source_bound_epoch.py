"""The opt-in epoch cannot silently change historical output semantics."""

from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.chronology_epoch import (
    source_bound_chronology,
    source_bound_chronology_epoch,
)
from bijux_pollenomics.adna.projects.evidence.chronology import source_bound
from bijux_pollenomics.adna.projects.evidence.chronology.materialization import (
    materialize_project_sample_chronology_library,
)
from bijux_pollenomics.adna.projects.evidence.chronology.resolution import (
    _resolve_chronology_source,
)
from bijux_pollenomics.adna.projects.sample_master.service import (
    materialize_sample_master_library,
)
from tests.unit.adna.projects.evidence.chronology.test_elapsed_age_evidence import (
    _master,
)


def test_epoch_preserves_legacy_class_and_scopes_corrected_behavior() -> None:
    row = _master("5155 BP")

    def resolve() -> str:
        return _resolve_chronology_source(
            master_row=row,
            site_row=None,
            dating_basis="mixed_radiocarbon_and_archaeological_context",
        ).chronology_evidence_class

    assert resolve() == "direct_radiocarbon_date"
    with pytest.raises(RuntimeError), source_bound_chronology_epoch():
        assert resolve() == "unresolved"
        raise RuntimeError("controlled failure")
    assert resolve() == "direct_radiocarbon_date"


def test_versioned_view_scopes_builder_without_writing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    class Row:
        def as_dict(self) -> dict[str, str]:
            return {"policy": "source-bound" if source_bound_chronology() else "legacy"}

    monkeypatch.setattr(
        source_bound, "build_project_sample_chronology_rows", lambda *_: (Row(),)
    )
    view = source_bound.build_source_bound_chronology_view(tmp_path, "project")
    assert view == {
        "schema_version": "animal-project-sample-chronology.v2",
        "chronology_policy": "source-bound-v2",
        "source_authentication": "not_verified",
        "project_accession": "project",
        "row_count": 1,
        "rows": [{"policy": "source-bound"}],
    }
    assert not source_bound_chronology()
    assert list(tmp_path.iterdir()) == []


def test_source_bound_scope_refuses_legacy_materializers(tmp_path: Path) -> None:
    with source_bound_chronology_epoch():
        for writer in (
            materialize_project_sample_chronology_library,
            materialize_sample_master_library,
        ):
            with pytest.raises(ValueError, match="cannot write legacy v1"):
                writer(tmp_path)
    assert list(tmp_path.iterdir()) == []
