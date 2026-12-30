"""Real source map clicks retain exact sample facets and independent display choices."""

from __future__ import annotations

import json
from pathlib import Path
import re
from subprocess import CalledProcessError
from typing import Any, cast

import pytest

from ..chronology import test_age_depth_diagram as age
from ..controls.loading.test_evidence_tools_loading import DESCRIPTOR, OPTIONAL_BODY
from ..support import run_node_json, template_block
from .test_focused_source_signal import feature
from .test_pollen_diagram import add_row, decoded
from .test_pollen_small_multiples import add_variable


def node_result(source: str) -> Any:
    try:
        return run_node_json(source)
    except CalledProcessError as error:
        raise AssertionError(error.stderr) from error


@pytest.fixture
def tabs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    result = decoded(cast(dict[str, Any], age.projected_tabs(tmp_path, monkeypatch)))
    add_variable(result)
    return result


def observe(
    tabs: dict[str, Any],
    signals: list[dict[str, Any]],
    actions: str,
    *,
    transport: bool = False,
) -> dict[str, Any]:
    source = (
        age.diagram_script()
        + template_block("function sourceInspectionFromHash", "function parseHashState")
        + template_block(
            "async function staticAtlasSha256",
            "async function staticAtlasBoundedGunzip",
        )
        + template_block(
            "function unavailableDetailTabs",
            "async function ensureStaticAtlasIndexesLoaded",
        )
        + template_block("function stableFeatureRecordId", "function setFocusState")
        + template_block(
            "async function focusPointAtVisibleIndex", "function countActiveOverrides"
        )
    )
    loader = ""
    if transport:
        loader = (
            "const STATIC_ATLAS_BOOTSTRAP={runtime:{optional_controllers:{evidence_tools:"
            + json.dumps(DESCRIPTOR)
            + "}}};const window={location:{protocol:'https:'}},scripts=[];"
            + "document.head={appendChild(script){scripts.push(script)}};"
            + "document.createElement=()=>({events:{},addEventListener(name,fn){this.events[name]=fn}});"
            + "function scientificCueGlyph(){return ''};const optionalBody="
            + json.dumps(OPTIONAL_BODY.decode())
            + ";\n"
            + template_block(
                "let evidenceTools = null", "const standaloneMetadata"
            ).replace(
                "let evidenceTools = null, evidenceToolsRequest = null, evidenceToolsError = null;",
                "let evidenceTools = null;",
            )
        )
    return cast(
        dict[str, Any],
        node_result(
            source
            + "const tabs="
            + json.dumps(tabs)
            + ",signals="
            + json.dumps(signals)
            + r""";
const before=JSON.stringify([tabs,signals]),callbacks={},selectors={};
const COUNTRIES=['Denmark','Finland','Norway','Sweden'],activeCountries=new Set(['Sweden']);
const detailTablePages=new Map(),DETAIL_TABLE_PAGE_SIZE=25;
const focusTabs={innerHTML:'',contains(){return false;},querySelectorAll(){return ['overview','pollen_composition'].map(key=>({dataset:{focusTab:key},addEventListener(event,cb){callbacks[key]=cb;}}));}};
const focusDetail={_html:'',get innerHTML(){return this._html;},set innerHTML(value){this._html=value;for(const key of Object.keys(selectors))delete selectors[key];},dataset:{},contains(element){return Object.values(selectors).includes(element);},focus(){document.activeElement=this;},setAttribute(){},querySelectorAll(selector){
  if(selector==='[data-source-diagram-retry]'&&this._html.includes('data-source-diagram-retry'))return [{addEventListener(event,cb){callbacks.retry=cb;}}];
  if(selector==='[data-detail-table-page]')return [{dataset:{detailTablePage:'pollen_composition',pageDirection:'next'},disabled:false,addEventListener(event,cb){callbacks.next=cb;}}];
  if((selector==='[data-pollen-depth-group]'||selector==='[data-pollen-age-group]')&&activeFocusTab==='pollen_composition'){
    if(!selectors[selector])selectors[selector]={value:'',dataset:{[selector.includes('depth')?'pollenDepthGroup':'pollenAgeGroup']:'true'},focus(){document.activeElement=this;},addEventListener(event,cb){callbacks[selector]=cb;}};
    return [selectors[selector]];
  }return [];
}};
const focusExportButton={},focusCopyLinkButton={},focusExportStatus={},document={activeElement:null};
function sourcePollenExportAvailable(){return false;}
function syncHashState(){}
function staticAtlasFailure(message){throw Error(message)}

function normalizedMediaLinks(){return [];}
function coordinateLabel(){return '59, 18';}
function featureTimeDescriptor(){return null;}
function featureCoordinatePair(feature){return {latitude:feature.latitude,longitude:feature.longitude};}
async function detailTabsForFeature(){return tabs;}
let focusState=null,activeFocusTab='pollen_composition',evidenceToolsRequest=null;
const edgeFocusLoadState={request:0};
let edgeVisible=true;
function visibleGovernedEdges(){return edgeVisible?[{edge_id:'edge:1'}]:[]}
function availableEdgeFocus(){return edgeVisible?{}:null}
function loadEvidenceTools(){return Promise.resolve(currentEvidenceTools())}
function setFocusState(state){focusState=state;edgeFocusLoadState.request++;renderFocusDetail();}
const visiblePointEntries=signals.map(signal=>({layer:{key:'source-neotoma',label:'Source context'},feature:signal}));
const snapshots={},keys=pollenDepthDiagramData(tabs).groups.map(group=>group.key);
function snapshot(name){snapshots[name]=focusDetail.innerHTML;}
function chooseNative(key){selectors['[data-pollen-depth-group]'].value=key;callbacks['[data-pollen-depth-group]']();}
"""
            + loader
            + "\n(async()=>{\n"
            + actions
            + r"""
console.log(JSON.stringify({snapshots,keys,focused:document.activeElement?.dataset||null,focusIsCurrent:focusDetail.contains(document.activeElement),sourceRetained:focusState.sourceSignal===signals.at(-1),cached:focusState.detailTabs===tabs,unchanged:before===JSON.stringify([tabs,signals])}));
})();
"""
        ),
    )


def anchor(html: str) -> str | None:
    match = re.search(r"Selected anchor: ([^<]+)", html)
    return match.group(1) if match else None


def test_delayed_diagram_tools_render_only_current_focused_record(
    tabs: dict[str, Any],
) -> None:
    first, second = feature(tabs), feature(tabs, taxon=50)
    output = observe(
        tabs,
        [first, second],
        """
let ready=false,release;
const pending=new Promise(resolve=>{release=resolve});
currentEvidenceTools=()=>ready?{sourceDetails:createSourceRecordDetails,sourceDiagrams:createSourceDiagrams}:null;
loadEvidenceTools=()=>pending;
const firstLoad=focusPointAtVisibleIndex(0);
await new Promise(resolve=>setImmediate(resolve));snapshot('pending');
const secondLoad=focusPointAtVisibleIndex(1);
await new Promise(resolve=>setImmediate(resolve));snapshot('secondPending');
ready=true;release();await Promise.all([firstLoad,secondLoad]);snapshot('ready');
""",
    )
    assert 'role="status"' in output["snapshots"]["pending"]
    assert "Loading source diagrams" in output["snapshots"]["secondPending"]
    assert (
        anchor(output["snapshots"]["ready"])
        == "Triticum (canonical variable representative; observation name unavailable)"
    )
    assert output["sourceRetained"] and output["unchanged"]


def test_diagram_transport_failure_offers_explicit_retry(tabs: dict[str, Any]) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        """
let ready=false;
currentEvidenceTools=()=>ready?{sourceDetails:createSourceRecordDetails,sourceDiagrams:createSourceDiagrams}:null;
evidenceToolsError='Diagram transport failed';
loadEvidenceTools=async()=>{ready=true};
setFocusState({kind:'point',...pointFocusIdentity(visiblePointEntries[0].layer,signals[0]),sourceSignal:signals[0],detailTabs:tabs});
snapshot('failed');await callbacks.retry();snapshot('ready');
""",
    )
    assert "Diagram transport failed" in output["snapshots"]["failed"]
    assert "Retry source diagrams" in output["snapshots"]["failed"]
    assert "data-pollen-focused-signal" in output["snapshots"]["ready"]


def test_late_retry_does_not_render_filtered_record(tabs: dict[str, Any]) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        """
let ready=false,release;
currentEvidenceTools=()=>ready?{sourceDetails:createSourceRecordDetails,sourceDiagrams:createSourceDiagrams}:null;
evidenceToolsError='Diagram transport failed';
loadEvidenceTools=()=>new Promise(resolve=>{release=()=>{ready=true;resolve()}});
setFocusState({kind:'point',...pointFocusIdentity(visiblePointEntries[0].layer,signals[0]),sourceSignal:signals[0],detailTabs:tabs});
const retry=callbacks.retry();snapshot('pending');visiblePointEntries.splice(0,1);
release();await retry;snapshot('after');
""",
    )
    assert output["snapshots"]["pending"] == output["snapshots"]["after"]
    assert "Loading source diagrams" in output["snapshots"]["after"]


def test_late_retry_does_not_render_filtered_edge(tabs: dict[str, Any]) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        """
let ready=false,release;
currentEvidenceTools=()=>ready?{sourceDetails:createSourceRecordDetails,sourceDiagrams:createSourceDiagrams}:null;
evidenceToolsError='Diagram transport failed';
loadEvidenceTools=()=>new Promise(resolve=>{release=()=>{ready=true;resolve()}});
setFocusState({kind:'edge',edgeId:'edge:1',sourceSignal:signals[0],detailTabs:tabs});
const retry=callbacks.retry();snapshot('pending');edgeVisible=false;
release();await retry;snapshot('after');
""",
    )
    assert output["snapshots"]["pending"] == output["snapshots"]["after"]
    assert "Loading source diagrams" in output["snapshots"]["after"]


def test_retry_completion_rerenders_same_record_after_detail_replacement(
    tabs: dict[str, Any],
) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        """
let ready=false,release;
currentEvidenceTools=()=>ready?{sourceDetails:createSourceRecordDetails,sourceDiagrams:createSourceDiagrams}:null;
evidenceToolsError='Diagram transport failed';
loadEvidenceTools=()=>new Promise(resolve=>{release=()=>{ready=true;resolve()}});
setFocusState({kind:'point',...pointFocusIdentity(visiblePointEntries[0].layer,signals[0]),sourceSignal:signals[0],detailTabs:tabs});
const retry=callbacks.retry();focusState={...focusState,detailTabs:tabs};renderFocusDetail();snapshot('pending');
release();await retry;snapshot('ready');
""",
    )
    assert "Loading source diagrams" in output["snapshots"]["pending"]
    assert "data-pollen-focused-signal" in output["snapshots"]["ready"]


def test_real_loader_retry_uses_verified_factory_for_current_focus(
    tabs: dict[str, Any],
) -> None:
    output = observe(
        tabs,
        [feature(tabs), feature(tabs, taxon=50)],
        """
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const first=focusPointAtVisibleIndex(0);await tick();snapshot('pending');
snapshots.descriptor={src:scripts[0].src,integrity:scripts[0].integrity,crossOrigin:scripts[0].crossOrigin};
scripts[0].events.error();await first;snapshot('failed');
const retry=callbacks.retry();await tick();
const second=focusPointAtVisibleIndex(1);await tick();snapshot('secondPending');
eval(optionalBody);scripts[1].events.load();await Promise.all([retry,second]);snapshot('ready');
""",
        transport=True,
    )
    assert output["snapshots"]["descriptor"] == {
        "src": f"./{DESCRIPTOR['path']}",
        "integrity": DESCRIPTOR["integrity"],
        "crossOrigin": "anonymous",
    }
    assert "Loading source diagrams" in output["snapshots"]["pending"]
    assert "Retry source diagrams" in output["snapshots"]["failed"]
    assert "Loading source diagrams" in output["snapshots"]["secondPending"]
    assert (
        anchor(output["snapshots"]["ready"])
        == "Triticum (canonical variable representative; observation name unavailable)"
    )
    assert output["sourceRetained"] and output["unchanged"]


def test_rerender_retains_keyboard_focus_on_native_selector(
    tabs: dict[str, Any],
) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        "await focusPointAtVisibleIndex(0);chooseNative(keys[0]);renderFocusDetail();",
    )
    assert output["focused"] == {"pollenDepthGroup": "true"}
    assert output["focusIsCurrent"] is True


def test_map_click_selects_exact_taxon_and_cached_site_resets_feature_choices(
    tabs: dict[str, Any],
) -> None:
    first, second = feature(tabs), feature(tabs, taxon=50)
    output = observe(
        tabs,
        [first, second],
        """
await focusPointAtVisibleIndex(0);snapshot('first');
chooseNative(keys.find(key=>JSON.parse(key)[2]==='neotoma:variable:50'));snapshot('manual');
renderFocusDetail();snapshot('rerender');callbacks.next();snapshot('page');
callbacks.overview();callbacks.pollen_composition();snapshot('tab');
chooseNative(keys.find(key=>JSON.parse(key)[2]==='neotoma:variable:51'));
await focusPointAtVisibleIndex(1);snapshot('second');
""",
    )
    snapshots = output["snapshots"]
    first_label = "Native taxon 51 (canonical variable representative; observation name unavailable)"
    assert anchor(snapshots["first"]) == first_label
    for key in ("manual", "rerender", "page", "tab", "second"):
        assert anchor(snapshots[key]) != first_label, key
    assert 'data-pollen-focused-signal="matched"' in snapshots["manual"]
    assert "native taxon 51" in snapshots["manual"]
    assert "native taxon 50" in snapshots["second"]
    for key in ("first", "manual", "rerender", "page", "tab"):
        selected = re.findall(
            r'<g[^>]*data-selected-observation="true"[^>]*aria-label="([^"]+)"',
            snapshots[key],
        )
        assert len(selected) == 1 and "observation-51;" in selected[0], key
    assert (
        "Selected map-signal observation; neotoma:observation:40:50:1;"
        in snapshots["second"]
    )
    assert output["sourceRetained"] and output["cached"] and output["unchanged"]


def test_age_axis_choice_does_not_leak_between_features_on_cached_site(
    tabs: dict[str, Any],
) -> None:
    output = observe(
        tabs,
        [feature(tabs), feature(tabs, taxon=50)],
        """
await focusPointAtVisibleIndex(0);
const key=pollenDisplaySelection(tabs).key,ageKey=pollenAgeAxisData(tabs,key).options[0].key;
selectors['[data-pollen-age-group]'].value=ageKey;callbacks['[data-pollen-age-group]']();snapshot('age');
callbacks.overview();callbacks.pollen_composition();snapshot('return');
await focusPointAtVisibleIndex(1);snapshot('second');
""",
    )
    for key in ("age", "return"):
        assert ">Source age (year)</text>" in output["snapshots"][key]
    assert ">Source age (year)</text>" not in output["snapshots"]["second"]
    assert ">Source depth (unit not supplied)</text>" in output["snapshots"]["second"]
    assert output["unchanged"]


@pytest.mark.parametrize("state", ["unmatched", "incompatible"])
def test_unresolved_source_match_requires_manual_anchor(
    tabs: dict[str, Any], state: str
) -> None:
    signal = feature(tabs)
    if state == "unmatched":
        signal["source_record_id"] = "foreign-sample"
    else:
        add_row(
            tabs["pollen_composition"],
            observation_id="other-context-observation",
            variable_id="neotoma:variable:51",
            source_taxon_id=51,
            source_context="different preparation",
        )
        signal["observation_denominator"] = 2
        signal["contributor_identity"]["observation_ids"].append(
            "other-context-observation"
        )
    output = observe(
        tabs,
        [signal],
        """
await focusPointAtVisibleIndex(0);snapshot('initial');
chooseNative(keys[0]);snapshot('manual');
""",
    )
    assert anchor(output["snapshots"]["initial"]) is None
    assert "<svg" not in output["snapshots"]["initial"]
    assert "<svg" in output["snapshots"]["manual"]
    assert output["sourceRetained"] and output["unchanged"]


def test_shared_source_view_round_trips_exact_variables_and_age_assignments(
    tabs: dict[str, Any],
) -> None:
    output = observe(
        tabs,
        [feature(tabs)],
        """
await focusPointAtVisibleIndex(0);
const original = structuredClone(tabs);
const chooseAge = key => {
  selectors['[data-pollen-age-group]'].value=key;
  callbacks['[data-pollen-age-group]']();
};
const paramsForFocus = async () => {
  await pollenInspectionEpoch(tabs, focusState.recordId);
  await Promise.resolve();
  const params=new URLSearchParams();
  writeSourceInspectionHash(params,focusState.sourceInspection);
  return params;
};
const first = keys[0], second = keys[1];
chooseNative(first);
const originalAge = pollenAgeAxisData(tabs,first).options[0].key;
chooseAge(originalAge);
const firstParams = await paramsForFocus();
chooseNative(second);
const alternativeAge = pollenAgeAxisData(tabs,second).options[1].key;
chooseAge(alternativeAge);
const secondParams = await paramsForFocus();
snapshots.firstParameters = sourceInspectionFromHash(firstParams).selection;
snapshots.secondParameters = sourceInspectionFromHash(secondParams).selection;
await focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(firstParams));
snapshot('first');
await focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(secondParams));
snapshot('second');
const duplicate = new URLSearchParams(firstParams);
duplicate.append('focus_source',secondParams.get('focus_source'));
await focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(duplicate));snapshot('malformed');
const invalidVariable = sourceInspectionFromHash(secondParams);
invalidVariable.selection[1]='missing group';
await focusPointAtVisibleIndex(0,[],invalidVariable);snapshot('missingVariable');
const invalidAge = sourceInspectionFromHash(firstParams);
invalidAge.selection[2]='unavailable assignment';
await focusPointAtVisibleIndex(0,[],invalidAge);snapshot('missingAge');
const unavailable = new URLSearchParams();
writeSourceInspectionHash(unavailable,{status:'epoch_unavailable', selection:null});
const pending = focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(firstParams));
snapshots.pendingGuards = [
  sourceInspectionPending(focusState),focusExportButton.disabled,focusCopyLinkButton.disabled,
];
await pending;
await focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(unavailable));snapshot('unverified');
detailTabsForFeature=async()=>({...original,provenance:{...original.provenance,epoch:'changed'}});
await focusPointAtVisibleIndex(0,[],sourceInspectionFromHash(firstParams));snapshot('stale');
""",
    )
    observed = output["snapshots"]
    first, second = observed["firstParameters"], observed["secondParameters"]
    assert observed["pendingGuards"] == [True, True, True]
    assert first[0] == second[0] and len(first[0]) == 64
    assert first[1] != second[1] and first[2] != second[2]
    assert anchor(observed["first"]) != anchor(observed["second"])
    assert "Chosen source assignment group" in observed["first"]
    assert "Chosen source assignment group" in observed["second"]
    for key, explanation in {
        "malformed": "malformed or ambiguous",
        "unverified": "shared record source could not be verified",
        "missingVariable": "observation group is unavailable",
        "missingAge": "age assignment group is unavailable",
        "stale": "different source edition",
    }.items():
        assert explanation in observed[key]
        assert "<svg" not in observed[key]
    assert output["unchanged"]


def test_browser_reopens_and_exports_the_exact_published_source_choices(
    tabs: dict[str, Any], tmp_path: Path
) -> None:
    from bijux_pollenomics.reporting.map_document.render import (
        write_static_map_document,
    )
    from bijux_pollenomics.reporting.map_document.static_assets import (
        write_static_atlas_assets,
    )
    from bijux_pollenomics.reporting.scope_policy import MAP_SCOPE_POLICIES

    from ....atlas.static_assets.fixtures.layers import build_point_layers
    from ..source_context.source_resources.conftest import build_browser_probe

    root = tmp_path / "source-reader"
    root.mkdir()
    record_id = tabs["overview"]["site_id"]
    layers = build_point_layers()
    features = cast(list[dict[str, Any]], layers[0]["features"])
    features[0]["record_id"] = record_id
    layers[0]["style"] = {"stroke": "#14532d", "fill": "#16a34a"}
    layers[0]["applies_country_filter"] = True
    assets = write_static_atlas_assets(
        root,
        slug="source-reader",
        version="fixture",
        point_layers=layers,
        polygon_layers=[],
        detail_records=[{"record_id": record_id, "tabs": tabs}],
    )
    write_static_map_document(
        root / "index.html",
        "Source inspection control",
        "fixture",
        "Controlled fixture",
        ("Sweden", "Norway"),
        MAP_SCOPE_POLICIES["custom"],
        layers,
        [],
        "_map_assets",
        assets,
    )
    focus = {
        "focus_layer": "pollen-sites",
        "focus_feature": f"record:{record_id}",
        "focus_record": record_id,
        "focus_tab": "pollen_composition",
    }
    probe = build_browser_probe({"root": root, "routes": {}}, tmp_path)
    observed = probe(
        "",
        width=1440,
        driver="const focus="
        + json.dumps(focus)
        + r""";
async function open(url) {
  const loaded = cdp.waitFor('Page.loadEventFired', 15000);
  await cdp.send('Page.navigate', {url});
  await loaded;
}
async function until(expression) {
  const deadline = Date.now() + 10000;
  for (;;) {
    const value = await evaluate(cdp, expression);
    if (value) return value;
    if (Date.now() >= deadline) {
      const state = await evaluate(cdp, "({hash:location.hash,status:document.getElementById('topbar-state-pill')?.textContent,detail:document.querySelector('#focus-detail')?.textContent?.slice(0,240)})");
      throw Error('Source reader did not reach ' + expression + ' ' + JSON.stringify({state,failures}));
    }
    await new Promise(resolve => setTimeout(resolve, 20));
  }
}
await open(origin+'/index.html?fixture=original#'+new URLSearchParams({...focus,basemap:'none',layers:'pollen-sites'}));
const links = [];
for (const index of [0, 1]) {
  await until("document.querySelector('[data-pollen-depth-group]')?.options.length >= 2");
  const intended = await evaluate(cdp, `(() => {
    const input = document.querySelector('[data-pollen-depth-group]');
    input.selectedIndex = ${index};
    input.dispatchEvent(new Event('change'));
    const age = document.querySelector('[data-pollen-age-group]');
    age.selectedIndex = ${index + 1};
    const choices = [input.value, age.value];
    age.dispatchEvent(new Event('change'));
    return choices;
  })()`);
  const selected = await until(`(() => {
    const parsed = JSON.parse(new URLSearchParams(location.hash.slice(1)).get('focus_source'));
    return parsed && JSON.stringify(parsed.slice(1)) === ${JSON.stringify(JSON.stringify(intended))} ? location.href : null;
  })()`);
  links.push(selected);
}
const views = [];
for (const [index, link] of links.entries()) {
  const url = new URL(link);
  url.searchParams.set('fixture', 'shared-'+index);
  await open(url.href);
  views.push(await until("(() => { const group=document.querySelector('[data-pollen-depth-group]')?.value;const age=document.querySelector('[data-pollen-age-group]')?.value;return group && age ? [group,age] : null })()"));
}
await evaluate(cdp, "document.getElementById('focus-export').click()");
const deadline = Date.now() + 10000;
while (!(await readdir(downloadDirectory)).some(name => name.endsWith('.pollen-series.json'))) {
  if (Date.now() >= deadline) throw Error('Source record download did not complete');
  await new Promise(resolve => setTimeout(resolve, 20));
}
const bad = new URL(links[0]);
bad.searchParams.set('fixture', 'stale');
const stale = new URLSearchParams(bad.hash.slice(1));
const selection = JSON.parse(stale.get('focus_source'));
selection[0] = '0'.repeat(64);
stale.set('focus_source', JSON.stringify(selection));
bad.hash = stale.toString();
await open(bad.href);
const refused = await until("document.querySelector('#focus-detail [role=status]')?.textContent?.includes('different source edition')");
return {links,views,refused,staleHasDiagram:await evaluate(cdp,"Boolean(document.querySelector('#focus-detail svg'))")};
""",
    )
    assert observed["failures"] == []
    results = observed["result"]
    assert results["refused"] is True and results["staleHasDiagram"] is False
    from urllib.parse import parse_qs, urlsplit

    selections = [
        json.loads(parse_qs(urlsplit(link).fragment)["focus_source"][0])
        for link in results["links"]
    ]
    assert selections[0][0] == selections[1][0]
    assert selections[0][1] != selections[1][1]
    assert selections[0][2] != selections[1][2]
    assert results["views"] == [entry[1:] for entry in selections]
    (download,) = observed["downloads"]
    payload = json.loads(bytes(download["bytes"]))
    assert payload["selection"]["source_inspection"] == {
        "status": "resolved",
        "source_epoch_sha256": selections[1][0],
        "variable_group_key": selections[1][1],
        "age_assignment_group_key": selections[1][2],
    }
    assert payload["record_id"] == record_id
    assert (
        len(payload["pollen_observations"]["records"])
        == tabs["pollen_composition"]["record_count"]
    )
