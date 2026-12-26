"""New provider leads remain source metadata until independently qualified."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.query_delta import compare
from bijux_pollenomics_dev.source_completion.swedish_register.query_leads import assess


def prepared(root: Path) -> Any:
    before = {"status": "success", "data": []}
    after = {
        "status": "success",
        "data": [
            {
                "site": {
                    "siteid": 1,
                    "collectionunitid": 2,
                    "sitename": "Palsa",
                    "unittype": "Section",
                    "datasets": [{"datasetid": 3, "datasettype": "pollen"}],
                }
            }
        ],
    }
    before_raw, after_raw = json.dumps(before).encode(), json.dumps(after).encode()
    delta = compare(before, after)
    delta.update(
        before_source_sha256=hashlib.sha256(before_raw).hexdigest(),
        after_source_sha256=hashlib.sha256(after_raw).hexdigest(),
        after_captured_at="2026-12-24T00:00:00Z",
    )
    site = {
        "status": "success",
        "data": [
            {
                "siteid": 1,
                "sitename": "Palsa",
                "collectionunits": [
                    {
                        "collectionunitid": 2,
                        "collectionunittype": "Section",
                        "datasets": [
                            {"datasetid": 3, "datasettype": "pollen"},
                            {"datasetid": 4, "datasettype": "geochronologic"},
                        ],
                    }
                ],
            }
        ],
    }
    dataset = {
        "status": "success",
        "data": [
            {
                "site": {
                    "siteid": 1,
                    "collectionunitid": 2,
                    "unittype": "Section",
                    "datasets": [
                        {
                            "datasetid": 3,
                            "datasettype": "pollen",
                            "agerange": [{"ageyoung": -53, "units": "cal BP"}],
                        }
                    ],
                }
            }
        ],
    }
    sources = []
    for kind, native_id, endpoint, body in (
        ("site", 1, "sites", site),
        ("dataset", 3, "datasets", dataset),
    ):
        relative = f"{kind}.json"
        raw = json.dumps(body).encode()
        (root / relative).write_bytes(raw)
        sources.append(
            {
                "kind": kind,
                "native_id": native_id,
                "path": relative,
                "url": f"https://api.neotomadb.org/v2.0/data/{endpoint}/{native_id}",
                "http_status": 200,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "captured_utc": "2026-12-24T00:01:00Z",
            }
        )
    return (
        before_raw,
        after_raw,
        delta,
        {"schema_version": "neotoma-query-lead-capture.v1", "sources": sources},
    )


def test_new_section_keeps_source_age_label_and_unassessed_admission(
    tmp_path: Path,
) -> None:
    before, after, delta, manifest = prepared(tmp_path)
    result = assess(before, after, delta, manifest, tmp_path)
    assert len(result["leads"]) == 1
    lead = result["leads"][0]
    assert lead["provider_unit_type"] == "Section"
    assert lead["unit_type_consistency"] == "matching"
    assert lead["query_membership"] == "added_in_after_query"
    assert lead["country_assignment"] == "unassessed"
    assert lead["provider_reported_age_ranges"][0]["ageyoung"] == -53
    assert lead["linked_geochronologic_dataset_ids"] == [4]
    assert (
        lead["source_rights"]
        == lead["chronology_selection"]
        == lead["lra_admission"]
        == "unassessed"
    )


def test_delta_or_provider_body_tampering_is_refused(tmp_path: Path) -> None:
    before, after, delta, manifest = prepared(tmp_path)
    altered = deepcopy(delta)
    altered["sites"]["added"] = []
    with pytest.raises(ValueError, match="does not reproduce"):
        assess(before, after, altered, manifest, tmp_path)
    (tmp_path / "site.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="capture identity"):
        assess(before, after, delta, manifest, tmp_path)


def test_wrong_dataset_owner_is_refused_even_with_matching_source_hash(
    tmp_path: Path,
) -> None:
    before, after, delta, manifest = prepared(tmp_path)
    path = tmp_path / "dataset.json"
    body = json.loads(path.read_text())
    body["data"][0]["site"]["collectionunitid"] = 99
    raw = json.dumps(body).encode()
    path.write_bytes(raw)
    next(row for row in manifest["sources"] if row["kind"] == "dataset")["sha256"] = (
        hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(ValueError, match="dataset owner"):
        assess(before, after, delta, manifest, tmp_path)


def test_unit_type_conflict_remains_explicit(tmp_path: Path) -> None:
    before, after, delta, manifest = prepared(tmp_path)
    path = tmp_path / "dataset.json"
    body = json.loads(path.read_text())
    body["data"][0]["site"]["unittype"] = "Core"
    raw = json.dumps(body).encode()
    path.write_bytes(raw)
    next(row for row in manifest["sources"] if row["kind"] == "dataset")["sha256"] = (
        hashlib.sha256(raw).hexdigest()
    )
    result = assess(before, after, delta, manifest, tmp_path)
    assert result["leads"][0]["unit_type_consistency"] == "conflict"
    assert result["leads"][0]["physical_receptor"] == "unassessed"


def test_added_dataset_on_existing_site_is_not_silently_omitted(tmp_path: Path) -> None:
    _, old_after, _, manifest = prepared(tmp_path)
    before = json.loads(old_after)
    after = deepcopy(before)
    after["data"][0]["site"]["datasets"].append(
        {"datasetid": 9, "datasettype": "pollen"}
    )
    before_raw, after_raw = json.dumps(before).encode(), json.dumps(after).encode()
    delta = compare(before, after)
    delta.update(
        before_source_sha256=hashlib.sha256(before_raw).hexdigest(),
        after_source_sha256=hashlib.sha256(after_raw).hexdigest(),
        after_captured_at="2026-12-24T00:00:00Z",
    )
    with pytest.raises(ValueError, match="separate source review"):
        assess(before_raw, after_raw, delta, manifest, tmp_path)


def test_new_site_with_no_dataset_is_not_silently_omitted(tmp_path: Path) -> None:
    before_raw, after_raw, _, manifest = prepared(tmp_path)
    before, after = json.loads(before_raw), json.loads(after_raw)
    after["data"][0]["site"]["datasets"] = []
    after_raw = json.dumps(after).encode()
    delta = compare(before, after)
    delta.update(
        before_source_sha256=hashlib.sha256(before_raw).hexdigest(),
        after_source_sha256=hashlib.sha256(after_raw).hexdigest(),
        after_captured_at="2026-12-24T00:00:00Z",
    )
    manifest["sources"] = [row for row in manifest["sources"] if row["kind"] == "site"]
    with pytest.raises(ValueError, match="separate source review"):
        assess(before_raw, after_raw, delta, manifest, tmp_path)


@pytest.mark.parametrize(
    ("kind", "path"),
    [
        ("site", ("siteid",)),
        ("site", ("collectionunits", 0, "collectionunitid")),
        ("site", ("collectionunits", 0, "datasets", 0, "datasetid")),
        ("dataset", ("site", "siteid")),
        ("dataset", ("site", "collectionunitid")),
        ("dataset", ("site", "datasets", 0, "datasetid")),
    ],
)
@pytest.mark.parametrize("coercion", [float, lambda value: True])
def test_provider_owner_ids_refuse_float_and_boolean_aliases(
    tmp_path: Path, kind: str, path: tuple[Any, ...], coercion: Any
) -> None:
    before, after, delta, manifest = prepared(tmp_path)
    file = tmp_path / f"{kind}.json"
    body = json.loads(file.read_text())
    item = body["data"][0]
    for key in path[:-1]:
        item = item[key]
    item[path[-1]] = coercion(item[path[-1]])
    raw = json.dumps(body).encode()
    file.write_bytes(raw)
    next(row for row in manifest["sources"] if row["kind"] == kind)["sha256"] = (
        hashlib.sha256(raw).hexdigest()
    )
    with pytest.raises(ValueError):
        assess(before, after, delta, manifest, tmp_path)
