"""Bounded source text leads do not establish receptor or publication rights."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register import coastal_leads
from bijux_pollenomics_dev.source_completion.swedish_register.capture import RELATIONAL
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    write_register,
)


def test_coastal_leads_keep_source_owner_and_withhold_receptor_and_rights(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    relational = tmp_path / RELATIONAL
    relational.mkdir(parents=True)
    manifest_bytes = json.dumps({"source_snapshot_id": "snapshot"}).encode()
    (relational / "manifest.json").write_bytes(manifest_bytes)
    site: dict[str, Any] = {
        "site_id": "s",
        "source_site_id": 1,
        "country_code": "SE",
        "source_payload": {"description": "riverside lagoon"},
    }
    unit: dict[str, Any] = {
        "site_id": "s",
        "collection_unit_id": "u",
        "country_code": "SE",
        "source_payload": {"depositionalenvironment": "Lacustrine"},
    }
    register = reconcile_register([site], [unit], [], [], [], set())
    path = tmp_path / "artifacts/register.parquet"
    write_register(
        register,
        repository=tmp_path,
        output=path,
        source_snapshot="snapshot",
        relational_manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        screen_sha256="b" * 64,
        query_sha256="c" * 64,
        query_captured_at="capture",
    )
    monkeypatch.setattr(
        coastal_leads,
        "_surface",
        lambda _root, _manifest, name: [site] if name == "sites" else [unit],
    )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    report = coastal_leads.coastal_leads(tmp_path, path, digest)
    assert report["selected_site_count"] == report["selected_unit_count"] == 1
    assert report["source_environment_counts"] == {"Lacustrine": 1}
    assert report["leads"] == [
        {
            "site_id": "s",
            "source_site_id": 1,
            "source_name": None,
            "matching_units": [
                {
                    "collection_unit_id": "u",
                    "source_depositional_environment": "Lacustrine",
                }
            ],
            "receptor_status": "unresolved",
            "rights_status": "unassessed",
        }
    ]
    assert "no marine receptor" in report["scope"]
    with pytest.raises(ValueError, match="Register bytes"):
        coastal_leads.coastal_leads(tmp_path, path, "0" * 64)
    unit["site_id"] = "other"
    with pytest.raises(ValueError, match="outside"):
        coastal_leads.coastal_leads(tmp_path, path, digest)
