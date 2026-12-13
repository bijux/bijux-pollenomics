"""Clicked source facets match native identities independently of display anchors."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics.analysis.propagation.source_chronology import (
    SOURCE_NODE_CONFIG_DIGEST,
    SourceNodeContext,
    derive_neotoma_source_chronology_nodes,
)
from bijux_pollenomics.reporting.map_document import template
from bijux_pollenomics.reporting.source_chronology.features import build_atlas_feature

from .....analysis.propagation.source_chronology.support import source_rows
from ..chronology import test_age_depth_diagram as age
from ..support import run_node_json, template_block
from .test_pollen_diagram import add_row, decoded, set_cell
from .test_pollen_small_multiples import add_variable, script


@pytest.fixture
def tabs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    result = decoded(cast(dict[str, Any], age.projected_tabs(tmp_path, monkeypatch)))
    add_variable(result)
    return result


def feature(
    tabs: dict[str, Any],
    *,
    level: str = "source_taxon",
    taxon: object = 51,
    ids: list[str] | None = None,
    code: str = "CROP",
) -> dict[str, Any]:
    """Derive real source nodes and project the real map feature fields."""
    rows = source_rows(
        taxon_id=taxon, taxon_name="Native source name", source_code=code
    )
    provenance = tabs["provenance"]
    sample_table = tabs["samples"]["samples"]
    sample_id = sample_table["records"][0][sample_table["fields"].index("sample_id")]
    for table in rows.values():
        for row in table:
            row.update(
                site_id=tabs["overview"]["site_id"],
                source_snapshot_id=provenance["source_snapshot_id"],
                build_id=provenance["build_id"],
            )
            for field in ("sample_id", "source_record_id", "subject_id"):
                if field in row:
                    row[field] = sample_id
    native_ids = ids if ids is not None else [f"neotoma:variable:{taxon}"]
    observation, variable = rows["observations"][0], rows["variables"][0]
    rows["observations"] = [
        {
            **observation,
            "observation_id": f"selected-source:{index}",
            "variable_id": value,
        }
        for index, value in enumerate(native_ids)
    ]
    if level == "source_ecological_code" and len(native_ids) == 1:
        rows["observations"].append(
            {**rows["observations"][0], "observation_id": "selected-source:other"}
        )
    rows["variables"] = [{**variable, "variable_id": value} for value in native_ids]
    result = derive_neotoma_source_chronology_nodes(
        **rows,
        context=SourceNodeContext(
            config_digest=SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id=provenance["source_snapshot_id"],
            build_id=provenance["build_id"],
        ),
    )
    node = next(node for node in result.nodes if node.node_level == level)
    projected = cast(dict[str, Any], build_atlas_feature(node))
    # This synthetic fixture's independently built node uses synthetic observation
    # names; bind its witness to the corresponding native fixture identities.
    table = tabs["pollen_composition"]
    native = [dict(zip(table["fields"], row, strict=False)) for row in table["records"]]
    selected = []
    for row in native:
        if (
            row["sample_id"] != sample_id
            or row["source_unit"] != projected["source_unit"]
        ):
            continue
        if level == "source_taxon" and (
            row["variable_id"] not in native_ids or row["source_taxon_id"] != taxon
        ):
            continue
        if level == "source_ecological_code" and row["source_ecological_group"] not in (
            None,
            code,
        ):
            continue
        if (
            row["source_element_type"] != "pollen"
            or row["detection_status"] != "reported_value"
            or not isinstance(row["source_value"], (int, float))
            or row["source_value"] <= 0
        ):
            continue
        if row.get("source_element") not in (None, "pollen"):
            continue
        if row["observation_id"] not in selected:
            selected.append(row["observation_id"])
    count = projected["observation_denominator"]
    selected = selected[:count]
    selected.extend(
        f"unavailable-fixture-observation:{i}" for i in range(count - len(selected))
    )
    projected["contributor_identity"] = {
        "profile": "source-observation-ids.v1",
        "observation_ids": selected,
    }
    return projected


def observe(
    tabs: dict[str, Any], signal: object, countries: object = None
) -> dict[str, Any]:
    source = (
        script()
        + (
            Path(template.__file__).parent / "assets/focused-source-signal.js"
        ).read_text()
    )
    return cast(
        dict[str, Any],
        run_node_json(
            source
            + "const tabs="
            + json.dumps(tabs)
            + ",signal="
            + json.dumps(signal)
            + ",countries="
            + json.dumps(countries)
            + ";const before=JSON.stringify([tabs,signal,countries]);console.log(JSON.stringify({data:pollenFocusedSignalData(tabs,signal),html:renderPollenFocusedSignal(tabs,signal,undefined,countries),unchanged:before===JSON.stringify([tabs,signal,countries])}));"
        ),
    )


def caption_text(result: dict[str, Any]) -> str:
    return " ".join(" ".join(ET.fromstring(result["html"]).itertext()).split())


def test_producer_owned_identity_and_posture_are_readable_without_admission(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    output = observe(tabs, signal, ["Denmark", "Sweden"])
    text = caption_text(output)
    for field in (
        "node_id",
        "feature_key",
        "node_level",
        "country",
        "chronology_id",
        "chronology_claim_id",
        "chronology_selection_posture",
        "candidate_generation_status",
        "candidate_refusal_reason",
    ):
        assert str(signal[field]) in text
    assert "propagation eligible: false" in text
    assert "Active map countries: Denmark, Sweden" in text
    assert "Not applicable: source context, no relation scenario" in text
    assert (
        "Scientific events: admitted/indeterminate/refused counts unavailable" in text
    )
    assert (
        "Native joins do not establish scientific admission, taxonomy or chronology"
        in text
    )
    assert output["unchanged"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("feature_key", "distinct-source-feature-key"),
        ("chronology_selection_posture", "distinct-source-selection-posture"),
        ("country", "Distinct source country"),
    ],
)
def test_caption_changes_with_identity_posture_or_country_not_native_matches(
    tabs: dict[str, Any], field: str, value: str
) -> None:
    signal = feature(tabs)
    before = observe(tabs, signal, ["Sweden"])
    signal[field] = value
    after = observe(tabs, signal, ["Sweden"])
    assert before["data"] == after["data"]
    assert caption_text(before) != caption_text(after)
    assert value in caption_text(after)
    assert before["unchanged"] and after["unchanged"]


def test_missing_caption_metadata_is_not_an_inferred_country_or_posture(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    for field in (
        "node_id",
        "feature_key",
        "country",
        "chronology_id",
        "chronology_claim_id",
        "chronology_selection_posture",
        "candidate_generation_status",
        "candidate_refusal_reason",
        "propagation_eligible",
    ):
        del signal[field]
    output = observe(tabs, signal)
    text = caption_text(output)
    for label in (
        "Node",
        "feature key",
        "Source country",
        "Active map countries",
        "Chronology",
        "claim",
        "selection posture",
        "Candidate status",
        "refusal",
        "propagation eligible",
    ):
        assert f"{label}: not supplied" in text
    assert "propagation eligible: false" not in text
    assert output["unchanged"]


def test_source_identity_is_escaped_and_long_keys_can_wrap(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    signal["feature_key"] = "<script>&owned-source-key"
    signal["country"] = 'Source <country> & "label"'
    output = observe(tabs, signal, ["<selected-country>"])
    root = ET.fromstring(output["html"])
    assert not root.findall(".//script") and not root.findall(".//selected-country")
    assert signal["feature_key"] in caption_text(output)
    assert signal["country"] in caption_text(output)
    assert "Active map countries: <selected-country>" in caption_text(output)
    assert root.find("details/dl").get("style") == "overflow-wrap:anywhere"  # type: ignore[union-attr]
    assert output["unchanged"]


def test_actual_detail_caller_passes_country_selection_without_changing_source(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    source = (
        script()
        + (
            Path(template.__file__).parent / "assets/focused-source-signal.js"
        ).read_text()
        + template_block("const pollenDepthSelections", "let sourceDetailRenderers")
    )
    result = run_node_json(
        source
        + "const tabs="
        + json.dumps(tabs)
        + ",signal="
        + json.dumps(signal)
        + ";const before=JSON.stringify([tabs,signal]);const focusState={sourceSignal:signal};"
        + "const COUNTRIES=['Denmark','Finland','Norway','Sweden'];"
        + "const activeCountries=new Set(['Sweden','Denmark']);"
        + "const first=renderPollenObservationDiagram(tabs);activeCountries.clear();"
        + "const empty=renderPollenObservationDiagram(tabs);console.log(JSON.stringify({first,empty,unchanged:before===JSON.stringify([tabs,signal])}));"
    )
    assert "Active map countries: Denmark, Sweden" in result["first"]
    assert "Active map countries: none selected" in result["empty"]
    assert f"Source country: {signal['country']}" in result["empty"]
    assert result["unchanged"]


def test_chronology_drawer_keeps_selected_source_scope_and_raw_assignments(
    tabs: dict[str, Any],
) -> None:
    from . import test_focused_pollen_drawer as drawer

    signal = feature(tabs)
    result = drawer.observe(
        tabs,
        [signal],
        """
await focusPointAtVisibleIndex(0);snapshot('pollen');
activeFocusTab='chronology';renderFocusDetail();snapshot('sweden');
activeCountries.clear();activeCountries.add('Denmark');renderFocusDetail();snapshot('denmark');
snapshots.raw=renderAgeDepthDiagram(tabs)+renderDetailValue(tabs.chronology,'chronology');
""",
    )
    snapshots = result["snapshots"]
    for name in ("sweden", "denmark"):
        html = snapshots[name]
        assert html.endswith(snapshots["raw"])
        assert "Source scope" in html
        for field in (
            "feature_key",
            "node_level",
            "chronology_id",
            "chronology_claim_id",
            "chronology_selection_posture",
        ):
            assert str(signal[field]) in html
        assert "Not applicable: source context, no relation scenario" in html
        assert (
            "Scientific events: admitted/indeterminate/refused counts unavailable"
            in html
        )
        assert "3 of 3 claims" in html
        assert "reported age point 0;" in html
        assert "No preferred chronology is selected" in html
        assert 'stroke-dasharray="2 3"' in html
        assert "drawable observations" not in html
    assert "Active map countries: Sweden" in snapshots["sweden"]
    assert "Active map countries: Denmark" in snapshots["denmark"]
    assert f"Source country: {signal['country']}" in snapshots["denmark"]
    assert result["sourceRetained"] and result["cached"] and result["unchanged"]


@pytest.mark.parametrize(
    "signal",
    [
        None,
        {"source_family": "neotoma", "semantic_role": "site"},
        {"source_family": "sead", "semantic_role": "source_chronology_context"},
        {"source_family": "fieldwork", "semantic_role": "documentation"},
    ],
)
def test_ordinary_chronology_does_not_invent_a_selected_source_signal(
    tabs: dict[str, Any], signal: object
) -> None:
    source = (
        script()
        + (
            Path(template.__file__).parent / "assets/focused-source-signal.js"
        ).read_text()
    )
    result = run_node_json(
        source
        + "const tabs="
        + json.dumps(tabs)
        + ",signal="
        + json.dumps(signal)
        + ";const before=JSON.stringify([tabs,signal]);const plain=renderAgeDepthDiagram(tabs);"
        + "const actual=renderSourceChronologyDiagram(tabs,signal,['Sweden']);"
        + "console.log(JSON.stringify({same:actual===plain,html:actual,unchanged:before===JSON.stringify([tabs,signal])}));"
    )
    assert result["same"] and result["unchanged"]
    assert "Source scope" not in result["html"]


@pytest.mark.parametrize("field", ["record_id", "source_snapshot_id", "build_id"])
def test_chronology_scope_requires_the_selected_feature_to_match_its_detail(
    tabs: dict[str, Any], field: str
) -> None:
    signal = feature(tabs)
    signal[field] = "different-source-identity"
    source = (
        script()
        + (
            Path(template.__file__).parent / "assets/focused-source-signal.js"
        ).read_text()
    )
    result = run_node_json(
        source
        + "const tabs="
        + json.dumps(tabs)
        + ",signal="
        + json.dumps(signal)
        + ";const before=JSON.stringify([tabs,signal]);const plain=renderAgeDepthDiagram(tabs);"
        + "const actual=renderSourceChronologyDiagram(tabs,signal,['Sweden']);"
        + "console.log(JSON.stringify({same:actual===plain,matches:sourceSignalMatchesDetails(tabs,signal),unchanged:before===JSON.stringify([tabs,signal])}));"
    )
    assert result["same"] and result["unchanged"] and not result["matches"]


def test_real_feature_producer_selects_51_instead_of_first_native_50(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    original = deepcopy([tabs, signal])
    result = observe(tabs, signal)
    data = result["data"]
    assert data["status"] == "matched" and data["anchorStatus"] == "compatible"
    assert len(data["groupKeys"]) == 1
    assert json.loads(data["defaultAnchorKey"])[2] == "neotoma:variable:51"
    assert data["observationIds"] == ["observation-51"]
    assert data["matchBasisCounts"] == {"exact_variable_taxon_unit": 1}
    assert [tabs, signal] == original and result["unchanged"] is True
    assert (
        "Selected map signal:" in result["html"]
        and "Manual anchors leave" in result["html"]
    )
    assert "no drawable match" in result["html"]


def test_map_name_never_replaces_exact_ids_and_taxon_types_are_not_coerced(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    signal.update(title="Triticum", source_reported_name="Triticum")
    assert observe(tabs, signal)["data"]["observationIds"] == ["observation-51"]
    signal["source_taxon_id"] = "51"
    assert observe(tabs, signal)["data"]["status"] == "unmatched"
    for table in (tabs["pollen_composition"], tabs["pollen_composition"]["variables"]):
        set_cell(table, "source_taxon_id", "51", 1)
    assert observe(tabs, feature(tabs, taxon="51"))["data"]["status"] == "matched"


def test_caption_reuses_already_computed_native_matches(tabs: dict[str, Any]) -> None:
    signal = feature(tabs)
    source = (
        script()
        + (
            Path(template.__file__).parent / "assets/focused-source-signal.js"
        ).read_text()
    )
    output = run_node_json(
        source
        + "const tabs="
        + json.dumps(tabs)
        + ",signal="
        + json.dumps(signal)
        + ";const data=pollenFocusedSignalData(tabs,signal);"
        + "pollenFocusedSignalData=()=>{throw Error('unexpected second decoding')};"
        + "console.log(JSON.stringify(renderPollenFocusedSignal(tabs,signal,data)));"
    )
    assert "1 drawable observations; 1 matching native groups" in output


def test_sample_presence_does_not_announce_an_unselected_taxon_or_code(
    tabs: dict[str, Any],
) -> None:
    output = observe(tabs, feature(tabs, level="source_sample_presence"))
    assert output["data"]["status"] == "unavailable"
    assert output["data"]["observationIds"] == []
    assert "sample presence; no selected taxon or ecological code" in output["html"]
    assert "literal source code not supplied" not in output["html"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("source_family", "sead"),
        ("semantic_role", "accepted_taxonomy"),
        ("record_id", "neotoma:site:foreign"),
        ("source_record_id", None),
        ("source_record_id", ""),
        ("source_record_id", False),
        ("source_snapshot_id", "foreign"),
        ("build_id", "foreign"),
        ("source_variable_ids", []),
        ("source_variable_ids", ["neotoma:variable:51", "neotoma:variable:51"]),
        ("source_variable_ids", [True]),
        ("source_taxon_id", True),
        ("source_taxon_id", None),
        ("source_ecological_code", "CROP"),
        ("source_unit", None),
        ("node_level", "accepted_taxon"),
    ],
)
def test_foreign_or_contradictory_feature_context_is_unavailable(
    tabs: dict[str, Any],
    field: str,
    value: object,
) -> None:
    signal = feature(tabs)
    signal[field] = value
    result = observe(tabs, signal)
    assert result["data"]["status"] == "unavailable"
    assert result["data"]["groupKeys"] == [] and result["unchanged"] is True


@pytest.mark.parametrize("signal", [None, {}, False])
def test_no_signal_does_not_claim_the_default_display_anchor(
    tabs: dict[str, Any], signal: object
) -> None:
    result = observe(tabs, signal)
    assert (
        result["data"]["status"] == "unavailable"
        and result["data"]["defaultAnchorKey"] is None
    )
    assert (
        ET.fromstring(result["html"]).get("data-pollen-focused-signal") == "unavailable"
    )


def test_sample_presence_has_no_exact_native_facet(tabs: dict[str, Any]) -> None:
    signal = feature(tabs, level="source_sample_presence")
    assert signal["source_variable_ids"] == [] and signal["source_taxon_id"] is None
    result = observe(tabs, signal)["data"]
    assert result["status"] == "unavailable" and result["groupKeys"] == []
    assert "Sample presence" in result["reason"]


@pytest.mark.parametrize("field", ["record_id", "source_snapshot_id", "build_id"])
@pytest.mark.parametrize("value", [None, "", " ", "missing"])
def test_missing_identity_on_both_sides_cannot_authenticate_a_source(
    tabs: dict[str, Any], field: str, value: object
) -> None:
    signal = feature(tabs)
    owner = tabs["overview"] if field == "record_id" else tabs["provenance"]
    detail_field = "site_id" if field == "record_id" else field
    if value == "missing":
        del signal[field]
        del owner[detail_field]
    else:
        signal[field] = owner[detail_field] = value
    result = observe(tabs, signal)["data"]
    assert result["status"] == "unavailable" and result["groupKeys"] == []


@pytest.mark.parametrize(
    "field,value",
    [("source_variable_ids", ["foreign-variable"]), ("source_unit", "percent")],
)
def test_no_name_or_unit_conversion_fallback(
    tabs: dict[str, Any], field: str, value: object
) -> None:
    signal = feature(tabs)
    signal[field] = value
    result = observe(tabs, signal)["data"]
    assert result["status"] == "unmatched" and result["defaultAnchorKey"] is None
    assert result["unmatchedVariableIds"] == signal["source_variable_ids"]


@pytest.mark.parametrize("level", ["source_taxon", "source_ecological_code"])
def test_clicked_sample_limits_exact_marks_without_hiding_other_native_rows(
    tabs: dict[str, Any], level: str
) -> None:
    add_row(tabs["samples"]["samples"], sample_id="other-source-sample")
    add_row(
        tabs["pollen_composition"],
        observation_id="other-sample-observation",
        sample_id="other-source-sample",
    )
    signal = feature(tabs, level=level, taxon=50)
    result = observe(tabs, signal)
    assert result["data"]["status"] == "matched"
    assert "other-sample-observation" not in result["data"]["observationIds"]
    assert result["unchanged"] is True
    signal["source_record_id"] = "other-source-sample"
    signal["observation_denominator"] = 1
    signal["contributor_identity"]["observation_ids"] = ["other-sample-observation"]
    selected = observe(tabs, signal)["data"]
    assert selected["observationIds"] == ["other-sample-observation"]
    signal["source_record_id"] = "absent-source-sample"
    assert observe(tabs, signal)["data"]["status"] == "unmatched"


@pytest.mark.parametrize("level", ["source_taxon", "source_ecological_code"])
@pytest.mark.parametrize(
    "changes",
    [
        {"source_value": 0},
        {"source_value": -1, "unit_family": "continuous"},
        {"source_element_type": "plant macrofossil"},
    ],
)
def test_only_positive_pollen_node_members_receive_selected_marks(
    tabs: dict[str, Any], level: str, changes: dict[str, Any]
) -> None:
    add_row(
        tabs["pollen_composition"],
        observation_id="not-a-source-node-member",
        **changes,
    )
    output = observe(tabs, feature(tabs, taxon=50, level=level))
    assert output["data"]["status"] == "matched"
    assert "not-a-source-node-member" not in output["data"]["observationIds"]
    assert output["unchanged"] is True


@pytest.mark.parametrize("level", ["source_taxon", "source_ecological_code"])
def test_seed_with_pollen_element_type_is_not_selected(
    tabs: dict[str, Any], level: str
) -> None:
    add_row(tabs["pollen_composition"], observation_id="seed", source_element="seed")
    output = observe(tabs, feature(tabs, taxon=50, level=level))
    assert output["data"]["status"] == "matched"
    assert "seed" not in output["data"]["observationIds"]
    assert any(
        row[tabs["pollen_composition"]["fields"].index("observation_id")] == "seed"
        for row in tabs["pollen_composition"]["records"]
    )


@pytest.mark.parametrize("level", ["source_taxon", "source_ecological_code"])
def test_extra_matching_detail_cannot_exceed_node_contributor_count(
    tabs: dict[str, Any], level: str
) -> None:
    signal = feature(tabs, taxon=50, level=level)
    assert observe(tabs, signal)["data"]["status"] == "matched"
    add_row(tabs["pollen_composition"], observation_id="extra-observation")
    output = observe(tabs, signal)
    assert output["data"]["status"] == "matched"
    assert "extra-observation" not in output["data"]["observationIds"]
    assert output["unchanged"]


@pytest.mark.parametrize("value", [None, 0, -1, 1.5, "1", True])
def test_invalid_contributor_count_cannot_select_marks(
    tabs: dict[str, Any], value: object
) -> None:
    signal = feature(tabs, taxon=50)
    signal["observation_denominator"] = value
    result = observe(tabs, signal)["data"]
    assert result["status"] == "unavailable" and not result["observationIds"]


def test_insufficient_drawable_matches_are_partial_and_count_agreement_is_qualified(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs, taxon=50)
    result = observe(tabs, signal)["data"]
    assert result["status"] == "matched"
    assert "contributor identities" in result["reason"]
    signal["observation_denominator"] = 2
    signal["contributor_identity"]["observation_ids"].append("missing-observation")
    result = observe(tabs, signal)["data"]
    assert result["status"] == "partial" and result["defaultAnchorKey"] is None
    assert "do not cover" in result["reason"]


@pytest.mark.parametrize(
    "witness",
    [
        None,
        {},
        {"profile": "unknown", "observation_ids": ["observation-51"]},
        {
            "profile": "source-observation-ids.v1",
            "observation_ids": ["observation-51", "observation-51"],
        },
    ],
)
def test_invalid_versioned_contributor_identity_refuses_marks(
    tabs: dict[str, Any], witness: object
) -> None:
    signal = feature(tabs)
    signal["contributor_identity"] = witness
    result = observe(tabs, signal)["data"]
    assert result["status"] == "unavailable" and result["observationIds"] == []


def test_legacy_feature_keeps_native_table_but_selects_no_unverified_marks(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs)
    del signal["contributor_identity"]
    result = observe(tabs, signal)
    assert result["data"]["status"] == "unavailable"
    assert result["data"]["observationIds"] == []
    assert "does not carry contributor identities" in result["data"]["reason"]
    assert result["unchanged"]


@pytest.mark.parametrize("level", ["source_taxon", "source_ecological_code"])
def test_materialized_mixed_specimen_selects_only_pollen(
    tmp_path: Path, level: str
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.materialization import (
        materialize_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.collection.sources.neotoma.relational import (
        build_neotoma_relational_snapshot,
    )
    from bijux_pollenomics.reporting.map_document.evidence_projection import neotoma
    from tests.support.neotoma import country_decisions, download_row

    source: Any = download_row()
    data = source["site"]["collectionunit"]["dataset"]["samples"][0]["datum"]
    data[0]["value"] = 3
    data.append({**data[0], "element": "seed"})
    snapshot = build_neotoma_relational_snapshot(
        [source],
        source_snapshot_id="sha256:" + "c" * 64,
        build_id="sha256:" + "b" * 64,
        country_by_site_id=country_decisions([source]),
    )
    (tmp_path / "neotoma").mkdir()
    materialize_neotoma_relational_snapshot(
        tmp_path / "neotoma" / "relational", snapshot
    )
    records, _, _ = neotoma._project_neotoma(
        tmp_path, {"features": [{"evidence_row_id": "20"}]}
    )
    tabs = decoded(cast(dict[str, Any], records[0]["tabs"]))
    derived = derive_neotoma_source_chronology_nodes(
        observations=snapshot["observations"],
        samples=snapshot["samples"],
        sites=snapshot["sites"],
        variables=snapshot["variables"],
        chronologies=snapshot["age_claims"],
        context=SourceNodeContext(
            config_digest=SOURCE_NODE_CONFIG_DIGEST,
            source_snapshot_id="sha256:" + "c" * 64,
            build_id="sha256:" + "b" * 64,
        ),
    )
    node = next(item for item in derived.nodes if item.node_level == level)
    signal = build_atlas_feature(node)
    output = observe(tabs, signal)["data"]
    assert signal["observation_denominator"] == 1
    assert output["status"] == "matched"
    assert output["observationIds"] == list(node.observation_ids)
    raw = tabs["pollen_composition"]
    assert "seed" in [
        row[raw["fields"].index("source_element")] for row in raw["records"]
    ]
    pollen = next(
        row
        for row in raw["records"]
        if row[raw["fields"].index("observation_id")] == node.observation_ids[0]
    )
    extra = deepcopy(pollen)
    extra[raw["fields"].index("observation_id")] = "extra-detail-observation"
    raw["records"].append(extra)
    raw["record_count"] += 1
    divergence = observe(tabs, signal)["data"]
    assert divergence["status"] == "matched"
    assert divergence["observationIds"] == list(node.observation_ids)
    assert "extra-detail-observation" not in divergence["observationIds"]
    raw["records"].remove(pollen)
    raw["record_count"] -= 1
    substitution = observe(tabs, signal)["data"]
    assert substitution["status"] != "matched"
    assert not substitution["observationIds"]


def test_multiple_source_variable_ids_keep_every_exact_match(
    tabs: dict[str, Any],
) -> None:
    table = tabs["pollen_composition"]
    opaque = "provider-owned-variable:second"
    set_cell(table, "variable_id", opaque, 1)
    set_cell(table["variables"], "variable_id", opaque, 1)
    set_cell(table, "source_taxon_id", 50, 1)
    set_cell(table["variables"], "source_taxon_id", 50, 1)
    signal = feature(tabs, taxon=50, ids=["neotoma:variable:50", opaque])
    assert signal["source_variable_ids"] == sorted(["neotoma:variable:50", opaque])
    result = observe(tabs, signal)["data"]
    assert result["status"] == "matched" and len(result["groupKeys"]) == 2
    assert set(result["observationIds"]) == {
        "neotoma:observation:40:50:1",
        "observation-51",
    }
    assert (
        result["unmatchedVariableIds"] == []
        and result["defaultAnchorKey"] in result["groupKeys"]
    )
    signal["source_variable_ids"].append("foreign-variable")
    partial = observe(tabs, signal)["data"]
    assert partial["status"] == "partial" and partial["unmatchedVariableIds"] == [
        "foreign-variable"
    ]
    assert partial["defaultAnchorKey"] is None


def test_ecological_map_code_keeps_all_native_taxa_without_claiming_one_taxon(
    tabs: dict[str, Any],
) -> None:
    signal = feature(tabs, level="source_ecological_code")
    assert signal["source_variable_ids"] == [] and signal["source_taxon_id"] is None
    result = observe(tabs, signal)
    assert (
        result["data"]["status"] == "matched" and len(result["data"]["groupKeys"]) == 2
    )
    assert result["data"]["matchBasisCounts"] == {"raw_source_code": 2}
    assert (
        "literal source code CROP" in result["html"]
        and "do not establish scientific admission, taxonomy or chronology"
        in result["html"]
    )


def test_unique_variable_literal_code_matches_the_existing_source_enrichment(
    tabs: dict[str, Any],
) -> None:
    table = tabs["pollen_composition"]
    set_cell(table, "source_ecological_group", None)
    set_cell(
        table["variables"], "source_semantics", [{"source_ecological_group": "CROP"}]
    )
    result = observe(tabs, feature(tabs, level="source_ecological_code"))["data"]
    assert result["status"] == "matched"
    assert result["matchBasisCounts"] == {
        "unique_variable_source_code": 1,
        "raw_source_code": 1,
    }
    set_cell(table, "source_ecological_group", "TRSH")
    signal = feature(tabs, level="source_ecological_code")
    signal["observation_denominator"] = 1
    signal["contributor_identity"]["observation_ids"] = ["observation-51"]
    authoritative = observe(tabs, signal)["data"]
    assert authoritative["observationIds"] == ["observation-51"]


def test_missing_code_with_multiple_variable_codes_is_ambiguous(
    tabs: dict[str, Any],
) -> None:
    table = tabs["pollen_composition"]
    set_cell(table, "source_ecological_group", None)
    set_cell(table, "source_ecological_group", "TRSH", 1)
    set_cell(
        table["variables"],
        "source_semantics",
        [{"source_ecological_group": "CROP"}, {"source_ecological_group": "TRSH"}],
    )
    result = observe(tabs, feature(tabs, level="source_ecological_code"))["data"]
    assert result["status"] == "ambiguous" and not result["groupKeys"]
    assert result["ambiguousObservationIds"] == ["neotoma:observation:40:50:1"]
    assert result["defaultAnchorKey"] is None


def test_mixed_code_group_only_marks_matching_observation_ids(
    tabs: dict[str, Any],
) -> None:
    add_row(
        tabs["pollen_composition"],
        observation_id="other-code-observation",
        source_ecological_group="TRSH",
    )
    result = observe(tabs, feature(tabs, level="source_ecological_code"))
    assert "other-code-observation" not in result["data"]["observationIds"]
    assert len(result["data"]["groupKeys"]) == 2
    assert "Groups may contain other observations" in result["html"]


@pytest.mark.parametrize("which", ["observations", "variables", "samples"])
def test_ambiguous_selected_native_identity_is_not_a_match(
    tabs: dict[str, Any], which: str
) -> None:
    table = {
        "observations": tabs["pollen_composition"],
        "variables": tabs["pollen_composition"]["variables"],
        "samples": tabs["samples"]["samples"],
    }[which]
    index = 0 if which == "samples" else 1
    table["records"].append(deepcopy(table["records"][index]))
    table["record_count"] += 1
    result = observe(tabs, feature(tabs))["data"]
    assert result["status"] == "ambiguous" and not result["groupKeys"]


def test_incompatible_matching_contexts_never_choose_an_arbitrary_anchor(
    tabs: dict[str, Any],
) -> None:
    table = tabs["pollen_composition"]
    row = deepcopy(table["records"][1])
    row[table["fields"].index("observation_id")] = "other-context-observation"
    row[table["fields"].index("source_context")] = {"preparation": "other"}
    table["records"].append(row)
    table["record_count"] += 1
    signal = feature(tabs)
    signal["observation_denominator"] = 2
    signal["contributor_identity"]["observation_ids"] = [
        "observation-51",
        "other-context-observation",
    ]
    result = observe(tabs, signal)
    assert (
        result["data"]["status"] == "matched" and len(result["data"]["groupKeys"]) == 2
    )
    assert result["data"]["anchorStatus"] == "ambiguous_measurement_context"
    assert result["data"]["defaultAnchorKey"] is None
    assert "choose an explicit anchor" in result["html"]


def test_opaque_source_ids_are_escaped_not_guessed_as_names(
    tabs: dict[str, Any],
) -> None:
    identifier = '<img src=x onerror="bad()">'
    set_cell(tabs["pollen_composition"], "variable_id", identifier, 1)
    set_cell(tabs["pollen_composition"]["variables"], "variable_id", identifier, 1)
    result = observe(tabs, feature(tabs, ids=[identifier]))
    assert result["data"]["status"] == "matched"
    assert (
        ET.fromstring(result["html"]).find(".//img") is None
        and "&lt;img" in result["html"]
    )
    assert result["unchanged"] is True


def test_invalid_encoded_tables_do_not_invent_a_source_signal(
    tabs: dict[str, Any],
) -> None:
    tabs["pollen_composition"]["records"][0].pop()
    result = observe(tabs, feature(tabs))["data"]
    assert result["status"] == "unavailable" and not result["observationIds"]
