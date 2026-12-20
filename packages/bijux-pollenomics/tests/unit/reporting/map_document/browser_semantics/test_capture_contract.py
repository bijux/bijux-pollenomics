from __future__ import annotations

from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE

from .support import run_node_json, template_block


def test_capture_contract_exposes_semantic_frames_and_event_driven_readiness() -> None:
    block = template_block(
        "const ATLAS_CAPTURE_API_VERSION",
        "function updateBasemapReadout",
    )

    assert "'atlas-capture.v1'" in block
    assert "globalThis.BijuxPollenomicsAtlasCapture = Object.freeze" in block
    assert "applyFrame: applyAtlasCaptureFrame" in block
    assert "awaitReady: awaitAtlasCaptureReady" in block
    assert "snapshot: atlasCaptureSnapshot" in block
    assert "new MutationObserver" in block
    assert "document.fonts.ready" in block
    assert "map.invalidateSize({ animate: false })" in block
    assert "window.requestAnimationFrame" in block


def test_capture_contract_preserves_scientific_refusals_and_bp_semantics() -> None:
    block = template_block(
        "const ATLAS_CAPTURE_API_VERSION",
        "function updateBasemapReadout",
    )

    assert "time_start_bp <= time_end_bp" in block
    assert "typeof value !== 'number'" in block
    assert "Number.isFinite(value)" in block
    assert "candidate_succession_capture_not_releasable" in block
    assert "observation_chronology_is_propagation: false" in block
    assert "evidence_role: 'context_only'" in block
    assert (
        "modeledContextSelectedCounts(sourceWindow, [...activeCountries], true).feature_count"
        in block
    )
    assert "visible_source_chronology_point_count:" in block
    assert "source_preset_member_taxon_ids:" in block
    assert "source_preset_catalog_sha256:" in block
    assert "sourceChronologyCapturePresetAuthority" in block
    assert "layer.semantic_role === 'source_chronology_context'" in block
    assert "visible_modeled_context_feature_count:" in block
    assert "isModeledContextFeature(layer, feature.properties || {})" in block
    assert "visible_polygon_feature_count: visiblePolygonFeatureEntries.length" in block
    assert "capture_layers:" in block
    assert "capture_presentation: atlasCapturePresentationSnapshot()" in block
    assert "visible_modeled_no_pollen_data_count:" in block
    assert (
        "modeledContextSelectedCounts(sourceWindow, [...activeCountries], true).no_pollen_data_count"
        in block
    )
    assert "capture_layout:" in block
    assert "view: {" in block
    assert "latitude: map.getCenter().lat" in block
    assert "longitude: map.getCenter().lng" in block
    assert "zoom: map.getZoom()" in block
    assert "overlay_visible: overlayVisible" in block
    assert "overlay_bounded:" in block
    assert "overlay_content_bounded: overlayContentBounded" in block
    assert "overlay_content_overflow:" in block
    assert "overlay_overlaps_map: overlayOverlapsMap" in block
    assert "map_bounded: mapBounds.left >= 0" in block
    assert "map_width_px: Math.round(mapBounds.width)" in block
    assert "scroll_x_px: Math.round(window.scrollX)" in block
    assert "scroll_y_px: Math.round(window.scrollY)" in block
    assert "renderAtlasCaptureOverlay(atlasCaptureSnapshot())" in block
    assert "interpolation_allowed: false" in block
    assert "propagation_use_allowed: false" in block
    assert "capture BP interval exceeds the selected source extent" in block
    assert "const minimum = sourceChronologyTimeValue(facet.time_min_bp)" in block


def test_capture_contract_validates_source_facets_context_metrics_and_view() -> None:
    block = template_block(
        "function normalizeAtlasCaptureFrame",
        "globalThis.BijuxPollenomicsAtlasCapture",
    )

    assert "capture source_level is unavailable" in block
    assert "capture source_code is unavailable" in block
    assert "capture source_taxon is unavailable" in block
    assert "capture modeled-context source window is unavailable" in block
    assert "capture modeled-context quality denominator differs" in block
    assert (
        "frameSpec.no_pollen_data_count !== selectedCounts.no_pollen_data_count"
        in block
    )
    assert "capture modeled-context metric family is unavailable" in block
    assert "capture modeled-context metric is unavailable" in block
    assert "capture basemap is unsupported" in block
    assert "const captureFrame = normalizeAtlasCaptureFrame(frameSpec)" in block
    assert "document.documentElement.classList.add('atlas-capture-mode')" in block
    assert "setBasemap(captureFrame.basemap, { sync: false })" in block
    assert "function atlasCaptureOrientationKeys()" in block
    assert "layer.group === 'orientation'" in block
    assert block.count("activeLayerKeys = new Set(atlasCaptureOrientationKeys())") == 2
    assert "if (sourceLayer) activeLayerKeys.add(sourceLayer.key)" in block
    assert "activeLayerKeys.add(MODELED_CONTEXT.layer_key)" in block
    assert "sourceRecordConcentrationActive = false" in block
    assert "closeHelpDialog()" in block
    assert "setSearchOpen(false, false)" in block
    assert "setFocusState(null)" in block
    assert "map.closePopup()" in block
    assert "map.setView([captureFrame.view.latitude" in block
    assert "setPanelCollapsed(true, false)" in block
    assert "setLegendCollapsed(true, false)" in block
    assert "renderAtlasCaptureOverlay(atlasCaptureSnapshot())" in block
    assert "map.invalidateSize({ animate: false })" in block


def test_capture_normalizes_counts_for_the_selected_countries() -> None:
    helpers = template_block(
        "function captureFrameNumber", "async function awaitAtlasCaptureReady"
    )
    observed = run_node_json(
        """
const COUNTRIES=['Denmark','Finland','Norway','Sweden'];
const BASEMAP_NAMES=['none'];
let activeCountries=new Set(COUNTRIES);
const MODELED_CONTEXT_WINDOWS=[{label:'window',feature_count:75,no_pollen_data_count:48,
 country_counts:{Denmark:6,Finland:19,Norway:24,Sweden:26},
 country_invalid_zero_mass_counts:{Denmark:0,Finland:0,Norway:0,Sweden:1},
 country_quality_class_counts:{Denmark:{no_pollen_data:5},Finland:{no_pollen_data:11},Norway:{no_pollen_data:17},Sweden:{no_pollen_data:15}}}];
function modeledContextAvailable(){return true}
function modeledContextFamilyByKey(){return {key:'cover',default_metric_key:'OL',metrics:[{key:'OL'}]}}
"""
        + helpers
        + """
function attempt(countries,feature_count,no_pollen_data_count,invalid_zero_mass_count=1){
 try { const result=normalizeAtlasCaptureFrame({story_kind:'modeled_context',source_window_label:'window',metric_family_key:'cover',countries,feature_count,no_pollen_data_count,invalid_zero_mass_count}); return result.countries; }
 catch (error) {return error.message;}
}
const legacy={...MODELED_CONTEXT_WINDOWS[0]}; delete legacy.country_invalid_zero_mass_counts;
const legacySnapshot=modeledContextSelectedCounts(legacy,['Sweden'],true);
let legacyRefused=false; try { modeledContextSelectedCounts(legacy,['Sweden']); } catch { legacyRefused=true; }
console.log(JSON.stringify({sweden:attempt(['Sweden'],26,15),nordic:attempt(COUNTRIES,75,48),
 mismatch:attempt(['Sweden'],75,48),zeroMismatch:attempt(['Sweden'],26,15,0),empty:attempt([],0,0),unavailable:attempt(['Iceland'],0,0),legacySnapshot,legacyRefused}));
"""
    )
    assert observed == {
        "sweden": ["Sweden"],
        "nordic": ["Denmark", "Finland", "Norway", "Sweden"],
        "mismatch": "capture modeled-context quality denominator differs",
        "zeroMismatch": "capture modeled-context quality denominator differs",
        "empty": "capture countries must be a non-empty array",
        "unavailable": "capture countries contain an unsupported country",
        "legacySnapshot": {
            "feature_count": 26,
            "no_pollen_data_count": 15,
            "invalid_zero_mass_count": None,
        },
        "legacyRefused": True,
    }


def test_capture_resets_prior_obscuring_ui_and_concentration_state() -> None:
    apply_frame = template_block(
        "async function applyAtlasCaptureFrame",
        "globalThis.BijuxPollenomicsAtlasCapture",
    )
    observed = run_node_json(
        """
let atlasCaptureGeneration=0,staticAtlasLoadGeneration=0;
let sourceRecordConcentrationActive=true;
let sourceRecordConcentrationSnapshot={status:'available'};
let activeEvidenceDisplay={mode:'edges'};
function resetEvidenceDisplay(){return {mode:'both'}}
let atlasCapturePresentation={stale:true};
let activeCountries=new Set();
let activeLayerKeys=new Set();
let activeSourceChronologyCode='';
let activeSourceChronologyTaxon='';
let sourceChronologyTaxonSearch='stale';
let timeStartBp=0;
let timeIntervalYears=0;
let helpOpen=true;
let searchOpen=true;
let focusOpen=true;
let popupOpen=true;
const document={documentElement:{classList:{add(){}}}};
const window={scrollTo(){}};
const map={invalidateSize(){},setView(){},closePopup(){popupOpen=false;}};
function normalizeAtlasCaptureFrame(value){return value;}
function stopTimePlayback(){}
function stopModeledContextPlayback(){}
function closeHelpDialog(){helpOpen=false;}
function setSearchOpen(open){searchOpen=open;}
function setFocusState(state){focusOpen=Boolean(state);}
function setBasemap(){}
function deactivateModeledContext(){}
function selectSourceChronologyLevel(){}
function sourceChronologyLayerForLevel(){return {key:'source-taxon'};}
function atlasCaptureOrientationKeys(){return ['boundaries'];}
function setPanelCollapsed(){}
function setLegendCollapsed(){}
async function renderMapState(){}
function atlasCaptureSnapshot(){return {
  sourceRecordConcentrationActive,
  sourceRecordConcentrationSnapshot,
  evidenceMode:activeEvidenceDisplay.mode,
  helpOpen,
  searchOpen,
  focusOpen,
  popupOpen,
};}
function renderAtlasCaptureOverlay(){}
async function awaitAtlasCaptureReady(){return atlasCaptureSnapshot();}
"""
        + apply_frame
        + """
(async()=>console.log(JSON.stringify(await applyAtlasCaptureFrame({
  storyKind:'source_chronology',countries:['SE'],basemap:'none',
  sourceLevel:'source_taxon',sourceTaxon:'Secale',
  frameWindow:{youngerBp:0,olderBp:100},view:null,
}))))();
"""
    )
    assert observed == {
        "sourceRecordConcentrationActive": False,
        "sourceRecordConcentrationSnapshot": None,
        "evidenceMode": "both",
        "helpOpen": False,
        "searchOpen": False,
        "focusOpen": False,
        "popupOpen": False,
    }


def test_capture_overlay_keeps_map_clear_and_labels_evidence_in_every_frame() -> None:
    block = template_block(
        "function atlasCaptureOrientationKeys",
        "async function applyAtlasCaptureFrame",
    )

    for element_id in (
        "atlas-capture-role",
        "atlas-capture-time",
        "atlas-capture-title",
        "atlas-capture-counts",
        "atlas-capture-key",
        "atlas-capture-caveat",
    ):
        assert f'id="{element_id}"' in MAP_DOCUMENT_TEMPLATE
    assert ".atlas-capture-overlay {\n        display: none;" in MAP_DOCUMENT_TEMPLATE
    assert (
        "html.atlas-capture-mode .atlas-capture-overlay {\n        position: fixed;"
        in MAP_DOCUMENT_TEMPLATE
    )
    assert (
        "html.atlas-capture-mode body {\n        overflow: hidden;"
        in MAP_DOCUMENT_TEMPLATE
    )
    assert (
        "html.atlas-capture-mode .map-stage:has(> .focus-card:not([hidden])) {\n        position: fixed;"
        in MAP_DOCUMENT_TEMPLATE
    )
    assert "html.atlas-capture-mode .map-topbar" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .floating-legend" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .control-panel" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .map-status" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .focus-card" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .help-dialog" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .leaflet-popup" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .map-stage" in MAP_DOCUMENT_TEMPLATE
    assert "atlasCapturePresentation !== null" in MAP_DOCUMENT_TEMPLATE
    assert (
        "window.scrollTo({ top: 0, left: 0, behavior: 'auto' });"
        in MAP_DOCUMENT_TEMPLATE
    )
    assert (
        MAP_DOCUMENT_TEMPLATE.count(
            "window.scrollTo({ top: 0, left: 0, behavior: 'auto' });"
        )
        == 3
    )
    assert "padding-left: 330px" in MAP_DOCUMENT_TEMPLATE
    assert "width: 286px" in MAP_DOCUMENT_TEMPLATE
    assert "html.atlas-capture-mode .atlas-capture-heading" in MAP_DOCUMENT_TEMPLATE
    assert "justify-items: start" in MAP_DOCUMENT_TEMPLATE
    assert ".atlas-capture-time {\n        flex: 0 1 auto;" in (MAP_DOCUMENT_TEMPLATE)
    assert MAP_DOCUMENT_TEMPLATE.count("overflow-wrap: anywhere;") >= 4
    assert "Observed source chronology" in block
    assert "Modeled context · published source window" in block
    assert "Neotoma ${row.value} — ${row.label}" in block
    assert "Neotoma exact source-reported taxon — ${row.label}" in block
    assert "Neotoma source sample presence" in block
    assert "PANGAEA 937075 modeled context — ${metric.label}" in block
    assert "governed source nodes in this interval" in block
    assert "contributing observations" in block
    assert "published cells visible" in block
    assert "no pollen data or zero total source taxon mass · N/A, not 0" in block
    assert "site, node, and display-cluster counts are not abundance" in block
    assert "not an accepted classification or abundance" in block
    assert "no interpolation, flow, propagation, migration, or causation" in block
    assert "not an observed pollen trajectory" in block
    assert "no atlas interpolation, flow, propagation, migration" in block
    assert "schema_version: 'atlas-capture-presentation.v1'" in block
    assert "null_handling: 'null_not_zero'" in block
    assert "interpolation_allowed: false" in block
    assert "propagation_use_allowed: false" in block
    assert "function atlasCapturePresentationSnapshot()" in block
    assert "window.getComputedStyle(cue)" in block
    assert "key_items: keyItems" in block
    assert (
        'style="background:${escapeHtml(item.fill)};border-color:${escapeHtml(item.stroke)};"'
        in block
    )
    assert "cue: 'cluster-count', fill: layerFill, stroke: layerStroke" in block
    assert (
        "atlasCaptureKey.innerHTML = keyItems.map(atlasCaptureKeyItemHtml).join('')"
        in block
    )


def test_capture_overlay_refuses_to_invent_a_missing_modeled_denominator() -> None:
    helper = template_block(
        "function modeledContextPublishedCellCountLabel",
        "function renderAtlasCaptureOverlay",
    )
    observed = run_node_json(
        helper
        + """
console.log(JSON.stringify({
  missing:modeledContextPublishedCellCountLabel({}),
  nullValue:modeledContextPublishedCellCountLabel({modeled_context:{feature_count:null}}),
  blank:modeledContextPublishedCellCountLabel({modeled_context:{feature_count:''}}),
  array:modeledContextPublishedCellCountLabel({modeled_context:{feature_count:[]}}),
  zero:modeledContextPublishedCellCountLabel({modeled_context:{feature_count:0}}),
  published:modeledContextPublishedCellCountLabel({modeled_context:{feature_count:1875}}),
}));
"""
    )

    assert observed == {
        "missing": "unavailable",
        "nullValue": "unavailable",
        "blank": "unavailable",
        "array": "unavailable",
        "zero": "0",
        "published": "1875",
    }
    assert "snapshot.modeled_context?.feature_count ?? 0" not in MAP_DOCUMENT_TEMPLATE


def test_capture_country_framing_is_quiet_without_changing_interactive_style() -> None:
    block = template_block("function renderPolygonLayers", "function updateStats")

    assert "classList.contains('atlas-capture-mode')" in block
    assert "color: '#64748b', weight: 1.1" in block
    assert "fillOpacity: 0.025, opacity: 0.62" in block
    assert "const style = countryStyle(country)" in block


def test_capture_omits_source_chronology_without_an_active_governed_facet() -> None:
    block = template_block(
        "function atlasCaptureSnapshot", "function atlasCaptureOrientationKeys"
    )

    assert "const sourceChronologyAvailable = Boolean(" in block
    assert "activeLayerKeys.has(sourceLayer.key)" in block
    assert "&& sourceFacet" in block
    assert "source_chronology: sourceChronologyAvailable ? {" in block
    assert "} : null," in block


def test_capture_frame_numbers_refuse_coercion_but_preserve_numeric_zero() -> None:
    helpers = template_block(
        "function captureFrameNumber",
        "function normalizeAtlasCaptureFrame",
    )
    observed = run_node_json(
        helpers
        + """
function outcome(callback) {
  try { return {status:'accepted', value:callback()}; }
  catch (error) { return {status:'refused', message:error.message}; }
}
const invalidNumbers=[null,undefined,'','0',-1,false,true,[],{}];
const invalidViews=[
  null,
  [],
  {},
  {latitude:null,longitude:0,zoom:0},
  {latitude:0,longitude:'',zoom:0},
  {latitude:0,longitude:0,zoom:false},
];
console.log(JSON.stringify({
  zero:outcome(()=>captureFrameNumber(0,'frame')),
  invalidNumbers:invalidNumbers.map((value)=>outcome(()=>captureFrameNumber(value,'frame')).status),
  defaultView:outcome(()=>captureFrameView(undefined)),
  zeroView:outcome(()=>captureFrameView({latitude:0,longitude:0,zoom:0})),
  signedView:outcome(()=>captureFrameView({latitude:-33.9,longitude:-70.7,zoom:4})),
  invalidViews:invalidViews.map((value)=>outcome(()=>captureFrameView(value)).status),
}));
"""
    )

    assert observed == {
        "zero": {"status": "accepted", "value": 0},
        "invalidNumbers": ["refused"] * 9,
        "defaultView": {"status": "accepted", "value": None},
        "zeroView": {
            "status": "accepted",
            "value": {"latitude": 0, "longitude": 0, "zoom": 0},
        },
        "signedView": {
            "status": "accepted",
            "value": {"latitude": -33.9, "longitude": -70.7, "zoom": 4},
        },
        "invalidViews": ["refused"] * 6,
    }


def test_capture_readiness_waits_for_completion_and_refuses_unavailable_selection() -> (
    None
):
    readiness = template_block(
        "async function awaitAtlasCaptureReady", "function atlasCaptureSnapshot"
    )
    observed = run_node_json(
        r"""
const assert=require('node:assert/strict');
let busy='true',callback,frames=0,snapshots=0,invalidations=0,fontReads=0,fontWait=null,onFrame=null;
const emptyState={dataset:{reason:'loading'}};
const document={getElementById(){return {getAttribute(){return busy}}},
 fonts:{get ready(){fontReads++;return fontWait??Promise.resolve()}}};
const window={setTimeout(fn,ms){assert.equal(ms,30000);return 1},clearTimeout(){},
 scrollTo(){},requestAnimationFrame(fn){frames++;setImmediate(()=>{onFrame?.();fn()})}};
const map={invalidateSize(){invalidations++}};
class MutationObserver{constructor(fn){callback=fn}observe(){}disconnect(){}}
function atlasCaptureSnapshot(){snapshots++;return {complete:true}}
"""
        + readiness
        + r"""
(async()=>{
 let settled=false;const ready=awaitAtlasCaptureReady().then(value=>{settled=true;return value});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(settled,false);assert.equal(fontReads,0);assert.equal(frames,0);assert.equal(snapshots,0);
 busy='false';emptyState.dataset.reason='not_empty';callback();assert.deepEqual(await ready,{complete:true});
 assert.equal(frames,4);assert.equal(fontReads,2);assert.equal(invalidations,2);assert.equal(snapshots,1);
 emptyState.dataset.reason='loading_unavailable';await assert.rejects(awaitAtlasCaptureReady(),/selection is unavailable/);
 assert.equal(frames,4);assert.equal(snapshots,1);
 emptyState.dataset.reason='not_empty';let releaseFonts;fontWait=new Promise(resolve=>releaseFonts=resolve);
 const duringFonts=awaitAtlasCaptureReady();busy='true';emptyState.dataset.reason='loading';releaseFonts();
 await assert.rejects(duringFonts,/changed before readiness/);assert.equal(snapshots,1);
 busy='false';emptyState.dataset.reason='not_empty';fontWait=null;
 onFrame=()=>{emptyState.dataset.reason='loading_unavailable'};
 await assert.rejects(awaitAtlasCaptureReady(),/changed before readiness/);assert.equal(snapshots,1);
 console.log(JSON.stringify({settled,snapshots,unavailableRefused:true,fontAndFrameRacesRefused:true}));
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    )
    assert observed == {
        "settled": True,
        "snapshots": 1,
        "unavailableRefused": True,
        "fontAndFrameRacesRefused": True,
    }


def test_overlapping_capture_frames_refuse_superseded_and_failed_renders() -> None:
    apply_frame = template_block(
        "async function applyAtlasCaptureFrame",
        "globalThis.BijuxPollenomicsAtlasCapture",
    )
    observed = run_node_json(
        """
let atlasCaptureGeneration=0,staticAtlasLoadGeneration=0,sourceRecordConcentrationActive=false,sourceRecordConcentrationSnapshot=null;
let activeEvidenceDisplay=null,atlasCapturePresentation=null,activeCountries=new Set(),activeLayerKeys=new Set();
let activeSourceChronologyCode='',activeSourceChronologyTaxon='',sourceChronologyTaxonSearch='';
let timeStartBp=0,timeIntervalYears=0,modeledContextFamilyKey='',modeledContextMetricKey='';
const MODELED_CONTEXT={layer_key:'model'};const document={documentElement:{classList:{add(){}}}};
const window={scrollTo(){}};const map={closePopup(){},invalidateSize(){},setView(){}};
function normalizeAtlasCaptureFrame(x){return x}function resetEvidenceDisplay(){return {mode:'both'}}
function stopTimePlayback(){}function stopModeledContextPlayback(){}function closeHelpDialog(){}
function setSearchOpen(){}function setFocusState(){}function setBasemap(){}function deactivateModeledContext(){}
function selectSourceChronologyLevel(){}function sourceChronologyLayerForLevel(){return {key:'source'}}
function atlasCaptureOrientationKeys(){return []}function setPanelCollapsed(){}function setLegendCollapsed(){}
let selected=[];let renders=[];function selectModeledContextWindow(){return new Promise(resolve=>selected.push(resolve))}
function renderMapState(){return new Promise(resolve=>renders.push(resolve))}
function atlasCaptureSnapshot(){return {timeStartBp}}function renderAtlasCaptureOverlay(){}
let delayReady=false,readyResolve=null;
function awaitAtlasCaptureReady(){return delayReady ? new Promise(resolve=>{readyResolve=resolve}) : Promise.resolve(atlasCaptureSnapshot())}
"""
        + apply_frame
        + """
const frame=(kind,start)=>({storyKind:kind,countries:['SE'],basemap:'none',sourceLevel:'sample',
  frameWindow:{youngerBp:start,olderBp:start+10},sourceWindowIndex:0,familyKey:'f',metricKey:'m',view:null});
(async()=>{
 const sourceA=applyAtlasCaptureFrame(frame('source_chronology',10)).then(()=>false,()=>true);
 const sourceB=applyAtlasCaptureFrame(frame('source_chronology',20));renders[0](true);renders[1](true);
 const sourceRefused=await sourceA, sourceResult=await sourceB;
 const modelA=applyAtlasCaptureFrame(frame('model',0)).then(()=>false,()=>true);
 const modelB=applyAtlasCaptureFrame(frame('model',0));selected[0](true);selected[1](true);
 const modelRefused=await modelA;await Promise.resolve();renders[2](true);await modelB;
 const failed=applyAtlasCaptureFrame(frame('model',0)).then(()=>false,()=>true);selected[2](false);
 const failedRefused=await failed;
 delayReady=true;const external=applyAtlasCaptureFrame(frame('source_chronology',30)).then(()=>false,()=>true);
 renders[3](true);await Promise.resolve();staticAtlasLoadGeneration+=1;readyResolve(atlasCaptureSnapshot());
 console.log(JSON.stringify({sourceRefused,sourceTime:sourceResult.timeStartBp,modelRefused,failed:failedRefused,externalRefused:await external}));
})();
"""
    )
    assert observed == {
        "sourceRefused": True,
        "sourceTime": 20,
        "modelRefused": True,
        "failed": True,
        "externalRefused": True,
    }
