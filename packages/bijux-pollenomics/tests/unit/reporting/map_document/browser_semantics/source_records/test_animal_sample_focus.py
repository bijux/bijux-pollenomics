"""A selected animal sample retains source ownership inside its marker."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.reporting.map_document.template import (
    SOURCE_RECORD_EXPORT_CONTROLLER,
)

from ..support import run_node_json, template_block
from .test_point_focus_replay import point_replay


def retained_feature() -> dict[str, Any]:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (
            parent
            / "docs/report/regions/nordic/nordic_progenitor_animal_localities.geojson"
        ).is_file()
    )
    data = json.loads(
        (
            repository
            / "docs/report/regions/nordic/nordic_progenitor_animal_localities.geojson"
        ).read_text(encoding="utf-8")
    )
    [feature] = [
        item["properties"]
        for item in data["features"]
        if "bos_taurus:sample:prjeb75467:samea115574419"
        in item["properties"].get("sample_record_ids", [])
    ]
    return cast(dict[str, Any], feature)


def evaluate(feature: dict[str, Any], script: str) -> Any:
    render = template_block(
        "function renderAnimalSampleDetail", "function renderFocusDetail"
    )
    return run_node_json(
        SOURCE_RECORD_EXPORT_CONTROLLER
        + "\nfunction escapeHtml(value){return String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('\"','&quot;')}\n"
        + render
        + "\nconst feature="
        + json.dumps(feature, ensure_ascii=False)
        + ";\n"
        + script
    )


def test_retained_sample_detail_and_share_link_are_source_owned() -> None:
    feature = retained_feature()
    observed = evaluate(
        feature,
        """
const id='bos_taurus:sample:prjeb75467:samea115574419';
const identifiers=[{label:'Sample identifier',value:id}];
const focus={kind:'point',layerKey:'progenitor-animal-localities',featureKey:'evidence:row',
 recordId:'row',sampleRecordId:id,sourceSignal:feature,matchedIdentifiers:identifiers};
const params=new URLSearchParams();writeSourceRecordFocusHash(params,focus,'overview');
const restored=sourceRecordFocusFromHash(params,['overview','samples']);
console.log(JSON.stringify({detail:animalSampleDetail(feature,id),
 candidates:animalMatchedSampleIds(feature,identifiers),html:renderAnimalSampleDetail(focus),
 restored}));
""",
    )
    assert observed["candidates"] == ["bos_taurus:sample:prjeb75467:samea115574419"]
    assert observed["detail"]["sample_id"] == "prjeb75467:samea115574419"
    assert observed["detail"]["chronology"]["original_text"] == "7976-8173 BP"
    assert (
        'href="https://www.ebi.ac.uk/ena/browser/view/SAMEA115574419"'
        in observed["html"]
    )
    assert "Supplementary Data 1!A26:Y26" not in observed["html"]
    assert "7976-8173 BP" not in observed["html"]
    assert "Selected animal sample" in observed["html"]
    assert observed["restored"]["sampleRecordId"] == observed["candidates"][0]


def test_ambiguous_or_foreign_member_is_not_selected() -> None:
    feature = retained_feature()
    altered = deepcopy(feature)
    altered["sample_chronologies"].append(deepcopy(altered["sample_chronologies"][0]))
    observed = evaluate(
        altered,
        """
const id='bos_taurus:sample:prjeb75467:samea115574419';
console.log(JSON.stringify({detail:animalSampleDetail(feature,id),
 candidates:animalMatchedSampleIds(feature,[{value:id}]),
 html:renderAnimalSampleDetail({kind:'point',sourceSignal:feature,sampleRecordId:id})}));
""",
    )
    assert observed["detail"] is None
    assert observed["candidates"] == []
    assert "unavailable or ambiguous" in observed["html"]


def test_casefold_collisions_refuse_detail_and_source_text_is_not_disclosed() -> None:
    feature = retained_feature()
    stable = "bos_taurus:sample:prjeb75467:samea115574419"
    feature["sample_chronologies"][0]["provenance_excerpt"] = (
        '<img src=x onerror="alert(1)">'
    )
    rendered = evaluate(
        feature,
        "console.log(JSON.stringify(renderAnimalSampleDetail({kind:'point',sourceSignal:feature,sampleRecordId:'"
        + stable
        + "'})));",
    )
    assert "img" not in rendered
    second = deepcopy(feature["sample_chronologies"][0])
    second["sample_id"] = second["sample_id"].upper()
    feature["sample_ids"].append(second["sample_id"])
    feature["sample_chronologies"].append(second)
    assert (
        evaluate(
            feature,
            "console.log(JSON.stringify(animalSampleDetail(feature,'"
            + stable
            + "')));",
        )
        is None
    )


def test_archive_link_requires_a_matching_project_and_valid_accession() -> None:
    feature = retained_feature()
    observed = evaluate(
        feature,
        """
const support=feature.sample_chronologies[0];
const valid=animalArchiveSampleAccession(support);
const wrongProject=animalArchiveSampleAccession({...support,source_release:'PRJEB99999'});
const injected=animalArchiveSampleAccession({...support,sample_id:'PRJEB75467:SAMEA115574419/extra'});
console.log(JSON.stringify({valid,wrongProject,injected}));
""",
    )
    assert observed == {
        "valid": "SAMEA115574419",
        "wrongProject": None,
        "injected": None,
    }


def test_missing_sample_provenance_does_not_borrow_the_locality_source() -> None:
    feature = retained_feature()
    feature["sample_chronologies"][0]["provenance_locator"] = ""
    stable = "bos_taurus:sample:prjeb75467:samea115574419"
    assert (
        evaluate(
            feature,
            "console.log(JSON.stringify(animalSampleDetail(feature,'"
            + stable
            + "')));",
        )
        is None
    )


def test_multiple_matching_members_are_choices_not_an_inferred_owner() -> None:
    feature = retained_feature()
    first = feature["sample_chronologies"][0]
    second = deepcopy(first)
    second["sample_id"] = "prjeb99999:samea115574419"
    feature["sample_ids"].append(second["sample_id"])
    feature["sample_chronologies"].append(second)
    feature["sample_record_ids"].append("bos_taurus:sample:prjeb99999:samea115574419")
    observed = evaluate(
        feature,
        """
const ids=feature.sample_record_ids.map(value=>({value}));
console.log(JSON.stringify({ids:animalMatchedSampleIds(feature,ids),
 html:renderAnimalSampleDetail({kind:'point',sourceSignal:feature,matchedIdentifiers:ids})}));
""",
    )
    assert len(observed["ids"]) == 2
    assert observed["html"].count("data-animal-sample=") == 2
    assert "Selected animal sample</h3>" not in observed["html"]


def test_selected_sample_survives_actual_point_focus_and_url_replay() -> None:
    feature = retained_feature()
    stable = "bos_taurus:sample:prjeb75467:samea115574419"
    observed = point_replay(
        """
const feature=FEATURE;
const id='SAMPLE';
entries[0]={layer:{key:'progenitor-animal-localities',label:'Animal'},feature};
visiblePointEntries=[entries[0]];
await focusPointAtVisibleIndex(0,[{label:'Sample identifier',value:id}]);
const selected={sample:focusState.sampleRecordId,hash:new URL(url).hash};
const parsed=sourceRecordFocusFromHash(new URL(url).searchParams,['overview']);
const params=new URLSearchParams(new URL(url).hash.slice(1));
const replay=sourceRecordFocusFromHash(params,['overview']);
setFocusState(null);request.layerKey=replay.layerKey;request.featureKey=replay.featureKey;
request.recordId=replay.recordId;request.sampleRecordId=replay.sampleRecordId;
pendingPointFocus=request;await restorePointFocus(request,staticAtlasLoadGeneration);
output({selected,replayed:focusState?.sampleRecordId??null,hash:new URL(url).hash,parsed});
""".replace("FEATURE", json.dumps(feature, ensure_ascii=False)).replace(
            "SAMPLE", stable
        )
    )
    assert observed["selected"]["sample"] == stable
    assert "focus_sample=" in observed["selected"]["hash"]
    assert observed["replayed"] == stable
    assert "focus_sample=" in observed["hash"]


@pytest.mark.parametrize("sample", ("bos_taurus:sample:foreign", "<invalid>"))
def test_foreign_sample_is_not_retained_by_point_focus(sample: str) -> None:
    feature = retained_feature()
    observed = point_replay(
        """
entries[0]={layer:{key:'progenitor-animal-localities',label:'Animal'},feature:FEATURE};
visiblePointEntries=[entries[0]];
await focusPointAtVisibleIndex(0,[],null,SAMPLE);
output({sample:focusState.sampleRecordId??null,hash:new URL(url).hash});
""".replace("FEATURE", json.dumps(feature, ensure_ascii=False)).replace(
            "SAMPLE", json.dumps(sample)
        )
    )
    assert observed["sample"] is None
    assert "focus_sample=" not in observed["hash"]
