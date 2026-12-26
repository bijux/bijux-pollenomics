"""A refresh must not erase source presence or coerce invalid counts."""

from copy import deepcopy
import hashlib

import pytest

from bijux_pollenomics.collection.sources.neotoma import refresh_review


def baseline() -> dict:
    value = {
        "schema_version": "neotoma-refresh-baseline.v1",
        "source_family": "neotoma",
        "identity": {
            "build_id": "build",
            "source_snapshot_id": "source",
            "optional": None,
            "raw_generated_on": None,
            "relational_materialization_sha256": "a" * 64,
            "compact_sha256": "b" * 64,
            "lineage_sha256": "c" * 64,
        },
        "schemas": {
            "relational_snapshot": "snapshot",
            "relational_manifest": "manifest",
            "compact_lineage": "lineage",
            "upstream_archive_contract": {
                "source": "Neotoma",
                "endpoint_template": "endpoint",
                "datasettype": "pollen",
                "part_count": 1,
            },
            "surfaces": {},
        },
        "counts": {
            "sites": 4,
            "raw_download_rows": 1,
            "raw_archive_parts": 1,
            "raw_requested_datasets": 1,
            "raw_downloaded_datasets": 1,
            "compact_records": 1,
        },
        "input_artifacts": {
            "raw_archive": {
                "path": "raw",
                "manifest_sha256": "a" * 64,
                "part_sha256": {},
            },
            "relational_detail": {"path": "rel", "materialization_sha256": "b" * 64},
            "compact_site_layer": {"path": "compact", "sha256": "c" * 64},
            "compact_lineage": {"path": "lineage", "sha256": "d" * 64},
        },
    }
    return rehash(value)


def rehash(value: dict) -> dict:
    value.pop("baseline_id", None)
    value["baseline_id"] = (
        "sha256:" + hashlib.sha256(refresh_review._canonical_json(value)).hexdigest()
    )
    return value


@pytest.mark.parametrize("missing_on", ["prior", "candidate"])
def test_missing_and_null_identity_are_not_equal(missing_on: str) -> None:
    prior = baseline()
    candidate = deepcopy(prior)
    changed = prior if missing_on == "prior" else candidate
    del changed["identity"]["optional"]
    rehash(changed)
    result = refresh_review.build_neotoma_refresh_review(prior, candidate)
    assert result["status"] == "review_required"
    assert result["fixed_point"] is False
    assert result["baseline_update_permitted"] is False
    assert result["zero_diff_proof"]["identity_equal"] is False
    row = result["changes"][0]
    assert row["prior_present"] == (missing_on != "prior")
    assert row["candidate_present"] == (missing_on != "candidate")
    text = refresh_review.render_neotoma_refresh_review_markdown(result)
    assert "`missing`" in text
    assert "`null`" in text


@pytest.mark.parametrize("invalid", [1.0, True, -1, None])
def test_invalid_count_cannot_become_fixed_point(invalid: object) -> None:
    prior = baseline()
    candidate = deepcopy(prior)
    candidate["counts"]["sites"] = invalid
    rehash(candidate)
    result = refresh_review.build_neotoma_refresh_review(prior, candidate)
    assert result["status"] == "refused"
    assert result["refusal_reasons"] == ["invalid_candidate_baseline"]
    assert "count" in result["validation_errors"]["candidate"]


def test_refused_markdown_does_not_claim_comparison_succeeded() -> None:
    result = refresh_review.build_neotoma_refresh_review(baseline(), None)
    markdown = refresh_review.render_neotoma_refresh_review_markdown(result)
    assert "refused" in markdown
    assert "byte- and count-equivalent" not in markdown
    assert "missing_candidate_baseline" in markdown


@pytest.mark.parametrize(
    ("section", "path"),
    [
        ("identity", ("compact_sha256",)),
        ("counts", ("raw_download_rows",)),
        ("schemas", ("upstream_archive_contract", "part_count")),
        ("input_artifacts", ("compact_lineage", "sha256")),
    ],
)
def test_missing_required_field_in_both_is_not_a_fixed_point(
    section: str, path: tuple[str, ...]
) -> None:
    value = baseline()
    target = value[section]
    for component in path[:-1]:
        target = target[component]
    del target[path[-1]]
    rehash(value)
    result = refresh_review.build_neotoma_refresh_review(value, value)
    assert result["status"] == "review_required"
    assert result["baseline_update_permitted"] is False
    assert result["zero_diff_proof"][f"{section}_equal"] is False
    assert any(c["change_kind"] == "missing_in_both" for c in result["changes"])


def test_scalar_type_changes_are_not_equal_under_python_numeric_coercion() -> None:
    prior = baseline()
    candidate = deepcopy(prior)
    prior["identity"]["optional"] = 1
    candidate["identity"]["optional"] = True
    rehash(prior)
    rehash(candidate)
    result = refresh_review.build_neotoma_refresh_review(prior, candidate)
    assert result["status"] == "review_required"
    assert result["zero_diff_proof"]["identity_equal"] is False


@pytest.mark.parametrize("invalid", [1.0, True, -1, None])
def test_invalid_upstream_part_count_is_refused(invalid: object) -> None:
    prior = baseline()
    candidate = deepcopy(prior)
    candidate["schemas"]["upstream_archive_contract"]["part_count"] = invalid
    rehash(candidate)
    result = refresh_review.build_neotoma_refresh_review(prior, candidate)
    assert result["status"] == "refused"
    assert "part count" in result["validation_errors"]["candidate"]


@pytest.mark.parametrize("kind", ["surface_schemas", "raw_parts"])
def test_invalid_mapping_cannot_be_a_fixed_point(kind: str) -> None:
    value = baseline()
    if kind == "surface_schemas":
        value["schemas"]["surfaces"] = None
    else:
        value["input_artifacts"]["raw_archive"]["part_sha256"] = None
    rehash(value)
    result = refresh_review.build_neotoma_refresh_review(value, value)
    assert result["refusal_reasons"] == [
        "invalid_candidate_baseline",
        "invalid_prior_baseline",
    ]
    assert set(result["validation_errors"]) == {"prior", "candidate"}


def test_unreviewed_top_level_content_is_not_silently_ignored() -> None:
    prior = baseline()
    candidate = deepcopy(prior)
    candidate["unexpected"] = "unreviewed"
    rehash(candidate)
    result = refresh_review.build_neotoma_refresh_review(prior, candidate)
    assert result["status"] == "refused"
    assert "baseline fields" in result["validation_errors"]["candidate"]


@pytest.mark.parametrize(
    ("section", "path", "bad"),
    [
        ("identity", ("compact_sha256",), None),
        ("identity", ("lineage_sha256",), "not-a-digest"),
        ("identity", ("source_snapshot_id",), True),
        ("input_artifacts", ("compact_site_layer", "path"), None),
        ("input_artifacts", ("compact_site_layer", "path"), "../escape"),
        ("input_artifacts", ("compact_lineage", "sha256"), None),
        ("input_artifacts", ("raw_archive", "manifest_sha256"), "short"),
        ("schemas", ("relational_snapshot",), None),
        ("schemas", ("upstream_archive_contract", "source"), False),
    ],
)
def test_invalid_producer_fields_are_refused_even_when_both_sides_match(
    section: str, path: tuple[str, ...], bad: object
) -> None:
    value = baseline()
    target = value[section]
    for component in path[:-1]:
        target = target[component]
    target[path[-1]] = bad
    rehash(value)
    result = refresh_review.build_neotoma_refresh_review(value, value)
    assert result["status"] == "refused"
    assert result["baseline_update_permitted"] is False
    assert set(result["validation_errors"]) == {"prior", "candidate"}


def test_nullable_raw_generation_date_is_retained() -> None:
    value = baseline()
    assert value["identity"]["raw_generated_on"] is None
    assert (
        refresh_review.build_neotoma_refresh_review(value, value)["status"]
        == "fixed_point"
    )


@pytest.mark.parametrize("side", ["prior", "candidate"])
@pytest.mark.parametrize(
    "kind",
    [
        "float_count",
        "null_count",
        "null_digest",
        "null_identity",
        "null_schemas",
        "null_counts",
        "null_input_artifacts",
    ],
)
def test_writer_emits_machine_and_markdown_refusals_for_invalid_count(
    tmp_path, monkeypatch: pytest.MonkeyPatch, side: str, kind: str
) -> None:
    import json

    valid = baseline()
    invalid = deepcopy(valid)
    if kind == "null_digest":
        invalid["identity"]["compact_sha256"] = None
    elif kind in {
        "null_identity",
        "null_schemas",
        "null_counts",
        "null_input_artifacts",
    }:
        invalid[kind.removeprefix("null_")] = None
    else:
        invalid["counts"]["sites"] = 1.0 if kind == "float_count" else None
    rehash(invalid)
    prior = invalid if side == "prior" else valid
    candidate = invalid if side == "candidate" else valid
    prior_path = tmp_path / "baseline.json"
    prior_path.write_text(json.dumps(prior))
    monkeypatch.setattr(
        refresh_review, "build_neotoma_refresh_baseline", lambda **_: candidate
    )
    output = tmp_path / "review.json"
    markdown = tmp_path / "review.md"
    refresh_review.write_neotoma_refresh_review(
        output,
        baseline_path=prior_path,
        raw_archive_root=tmp_path,
        relational_root=tmp_path,
        compact_geojson_path=prior_path,
        lineage_path=prior_path,
        markdown_path=markdown,
    )
    result = json.loads(output.read_bytes())
    assert result["status"] == "refused"
    assert result["baseline_update_permitted"] is False
    assert result["refusal_reasons"] == [f"invalid_{side}_baseline"]
    expected_state = "float" if kind == "float_count" else "null"
    assert expected_state in result["validation_errors"][side]
    text = markdown.read_text()
    assert expected_state in text
    assert f"invalid_{side}_baseline" in text
    assert f"Invalid {side} baseline" in text
    assert "byte- and count-equivalent" not in text


def test_missing_prior_and_invalid_candidate_are_both_reported() -> None:
    invalid = baseline()
    invalid["counts"] = None
    rehash(invalid)
    result = refresh_review.build_neotoma_refresh_review(None, invalid)
    assert result["status"] == "refused"
    assert result["refusal_reasons"] == [
        "invalid_candidate_baseline",
        "missing_prior_baseline",
    ]
    assert "counts: null" in result["validation_errors"]["candidate"]
    text = refresh_review.render_neotoma_refresh_review_markdown(result)
    assert "missing_prior_baseline" in text and "counts: null" in text
