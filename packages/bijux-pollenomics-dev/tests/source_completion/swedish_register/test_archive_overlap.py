"""Unqualified archive leads cannot become quantified fresh observations."""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]
import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.archive_overlap import (
    overlap,
    render_overlap,
    write_overlap,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    write_register,
)


def source_register(root: Path, *, availability_sha256: str = "c" * 64) -> Any:
    (root / "artifacts").mkdir()
    site = {"site_id": "neotoma:site:1", "source_site_id": 1, "country_code": "SE"}
    unit = {
        "site_id": "neotoma:site:1",
        "collection_unit_id": "neotoma:collection-unit:2",
        "country_code": "SE",
    }
    register = reconcile_register([site], [unit], [], [], [], set())
    path = root / "artifacts/register.parquet"
    write_register(
        register,
        repository=root,
        output=path,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
        query_membership_sha256="d" * 64,
        availability_sha256=availability_sha256,
    )
    return path


def report() -> Any:
    return {
        "relational_manifest_sha256": "a" * 64,
        "neotoma_inventory": {"source_sha256": "b" * 64},
        "source_capture_utc": "2026-10-01T00:00:00Z",
        "cross_archive_leads": [
            {
                "core_handle": "SAMBOTOT",
                "pangaea_pollen_doi": "10.1/example",
                "neotoma_site_id": 1,
                "neotoma_core_id": 2,
                "decision": "refused_as_fresh_cohort_core_handle_collides_with_retained_core",
            }
        ],
        "epd_metadata_screen": {
            "named_leads": [
                {
                    "core_handle": "ADRAN",
                    "pangaea_pollen_doi": "10.1/other",
                    "profile_conditions_of_access": "access rights needed",
                    "retained_neotoma_identity": None,
                    "decision": "metadata_lead_only_core_alias_and_selected_age_model_unresolved",
                }
            ]
        },
    }


def test_bounded_overlap_retains_unknown_gains(tmp_path: Path) -> None:
    source = source_register(tmp_path)
    records = overlap(pq.read_table(source), report(), "c" * 64, "d" * 64)
    assert [row["core_handle"] for row in records] == ["ADRAN", "SAMBOTOT"]
    assert all(row["fresh_cores_admitted_by_checked_metadata"] == 0 for row in records)
    assert all(row["additional_counts_upper"] == "unknown" for row in records)
    assert all(row["additional_usable_ages_upper"] == "unknown" for row in records)
    assert records[0]["access_declaration"] == "access rights needed"
    image = ET.fromstring(render_overlap(records, "d" * 64, "c" * 64))
    element = image.find("{http://www.w3.org/2000/svg}metadata")
    assert element is not None and element.text is not None
    metadata = json.loads(element.text)
    assert metadata == {"register_sha256": "d" * 64, "archive_report_sha256": "c" * 64}
    text = " ".join(node.text or "" for node in image.iter())
    assert "1 retained site/unit matches" in text
    assert "1 unresolved identities" in text
    assert "gains: unknown" in text


def test_changed_owner_or_report_identity_is_refused(tmp_path: Path) -> None:
    source = source_register(tmp_path)
    value = report()
    value["cross_archive_leads"][0]["neotoma_core_id"] = 99
    with pytest.raises(ValueError, match="unit differs"):
        overlap(pq.read_table(source), value, "c" * 64, "d" * 64)
    value = report()
    value["cross_archive_leads"][0]["decision"] = "independent_fresh_core"
    with pytest.raises(ValueError, match="independent review"):
        overlap(pq.read_table(source), value, "c" * 64, "d" * 64)
    report_file = tmp_path / "artifacts/report.json"
    report_file.write_text(json.dumps(report()))
    with pytest.raises(ValueError, match="expected identity"):
        write_overlap(
            tmp_path,
            source,
            hashlib.sha256(source.read_bytes()).hexdigest(),
            report_file,
            "0" * 64,
            tmp_path / "artifacts/gains.csv",
        )
    assert not (tmp_path / "artifacts/gains.csv").exists()


@pytest.mark.parametrize("field", ["neotoma_site_id", "neotoma_core_id"])
@pytest.mark.parametrize("coercion", [float, lambda value: True])
def test_present_archive_owner_ids_refuse_numeric_aliases(
    tmp_path: Path, field: str, coercion: Any
) -> None:
    source = source_register(tmp_path)
    value = report()
    lead = value["cross_archive_leads"][0]
    lead[field] = coercion(lead[field])
    with pytest.raises(ValueError):
        overlap(pq.read_table(source), value, "c" * 64, "d" * 64)


@pytest.mark.parametrize("unit_id", [2, 99])
@pytest.mark.parametrize("nested", [False, True])
def test_orphan_unit_is_refused_against_validated_register(
    tmp_path: Path, unit_id: int, nested: bool
) -> None:
    source = source_register(tmp_path)
    value = report()
    lead = value["cross_archive_leads"][0]
    owner = {"neotoma_site_id": None, "neotoma_core_id": unit_id}
    if nested:
        lead["retained_neotoma_identity"] = owner
    else:
        lead.update(owner)
    with pytest.raises(ValueError, match="site and unit"):
        overlap(pq.read_table(source), value, "c" * 64, "d" * 64)


def test_retained_site_without_unit_is_refused(tmp_path: Path) -> None:
    source = source_register(tmp_path)
    value = report()
    value["cross_archive_leads"][0]["neotoma_core_id"] = None
    with pytest.raises(ValueError):
        overlap(pq.read_table(source), value, "c" * 64, "d" * 64)


@pytest.mark.parametrize("output_format", ["csv", "svg"])
def test_bound_archive_output_preserves_unresolved_and_valid_pairs(
    tmp_path: Path, output_format: str
) -> None:
    value = report()
    value["epd_metadata_screen"]["named_leads"][0]["retained_neotoma_identity"] = {
        "neotoma_site_id": None,
        "neotoma_core_id": None,
    }
    raw = json.dumps(value).encode()
    report_sha = hashlib.sha256(raw).hexdigest()
    source = source_register(tmp_path, availability_sha256=report_sha)
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    report_file = tmp_path / "artifacts/report.json"
    report_file.write_bytes(raw)
    output = tmp_path / "artifacts" / f"overlap.{output_format}"
    assert (
        write_overlap(
            tmp_path, source, source_sha, report_file, report_sha, output, output_format
        )
        == 2
    )
    if output_format == "csv":
        with output.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert rows[0]["retained_site_id"] == rows[0]["retained_unit_id"] == ""
        assert rows[1]["retained_site_id"] == "1"
        assert rows[1]["retained_unit_id"] == "2"
        assert all(row["additional_counts_upper"] == "unknown" for row in rows)
        assert all(
            row["fresh_cores_admitted_by_checked_metadata"] == "0" for row in rows
        )
        assert all(row["register_sha256"] == source_sha for row in rows)
        assert all(row["archive_report_sha256"] == report_sha for row in rows)
    else:
        image = ET.fromstring(output.read_bytes())
        text = " ".join(node.text or "" for node in image.iter())
        assert "1 retained site/unit matches" in text
        assert "1 unresolved identities" in text
        assert "gains: unknown" in text
    assert report_file.read_bytes() == raw
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha
