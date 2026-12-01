"""Selected facet provenance stays bound to source and never mutates records."""

import copy
import hashlib
import json
from typing import Any

import pytest

from tests.unit.collection.sources.neotoma.ancillary_store.selection.native_products import (
    pin,
)


@pytest.fixture
def publication_products(
    capsule_inputs: dict[str, Any], tmp_path: Any
) -> dict[str, Any]:
    from dataclasses import replace

    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.capsule import (
        write_neotoma_ancillary_capsule,
    )
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.context import (
        load_neotoma_ancillary_context,
    )
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.federation import (
        load_neotoma_ancillary_federation,
        write_neotoma_ancillary_federation,
    )
    from bijux_pollenomics.collection.sources.neotoma.capture import (
        NeotomaMetadataResponse,
    )
    from bijux_pollenomics.collection.sources.neotoma.capture.facets import (
        capture_neotoma_dataset_facets,
    )
    from bijux_pollenomics.collection.sources.neotoma.capture.facets.protocol import (
        plan_from_json,
    )

    original = next(
        p
        for p in capsule_inputs["facet_captures"].values()
        if (p / "parent-scope.json").exists()
    )
    plan, _ = plan_from_json(json.loads((original / "request-plan.json").read_bytes()))
    plan = replace(plan, facets=("publications",))
    context = load_neotoma_ancillary_context(
        capsule_inputs["context_directory"],
        expected_manifest_sha256=capsule_inputs["expected_context_sha256"],
        native_archive_directory=capsule_inputs["native_archive_directory"],
    )
    scope = context.current_scope_inputs[plan.roster_sha256]
    facet = tmp_path / "publication-facet"
    captured = capture_neotoma_dataset_facets(
        facet,
        plan=plan,
        scope=scope,
        fetch=lambda url, **kw: NeotomaMetadataResponse(
            url, 200, (), b'{"status":"success","message":"ok","data":[]}'
        ),
    )
    capsule = tmp_path / "publication-capsule"
    write_neotoma_ancillary_capsule(
        capsule,
        context_directory=capsule_inputs["context_directory"],
        expected_context_sha256=capsule_inputs["expected_context_sha256"],
        native_archive_directory=capsule_inputs["native_archive_directory"],
        facet_captures={captured.manifest_sha256: facet},
    )
    sources = {pin(capsule / "manifest.json"): capsule}
    options = {
        "context_directory": capsule_inputs["context_directory"],
        "expected_context_sha256": capsule_inputs["expected_context_sha256"],
        "native_archive_directory": capsule_inputs["native_archive_directory"],
        "capsule_sources": sources,
    }
    federation = tmp_path / "publication-federation"
    write_neotoma_ancillary_federation(federation, **options)
    view = load_neotoma_ancillary_federation(
        federation,
        expected_manifest_sha256=pin(federation / "manifest.json"),
        **{k: v for k, v in options.items() if k != "expected_context_sha256"},
    )
    return {
        "directory": federation,
        "kwargs": {
            **options,
            "expected_manifest_sha256": pin(federation / "manifest.json"),
            "expected_native_archive_sha256": pin(
                options["native_archive_directory"] / "manifest.json"
            ),
        },
        "view": view,
        "capsule": capsule,
    }


def fixture(p: dict[str, Any], tmp_path: Any) -> tuple[Any, Any, Any]:
    row = next(
        r
        for r in p["view"].observations
        if r["kind"] == "facet"
        and r["facet"] == "publications"
        and r["root_identity"]["dataset_id"] == 201
    )
    source = row["root_identity"]
    dataset = source["dataset_id"]
    site = source["site_id"]
    attempt = row["attempts"][-1]
    selection = {
        "schema_version": "neotoma-facet-provenance-selection.v1",
        "entries": [
            {
                "dataset_id": dataset,
                "site_id": site,
                "observation_id": row["observation_id"],
                "capsule_sha256": row["capsule_manifest_sha256"],
                "capture_sha256": row["source_capture_manifest_sha256"],
                "receipt_sha256": attempt["receipt_sha256"],
                "body_sha256": attempt["body_sha256"],
            }
        ],
    }
    content = json.dumps(selection, sort_keys=True).encode()
    path = tmp_path / "selection.json"
    path.write_bytes(content)
    record = {
        "record_id": f"neotoma:site:{site}",
        "tabs": {
            "overview": {"source_site_id": str(site)},
            "samples": {
                "datasets": {
                    "fields": ["dataset_id", "source_dataset_id", "source_payload"],
                    "records": [
                        [f"neotoma:dataset:{dataset}", dataset, {"datasetid": dataset}]
                    ],
                    "record_count": 1,
                }
            },
            "provenance": {
                "publication_capture": {"source_id": "historical-september"}
            },
        },
    }
    return path, hashlib.sha256(content).hexdigest(), [record]


def population_args(records: list[dict[str, Any]], tmp_path: Any) -> dict[str, Any]:
    entries = []
    for record in records:
        site = int(record["tabs"]["overview"]["source_site_id"])
        dataset = record["tabs"]["samples"]["datasets"]["records"][0][1]
        entries.append({"dataset_id": dataset, "site_id": site})
    raw = json.dumps(
        {"schema_version": "neotoma-facet-population.v1", "entries": entries}
    ).encode()
    path = tmp_path / "population.json"
    path.write_bytes(raw)
    return {
        "population_path": path,
        "expected_population_sha256": hashlib.sha256(raw).hexdigest(),
    }


def test_owner_binds_selected_identity_without_modifying_or_publishing_content(
    publication_products: dict[str, Any], tmp_path: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection.scoped_facet_provenance import (
        project_scoped_facet_provenance,
    )

    p = publication_products
    path, pin, records = fixture(p, tmp_path)
    before = copy.deepcopy(records)
    result = project_scoped_facet_provenance(
        p["directory"],
        selection_path=path,
        expected_selection_sha256=pin,
        **population_args(records, tmp_path),
        **p["kwargs"],
    )
    assert records == before and len(result) == 1
    assert result[0].site_id == int(before[0]["tabs"]["overview"]["source_site_id"])
    assert (
        result[0].source_declarations["original_parent_scope"]
        == "authenticated_original_parent_scope"
    )
    assert "source_payload" not in str(result) and "publicationid" not in str(result)


def test_selected_site_mismatch_refused_without_mutating_records(
    publication_products: dict[str, Any], tmp_path: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection.scoped_facet_provenance import (
        project_scoped_facet_provenance,
    )

    p = publication_products
    path, pin, records = fixture(p, tmp_path)
    records[0]["tabs"]["overview"]["source_site_id"] = "999"
    before = copy.deepcopy(records)
    with pytest.raises(ValueError):
        project_scoped_facet_provenance(
            p["directory"],
            selection_path=path,
            expected_selection_sha256=pin,
            **population_args(records, tmp_path),
            **p["kwargs"],
        )
    assert records == before


def test_body_identity_mismatch_refused(
    publication_products: dict[str, Any], tmp_path: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection.scoped_facet_provenance import (
        project_scoped_facet_provenance,
    )

    p = publication_products
    path, _, records = fixture(p, tmp_path)
    selection = json.loads(path.read_bytes())
    selection["entries"][0]["body_sha256"] = "0" * 64
    content = json.dumps(selection, sort_keys=True).encode()
    path.write_bytes(content)
    with pytest.raises(ValueError, match="identity"):
        project_scoped_facet_provenance(
            p["directory"],
            selection_path=path,
            expected_selection_sha256=hashlib.sha256(content).hexdigest(),
            **population_args(records, tmp_path),
            **p["kwargs"],
        )


def test_selection_drift_is_refused(
    publication_products: dict[str, Any], tmp_path: Any, monkeypatch: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
        scoped_facet_provenance as owner,
    )

    p = publication_products
    path, pin, records = fixture(p, tmp_path)
    before = copy.deepcopy(records)
    original = owner.read_neotoma_ancillary_facets

    def mutate(*args: Any, **kwargs: Any) -> Any:
        result = original(*args, **kwargs)
        path.write_bytes(path.read_bytes() + b" ")
        return result

    monkeypatch.setattr(owner, "read_neotoma_ancillary_facets", mutate)
    with pytest.raises(ValueError, match="changed"):
        owner.project_scoped_facet_provenance(
            p["directory"],
            selection_path=path,
            expected_selection_sha256=pin,
            **population_args(records, tmp_path),
            **p["kwargs"],
        )
    assert records == before


@pytest.mark.parametrize(
    "key", ["capsule_sha256", "capture_sha256", "receipt_sha256", "body_sha256"]
)
def test_all_selected_source_pins_are_enforced(
    publication_products: dict[str, Any], tmp_path: Any, key: str
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
        scoped_facet_provenance as owner,
    )

    p = publication_products
    path, _, records = fixture(p, tmp_path)
    selection = json.loads(path.read_bytes())
    selection["entries"][0][key] = "0" * 64
    if key == "capture_sha256":
        selection["entries"][0]["observation_id"] = "0" * 64 + ":/facets/0"
    raw = json.dumps(selection, sort_keys=True).encode()
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        owner.project_scoped_facet_provenance(
            p["directory"],
            selection_path=path,
            expected_selection_sha256=hashlib.sha256(raw).hexdigest(),
            **population_args(records, tmp_path),
            **p["kwargs"],
        )


@pytest.mark.parametrize(
    "change",
    [
        "duplicate_dataset",
        "duplicate_observation",
        "boolean_site",
        "extra_field",
        "invalid_digest",
        "duplicate_key",
    ],
)
def test_selection_rejects_ambiguous_or_malformed_inputs(
    publication_products: dict[str, Any], tmp_path: Any, change: str
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
        scoped_facet_provenance as owner,
    )

    p = publication_products
    path, _, records = fixture(p, tmp_path)
    selection = json.loads(path.read_bytes())
    row = selection["entries"][0]
    if change == "duplicate_dataset":
        selection["entries"].append(
            {**row, "observation_id": row["capture_sha256"] + ":/facets/99"}
        )
    elif change == "duplicate_observation":
        selection["entries"].append({**row, "dataset_id": 202})
    elif change == "boolean_site":
        row["site_id"] = True
    elif change == "extra_field":
        row["source_payload"] = "secret"
    elif change == "invalid_digest":
        row["body_sha256"] = "bad"
    raw = json.dumps(selection, sort_keys=True).encode()
    if change == "duplicate_key":
        raw = b'{"schema_version":"neotoma-facet-provenance-selection.v1","schema_version":"neotoma-facet-provenance-selection.v1","entries":[]}'
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        owner.project_scoped_facet_provenance(
            p["directory"],
            selection_path=path,
            expected_selection_sha256=hashlib.sha256(raw).hexdigest(),
            **population_args(records, tmp_path),
            **p["kwargs"],
        )


def test_selection_of_38_checks_every_identity_without_leaking_payload(
    tmp_path: Any, monkeypatch: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
        scoped_facet_provenance as owner,
    )

    capsule = "a" * 64
    capture = "b" * 64
    declarations = {
        "schema_version": "neotoma-scoped-facet-declarations.v1",
        "capture_utc_start": "x",
        "capture_utc_end": "x",
        "request_utc_start": "x",
        "request_utc_end": "x",
        "request_url": "https://api.neotomadb.org/",
        "original_parent_scope": "authenticated_original_parent_scope",
        "original_scope_role": "development_resource_discovery",
        "current_scope_role": "development_resource_discovery",
        "scientific_admission": "not_asserted",
    }
    entries = []
    records = []
    responses = []
    for i in range(1, 39):
        row = {
            "dataset_id": i,
            "site_id": i,
            "observation_id": capture + ":/facets/" + str(i),
            "capsule_sha256": capsule,
            "capture_sha256": capture,
            "receipt_sha256": "c" * 64,
            "body_sha256": "d" * 64,
        }
        entries.append(row)
        records.append(
            {
                "record_id": f"neotoma:site:{i}",
                "tabs": {
                    "overview": {"source_site_id": str(i)},
                    "samples": {
                        "datasets": {
                            "fields": [
                                "dataset_id",
                                "source_dataset_id",
                                "source_payload",
                            ],
                            "records": [[f"neotoma:dataset:{i}", i, {"datasetid": i}]],
                            "record_count": 1,
                        }
                    },
                    "provenance": {
                        "publication_capture": {"source_id": "historical-september"}
                    },
                },
            }
        )
        responses.append(
            {
                "observation_id": row["observation_id"],
                "source_identity": {"dataset_id": i, "site_id": i},
                "capsule_manifest_sha256": capsule,
                "source_capture_manifest_sha256": capture,
                "receipt_sha256": row["receipt_sha256"],
                "body_sha256": row["body_sha256"],
                "source_declarations": dict(declarations),
                "capture_parent_scope_verification": "authenticated_original_parent_scope",
                "source_assessment_replayed_for_selected_entity": True,
                "terminal_status": "received_complete_unqualified_facet",
                "http_status": 200,
                "body_complete": True,
                "scientific_admission": "not_asserted",
                "body": b"private citation body",
                "source_qualification": {
                    "qualification_status": "qualified_source_schema",
                    "scientific_admission": "not_asserted",
                    "source_payload": {
                        "citation": "private citation text",
                        "primary": True,
                    },
                },
            }
        )
    raw = json.dumps(
        {"schema_version": "neotoma-facet-provenance-selection.v1", "entries": entries}
    ).encode()
    path = tmp_path / "selection.json"
    path.write_bytes(raw)
    before = copy.deepcopy(records)
    calls = []

    def fetch(*args: Any, **kwargs: Any) -> Any:
        calls.append(kwargs["requests"])
        return tuple(responses)

    monkeypatch.setattr(owner, "read_neotoma_ancillary_facets", fetch)
    kwargs = {
        "selection_path": path,
        "expected_selection_sha256": hashlib.sha256(raw).hexdigest(),
        **population_args(records, tmp_path),
        "expected_manifest_sha256": "e" * 64,
        "expected_context_sha256": "f" * 64,
        "expected_native_archive_sha256": "1" * 64,
        "context_directory": tmp_path,
        "native_archive_directory": tmp_path,
        "capsule_sources": {capsule: tmp_path},
    }
    output = owner.project_scoped_facet_provenance(tmp_path, **kwargs)
    assert len(calls) == 1 and len(output) == 38 and records == before
    assert "private citation" not in str(output) and "primary" not in str(output)
    responses[37]["source_qualification"]["scientific_admission"] = "admitted"
    with pytest.raises(ValueError, match="qualification"):
        owner.project_scoped_facet_provenance(tmp_path, **kwargs)
    responses[37]["source_qualification"]["scientific_admission"] = "not_asserted"
    responses[37]["body_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="identity"):
        owner.project_scoped_facet_provenance(tmp_path, **kwargs)
    assert records == before


def test_population_drift_is_refused(
    publication_products: dict[str, Any], tmp_path: Any, monkeypatch: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection import (
        scoped_facet_provenance as owner,
    )

    p = publication_products
    selection, pin, records = fixture(p, tmp_path)
    population = population_args(records, tmp_path)
    original = owner.read_neotoma_ancillary_facets

    def mutate(*args: Any, **kwargs: Any) -> Any:
        result = original(*args, **kwargs)
        population["population_path"].write_bytes(b"changed")
        return result

    monkeypatch.setattr(owner, "read_neotoma_ancillary_facets", mutate)
    with pytest.raises(ValueError, match="changed"):
        owner.project_scoped_facet_provenance(
            p["directory"],
            selection_path=selection,
            expected_selection_sha256=pin,
            **population,
            **p["kwargs"],
        )


def test_population_digest_mismatch_is_refused(
    publication_products: dict[str, Any], tmp_path: Any
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.ancillary_store.selection.scoped_facet_provenance import (
        project_scoped_facet_provenance,
    )

    p = publication_products
    selection, pin, records = fixture(p, tmp_path)
    population = population_args(records, tmp_path)
    population["expected_population_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="population identity"):
        project_scoped_facet_provenance(
            p["directory"],
            selection_path=selection,
            expected_selection_sha256=pin,
            **population,
            **p["kwargs"],
        )
