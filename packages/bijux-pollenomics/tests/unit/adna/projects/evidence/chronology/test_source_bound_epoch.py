"""The opt-in epoch cannot silently change historical output semantics."""

from hashlib import sha256
import json
import os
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
    _source_text,
)
from bijux_pollenomics.adna.projects.evidence.chronology.rows import (
    build_project_sample_chronology_rows,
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
    assert _source_text(None) == "None"
    with pytest.raises(RuntimeError), source_bound_chronology_epoch():
        assert resolve() == "unresolved"
        assert _source_text(None) == ""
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
        "source_completeness": "not_verified",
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


def test_source_bound_view_refuses_empty_recovery(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        source_bound, "build_project_sample_chronology_rows", lambda *_: ()
    )
    with pytest.raises(ValueError, match="no recovered sample rows"):
        source_bound.build_source_bound_chronology_view(tmp_path, "project")
    assert not source_bound_chronology()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(
    not os.environ.get("BIJUX_ANIMAL_CHRONOLOGY_SOURCE_ROOT"),
    reason="retained source root not selected",
)
def test_selected_retained_roots_replay_legacy_and_source_bound_views() -> None:
    root = Path(os.environ["BIJUX_ANIMAL_CHRONOLOGY_SOURCE_ROOT"])
    base = root / "adna/governance/source_library/papers"
    sources = {
        "10.1126-science.aao3297/supplementary/aao3297_tables11.xlsx": "bff93c33770648d645f48284bc334fa55dd27341b99903f27a29c8195ab14d31",
        "10.1126-science.aao3297/supplementary/aao3297_tables15.xlsx": "a5c81d6140129165b6606b77e22a787e47cebe93b7c40652b8228aead0e8b336",
        "10.1038-s41586-021-04018-9/supplementary/41586_2021_4018_MOESM5_ESM.xlsx": "e6367f3a2b877d7940e520dd90bc3066b9530b7dac738de5b35ade9ba4a91640",
        "10.1038-s42003-021-02794-8/supplementary/42003_2021_2794_MOESM4_ESM.zip": "a4f7d6f164c534daa2ef7bf2e214a66b39a9e7d2005cc27e4bf170b8119a376d",
    }
    for path, digest in sources.items():
        assert sha256((base / path).read_bytes()).hexdigest() == digest
    expected = {
        "PRJEB22390": (
            42,
            "27a1fa8e682909bc2afc3b33a442cc1627060dc300d7c376efca540bd1fdfeec",
        ),
        "PRJEB44430": (
            264,
            "5208f148bd88a78421734997f8d9e26be3dee6787e2821e33bbd72c8449a54a4",
        ),
        "PRJEB36540": (
            190,
            "525926d81538b329b97720f0a867819e59f3206e86d37f83f27fd92551686b0d",
        ),
    }
    for project, (count, digest) in expected.items():
        legacy = [
            row.as_dict() for row in build_project_sample_chronology_rows(root, project)
        ]
        encoded = json.dumps(legacy, sort_keys=True, separators=(",", ":")).encode()
        assert len(legacy) == count and sha256(encoded).hexdigest() == digest
        view = source_bound.build_source_bound_chronology_view(root, project)
        assert view["row_count"] == count
        rows = view["rows"]
        assert isinstance(rows, list)
        if project == "PRJEB22390":
            assert all(
                row["chronology_evidence_class"] == "unresolved"
                and row["time_start_bp"] is None
                and row["time_end_bp"] is None
                for row in rows
            )
        if project == "PRJEB44430":
            by_label = {row["preferred_sample_label"]: row for row in rows}
            assert (
                by_label["Arz15_Rus_m650"]["chronology_precision_posture"]
                == "contextual_interval"
            )
            assert (
                by_label["Tarpan_Ukr_1868"]["chronology_evidence_class"]
                == "historical_or_recent_date"
            )
        if project == "PRJEB36540":
            assert (
                sum(
                    row["chronology_evidence_class"] == "broad_period_label"
                    and row["chronology_text"] == "Epipaleolithic"
                    for row in rows
                )
                == 4
            )
