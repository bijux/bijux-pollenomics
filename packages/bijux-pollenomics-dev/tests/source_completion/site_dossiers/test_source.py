"""Dossier source snapshots cannot outlive changed inputs or authorities."""

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_dossiers import (
    source,
)


def test_dossier_source_and_authority_mutations_refuse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = tmp_path / "context.json"
    authority = tmp_path / "authority.json"
    context.write_bytes(b"context")
    authority.write_bytes(b"authority")

    class Evidence:
        def input_records(self) -> list[dict[str, Any]]:
            return [{"path": "native", "sha256": "initial"}]

        def assert_unchanged(self) -> None:
            return None

    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *args: Evidence())
    inputs = source.DossierInputs(
        tmp_path, context, "pin", tmp_path, tmp_path, context, b"context", None, None
    )
    prepared = source.PreparedDossiers(
        [],
        {},
        inputs,
        ((context, b"context", 64),),
        [{"path": "native", "sha256": "initial"}],
        ((str(authority), sha256(b"authority").hexdigest()),),
    )
    prepared.assert_unchanged()
    context.write_bytes(b"changed")
    with pytest.raises(ValueError, match="source changed"):
        prepared.assert_unchanged()
    context.write_bytes(b"context")
    authority.write_bytes(b"changed")
    with pytest.raises(ValueError, match="authority changed"):
        prepared.assert_unchanged()
