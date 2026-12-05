from __future__ import annotations

import json

from bijux_pollenomics.reporting.map_document import render_multi_country_map_html
from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE
from bijux_pollenomics.reporting.map_publication import MapScopePolicy

from .controls.selection.test_scientific_picker import SCRIPT
from .controls.selection.test_scientific_picker_mounting import MOUNT
from .support import run_node_json, template_block


def test_static_assets_keep_generic_untimed_context_at_full_extent() -> None:
    helper = template_block(
        "function staticAtlasTimeNeeded", "function staticAtlasSignalNeeded"
    )
    observed = run_node_json(
        """
const TIME_HAS_DATA=true; const STATIC_ATLAS_BOOTSTRAP={sequence_context_nodes:{asset_keys:[]}};
let timeStartBp=0,timeIntervalYears=1000;
function timeWindowEndBp(){return timeStartBp+timeIntervalYears}
function timeFilterUsesFullExtent(){return timeStartBp===0&&timeWindowEndBp()>=1000}
function staticAtlasNonnegativeInteger(value){return Number(value)}
const row={asset_key:'untimed',record_count:359,untimed_record_count:359,contextual_chronology_record_count:0,time_min_bp:null,time_max_bp:null};
const generic={applies_time_filter:true,semantic_role:'archaeological_context'};
const source={applies_time_filter:true,semantic_role:'source_chronology_context'};
"""
        + helper
        + """
const genericFull=staticAtlasTimeNeeded(row,generic);
const sourceFull=staticAtlasTimeNeeded(row,source);
timeStartBp=100;timeIntervalYears=100;
console.log(JSON.stringify({genericFull,sourceFull,genericNarrow:staticAtlasTimeNeeded(row,generic),sourceNarrow:staticAtlasTimeNeeded(row,source)}));
"""
    )

    assert observed == {
        "genericFull": True,
        "sourceFull": False,
        "genericNarrow": False,
        "sourceNarrow": False,
    }


def test_country_filtered_assets_require_a_governed_active_country() -> None:
    helper = template_block(
        "function staticAtlasCountryNeeded", "function staticAtlasTimeNeeded"
    )
    observed = run_node_json(
        """
const activeCountries=new Set(['Sweden']);
const layer={applies_country_filter:true};
function animalSourceChronologyCountryFilterBypassed(){return false}
"""
        + helper
        + """
console.log(JSON.stringify({
  sweden:staticAtlasCountryNeeded({country_keys:['Sweden']},layer),
  norway:staticAtlasCountryNeeded({country_keys:['Norway']},layer),
  unassigned:staticAtlasCountryNeeded({country_keys:['UNASSIGNED']},layer),
  blank:staticAtlasCountryNeeded({country_keys:[]},layer),
}));
"""
    )

    assert observed == {
        "sweden": True,
        "norway": False,
        "unassigned": False,
        "blank": False,
    }


def test_country_filtered_features_refuse_blank_country_values() -> None:
    visibility = template_block(
        "function pointFeatureVisible", "function geoJsonPositionIsAdmitted"
    )
    observed = run_node_json(
        """
const activeLayerKeys=new Set(['points','polygons']);
const activeCountries=new Set(['Sweden']);
function featureCoordinatePair(){return {latitude:59,longitude:18}}
function pointFeatureInTimeWindow(){return true}
function sourceChronologyFeatureMatches(){return true}
function featureMatchesAnimalFilters(){return true}
function featureMatchesScientificSelection(){return true}
function animalSourceChronologyCountryFilterBypassed(){return false}
function isRetainedNeighborContext(){return false}
function animalSourceChronologyLayerIsValid(){return true}
function animalSourceChronologyFeatureIsValid(){return true}
function modeledContextFeatureVisible(){return true}
function featureInTimeWindow(){return true}
const points={key:'points',applies_country_filter:true};
const polygons={key:'polygons',applies_country_filter:true};
"""
        + visibility
        + """
console.log(JSON.stringify({
  pointSweden:pointFeatureVisible(points,{country:'Sweden'}),
  pointBlank:pointFeatureVisible(points,{country:''}),
  polygonSweden:polygonFeatureVisible(polygons,{country:'Sweden'}),
  polygonBlank:polygonFeatureVisible(polygons,{country:''}),
}));
"""
    )

    assert observed == {
        "pointSweden": True,
        "pointBlank": False,
        "polygonSweden": True,
        "polygonBlank": False,
    }


def test_animal_candidates_refuse_blank_country_values() -> None:
    helper = template_block(
        "function animalCandidateEntries", "function animalEntryMatchesFilters"
    )
    observed = run_node_json(
        """
const layer={key:'animals',applies_country_filter:true,features:[
  {record_id:'sweden',country:'Sweden'},
  {record_id:'blank',country:''},
]};
const POINT_LAYERS=[layer];
const activeLayerKeys=new Set(['animals']);
const activeCountries=new Set(['Sweden']);
function isAnimalLayer(){return true}
function pointFeatureInTimeWindow(){return true}
function animalSourceChronologyCountryFilterBypassed(){return false}
"""
        + helper
        + """
console.log(JSON.stringify(animalCandidateEntries().map(({feature})=>feature.record_id)));
"""
    )

    assert observed == ["sweden"]


def test_generic_untimed_exclusion_reports_exact_or_ambiguous_denominator() -> None:
    helper = template_block(
        "function genericUntimedExclusion", "function sourceChronologyUntimedExclusion"
    )
    observed = run_node_json(
        """
let STATIC_ATLAS_INLINE=false;
const COUNTRIES=['Denmark','Finland','Norway','Sweden'];
const activeLayerKeys=new Set(['context']);
const ALL_LAYERS=[{key:'context',applies_time_filter:true,applies_country_filter:true,semantic_role:'context'}];
const STATIC_ATLAS_BOOTSTRAP={assets:[
  {asset_key:'sweden',domain:'nodes',layer_key:'context',record_count:4,country_keys:['Sweden'],untimed_record_count:4,chronology_absent_record_count:1,refused_chronology_record_count:2,contextual_chronology_record_count:1},
  {asset_key:'mixed',domain:'nodes',layer_key:'context',record_count:3,country_keys:['Sweden','Norway'],untimed_record_count:3,chronology_absent_record_count:1,refused_chronology_record_count:1,contextual_chronology_record_count:1},
]};
function staticAtlasNonnegativeInteger(value){return Number(value)}
function featureTimeAdmission(feature){return {status:feature.status}}
function isSequenceCoverageContext(){return false}
let activeCountries=new Set(COUNTRIES);
"""
        + helper
        + """
const all=genericUntimedExclusion();
activeCountries=new Set(['Sweden']);
const sweden=genericUntimedExclusion();
STATIC_ATLAS_INLINE=true;
ALL_LAYERS[0].features=[
  {country:'Sweden',status:'absent'},
  {country:'Sweden',status:'valid'},
  {country:'Sweden',status:'refused'},
  {country:'Norway',status:'contextual'},
];
const inline=genericUntimedExclusion();
console.log(JSON.stringify({all,sweden,inline}));
"""
    )

    assert observed == {
        "all": {
            "status": "unavailable",
            "count": None,
            "split_status": "unavailable",
            "absent_count": None,
            "refused_count": None,
            "contextual_count": None,
        },
        "sweden": {
            "status": "unavailable",
            "count": None,
            "split_status": "unavailable",
            "absent_count": None,
            "refused_count": None,
            "contextual_count": None,
        },
        "inline": {
            "status": "available",
            "count": 2,
            "split_status": "available",
            "absent_count": 1,
            "refused_count": 1,
            "contextual_count": 0,
        },
    }


def test_provider_failure_reaches_no_basemap_without_mutating_evidence() -> None:
    basemap_helpers = template_block(
        "function nextBasemapAfter", "Object.entries(basemaps)"
    )
    observed = run_node_json(
        """
const BASEMAP_FALLBACK_ORDER=['street','terrain','none'];
const BASEMAP_NAMES=[...BASEMAP_FALLBACK_ORDER];
const failedBasemaps=new Set(['street','terrain']);
const basemapErrorCounts=new Map();
const evidence=[{record_id:'site:1',latitude:0,longitude:0}];
let currentBasemap='terrain', activeBasemap='terrain', readout='';
const map={removed:0,removeLayer(){this.removed += 1}};
const basemaps={terrain:{added:0,addTo(){this.added += 1}}};
const document={querySelectorAll(){return []}};
function updateBasemapReadout(message){readout=message}
function syncHashState(){}
"""
        + basemap_helpers
        + """
const fallback=nextBasemapAfter('terrain');
setBasemap(fallback,{reason:'provider unavailable; evidence unaffected'});
console.log(JSON.stringify({fallback,currentBasemap,activeBasemap,readout,evidence,mapRemoved:map.removed}));
"""
    )

    assert observed == {
        "fallback": "none",
        "currentBasemap": "none",
        "activeBasemap": None,
        "readout": "provider unavailable; evidence unaffected",
        "evidence": [{"record_id": "site:1", "latitude": 0, "longitude": 0}],
        "mapRemoved": 1,
    }


def test_empty_and_provider_failure_modes_are_explicit() -> None:
    assert "const MAX_PROVIDER_TILE_ERRORS = 3" in MAP_DOCUMENT_TEMPLATE
    assert "failedBasemaps.add(name)" in MAP_DOCUMENT_TEMPLATE
    assert "return 'none'" in MAP_DOCUMENT_TEMPLATE
    assert 'data-basemap="none"' in MAP_DOCUMENT_TEMPLATE
    assert "Evidence data unaffected." in MAP_DOCUMENT_TEMPLATE
    assert "renderSelectionEmptyStatePanel();" in MAP_DOCUMENT_TEMPLATE
    assert "pointCount: visiblePointEntries.length" in MAP_DOCUMENT_TEMPLATE
    assert "polygonLayerCount: renderedPolygonLayers.length" in MAP_DOCUMENT_TEMPLATE
    assert "failure.setAttribute('role', 'alert')" in MAP_DOCUMENT_TEMPLATE


def test_scientific_controls_cover_all_resolution_levels() -> None:
    resolution_order = template_block(
        "const SCIENTIFIC_RESOLUTION_ORDER", "const DETAIL_RECORDS"
    )
    selection_helpers = template_block(
        "function featureMatchesScientificSelection", "function pointFeatureVisible"
    )
    control_renderer = template_block(
        "function renderScientificControls", "function visibleGovernedEdges"
    )
    observed = run_node_json(
        SCRIPT
        + MOUNT
        + """
const SCIENTIFIC_SIGNALS=[
  {signal_id:'group:crops',feature_key:'group:crops',resolution:'group',label:'Crops',status:'accepted',color:'#14532d',non_color_cue:'triangle'},
  {signal_id:'subgroup:cereals',feature_key:'subgroup:cereals',resolution:'subgroup',label:'Cereals',status:'accepted',color:'#92400e',non_color_cue:'square',parent_signal_id:'group:crops'},
  {signal_id:'role:direct',feature_key:'role:direct',resolution:'role',label:'Direct indicator',status:'accepted',color:'#1e40af',non_color_cue:'diamond'},
  {signal_id:'taxon:wheat',feature_key:'taxon:wheat',resolution:'taxon',label:'Wheat',status:'accepted',color:'#581c87',non_color_cue:'circle'},
];
const activeScientificSignalIds=new Set(['subgroup:cereals']);
const ATLAS_EVIDENCE={classifications_status:'available'};
const scientificStatus={textContent:''}, scientificFilters={innerHTML:'',addEventListener(){}};
const scientificActions={hidden:false};
const scientificSummary={textContent:''};
const sourceChronologyShortcuts={hidden:false,querySelectorAll(){return []}};
const document={getElementById(){return {open:true}},querySelectorAll(){return []}};
let scientificPinValues=[],scientificPinnedIds=null,scientificCatalog=null,scientificPickerController=null,scientificPickerStatus='not_loaded';
const evidenceToolsError=null;
function currentEvidenceTools(){return {pickerCatalog:scientificPickerCatalog,pickerInitial:scientificPickerInitialState,pickerHtml:renderScientificPicker,pickerMount:mountScientificPicker}}
function sourceChronologyLayers(){return []}
function escapeHtml(value){return String(value)}
function scientificCueGlyph(){return 'x'}
"""
        + resolution_order
        + selection_helpers
        + control_renderer
        + """
const layer={scientific_selection_enabled:true};
const feature={scientific_signal_ids:['subgroup:cereals']};
renderScientificControls();
console.log(JSON.stringify({
  order:SCIENTIFIC_RESOLUTION_ORDER,
  selected:featureMatchesScientificSelection(layer,feature),
  signals:scientificSignalsForFeature(feature).map((row)=>row.signal_id),
  subgroupControl:scientificFilters.innerHTML.includes('data-scientific-action="hide" data-scientific-id="subgroup:cereals"'),
}));
"""
    )

    assert observed == {
        "order": ["whole", "group", "subgroup", "role", "taxon"],
        "selected": True,
        "signals": ["subgroup:cereals"],
        "subgroupControl": True,
    }


def test_scientific_controls_only_offer_source_views_when_the_scope_has_them() -> None:
    control_renderer = template_block(
        "function renderScientificControls", "function visibleGovernedEdges"
    )
    observed = run_node_json(
        """
const SCIENTIFIC_SIGNALS=[];
const SCIENTIFIC_RESOLUTION_ORDER=['whole','group','subgroup','role','taxon'];
const activeScientificSignalIds=new Set();
const ATLAS_EVIDENCE={classifications_status:'unavailable'};
const scientificStatus={textContent:''}, scientificFilters={innerHTML:''};
const scientificActions={hidden:false};
const scientificSummary={textContent:''};
const shortcutButtons=Array.from({length:6},()=>({disabled:false}));
const sourceChronologyShortcuts={
  hidden:false,
  querySelectorAll(selector){
    if(selector!=='[data-source-shortcut]') throw new Error('unexpected selector');
    return shortcutButtons;
  },
};
const document={querySelectorAll(){return []}};
let sourceLayerCount=0;
function sourceChronologyLayers(){return Array.from({length:sourceLayerCount},()=>({}))}
function escapeHtml(value){return String(value)}
function scientificCueGlyph(){return 'x'}
"""
        + control_renderer
        + """
function snapshot(){
  return {
    status:scientificStatus.textContent,
    summary:scientificSummary.textContent,
    shortcutsHidden:sourceChronologyShortcuts.hidden,
    shortcutsDisabled:shortcutButtons.every((button)=>button.disabled),
  };
}
renderScientificControls();
const withoutSourceChronology=snapshot();
sourceLayerCount=1;
renderScientificControls();
const withSourceChronology=snapshot();
console.log(JSON.stringify({withoutSourceChronology,withSourceChronology}));
"""
    )

    assert observed == {
        "withoutSourceChronology": {
            "status": (
                "Harmonized scientific classifications are awaiting qualified "
                "review. This scope has no source-native pollen chronology layers."
            ),
            "summary": "Accepted classifications unavailable",
            "shortcutsHidden": True,
            "shortcutsDisabled": True,
        },
        "withSourceChronology": {
            "status": (
                "Harmonized scientific classifications are awaiting qualified "
                "review. Source-native pollen-bearing sample presence, ecological-code, "
                "and exact-label chronology remains available below without asserting "
                "equivalence."
            ),
            "summary": "Source-native views available",
            "shortcutsHidden": False,
            "shortcutsDisabled": False,
        },
    }
    assert ".source-shortcuts[hidden] { display: none; }" in MAP_DOCUMENT_TEMPLATE


def test_inline_payload_supplies_the_runtime_filter_budget() -> None:
    policy = MapScopePolicy(
        key="test",
        label="Test",
        eyebrow_label="Test",
        summary="Test",
        bounds_summary="Test",
        default_basemap="none",
        initial_diameter_km=0,
        minimum_bounds=((0.0, 0.0), (1.0, 1.0)),
        filter_surfaces=(),
        legend_sections=(),
        visible_caveats=(),
        engine_summary="Test",
    )
    document = render_multi_country_map_html(
        "Test",
        "test-build",
        "2026-09-05",
        ("Sweden",),
        policy,
        [],
        [],
        "assets",
    )
    bootstrap_json = document.split(
        '<script id="atlas-static-bootstrap" type="application/json">', 1
    )[1].split("</script>", 1)[0]
    bootstrap = json.loads(bootstrap_json)
    runtime = run_node_json(
        f"const bootstrap={bootstrap_json}; console.log(JSON.stringify({{"
        "budget:bootstrap.budgets.filter_main_thread_max_ms,"
        "slow:51 > Number(bootstrap.budgets.filter_main_thread_max_ms)"
        "}));"
    )

    assert bootstrap["schema_version"] == "atlas-inline-bootstrap.v1"
    assert bootstrap["budgets"]["filter_main_thread_max_ms"] == 50
    assert isinstance(bootstrap["budgets"]["filter_main_thread_max_ms"], int)
    assert runtime == {"budget": 50, "slow": True}


def test_static_context_nodes_load_and_exclusion_count_is_not_overstated() -> None:
    time_helper = template_block(
        "function staticAtlasTimeNeeded", "function staticAtlasSignalNeeded"
    )
    count_helper = template_block(
        "function genericUntimedExclusion", "function sourceChronologyUntimedExclusion"
    )
    observed = run_node_json(
        """
const TIME_HAS_DATA=true; const timeStartBp=1500;
function timeWindowEndBp(){return 1600} function timeFilterUsesFullExtent(){return false}
function staticAtlasNonnegativeInteger(value){return Number(value)}
let STATIC_ATLAS_INLINE=false;
const COUNTRIES=['Sweden']; const activeCountries=new Set(COUNTRIES);
const activeLayerKeys=new Set(['context']);
const layer={key:'context',applies_time_filter:true,semantic_role:'context'};
const ALL_LAYERS=[layer];
const context={asset_key:'context',domain:'nodes',layer_key:'context',record_count:1,untimed_record_count:1,contextual_chronology_record_count:1,chronology_absent_record_count:0,refused_chronology_record_count:0,time_min_bp:null,time_max_bp:null};
const mixed={...context,asset_key:'mixed',record_count:2,time_min_bp:0,time_max_bp:100};
const STATIC_ATLAS_BOOTSTRAP={assets:[context],sequence_context_nodes:{asset_keys:['context','mixed']}};
function featureTimeAdmission(feature){return {status:feature.status}}
function isSequenceCoverageContext(feature){return feature.sequence===true}
"""
        + time_helper
        + count_helper
        + """
const allContext=staticAtlasTimeNeeded(context,layer), mixedContext=staticAtlasTimeNeeded(mixed,layer);
const staticCount=genericUntimedExclusion();
STATIC_ATLAS_INLINE=true;
layer.features=[{status:'contextual',sequence:true},{status:'contextual'},{status:'absent'}];
const inlineCount=genericUntimedExclusion();
console.log(JSON.stringify({allContext,mixedContext,staticCount,inlineCount}));
"""
    )
    assert observed["allContext"] is True
    assert observed["mixedContext"] is True
    assert observed["staticCount"]["status"] == "unavailable"
    assert observed["inlineCount"]["count"] == 2
    assert observed["inlineCount"]["contextual_count"] == 1


def test_verified_contextual_node_loads_and_exclusion_count_is_unavailable() -> None:
    time_helper = template_block(
        "function staticAtlasTimeNeeded", "function staticAtlasSignalNeeded"
    )
    count_helper = template_block(
        "function genericUntimedExclusion", "function sourceChronologyUntimedExclusion"
    )
    actual = run_node_json(
        """
const TIME_HAS_DATA=true; const timeStartBp=7000;
function timeWindowEndBp(){return 7100} function timeFilterUsesFullExtent(){return false}
function staticAtlasNonnegativeInteger(value){return Number(value)}
const STATIC_ATLAS_INLINE=false; const activeLayerKeys=new Set(['context']);
const ALL_LAYERS=[{key:'context',applies_time_filter:true,semantic_role:'context'}];
const legacy={asset_key:'old',domain:'nodes',layer_key:'context',record_count:2,untimed_record_count:1,chronology_absent_record_count:0,refused_chronology_record_count:0,contextual_chronology_record_count:1,time_min_bp:0,time_max_bp:6200};
const STATIC_ATLAS_BOOTSTRAP={assets:[legacy],sequence_context_nodes:{asset_keys:['old']}};
"""
        + time_helper
        + count_helper
        + """
console.log(JSON.stringify({load:staticAtlasTimeNeeded(legacy,ALL_LAYERS[0]),exclusion:genericUntimedExclusion()}));
"""
    )
    assert actual["load"] is True
    assert actual["exclusion"]["status"] == "unavailable"


def test_out_of_window_generic_nodes_do_not_exhaust_interaction_budget() -> None:
    from importlib.resources import files

    factory = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/index-transport.js")
        .read_text()
    )
    helper = template_block(
        "function staticAtlasTimeNeeded", "function staticAtlasSignalNeeded"
    )
    result = run_node_json(
        factory
        + """
const TIME_HAS_DATA=true, timeStartBp=7000;
function timeWindowEndBp(){return 7100} function timeFilterUsesFullExtent(){return false}
function staticAtlasNonnegativeInteger(v){return Number(v)}
const layer={key:'generic',applies_time_filter:true,semantic_role:'context'};
const rows=Array.from({length:129},(_,i)=>({asset_key:'nodes:'+i,domain:'nodes',record_count:1,untimed_record_count:0,contextual_chronology_record_count:0,time_min_bp:0,time_max_bp:100,byte_count:1}));
const STATIC_ATLAS_BOOTSTRAP={sequence_context_nodes:{asset_keys:[]}};
const bootstrap={assets:rows,compatibility:{},budgets:{interaction_max_requests:128,interaction_max_bytes:100000}};
"""
        + helper
        + """
const planner=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap,failure:msg=>{throw Error(msg)},nonnegativeInteger:staticAtlasNonnegativeInteger});
const result=planner.planNodeAssets({endpointKeys:new Set(),nodeNeeded:row=>staticAtlasTimeNeeded(row,layer),viewportNeeded:()=>true,layerForRow:()=>layer,isLoaded:()=>false,indexes:()=>[],overhead:{request_count:0,byte_count:0},sourceSelection:()=>null});
console.log(JSON.stringify(result.length));
"""
    )
    assert result == 0


def test_planner_loads_sequence_context_without_loading_ordinary_context() -> None:
    from importlib.resources import files

    factory = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/index-transport.js")
        .read_text()
    )
    helper = template_block(
        "function staticAtlasTimeNeeded", "function staticAtlasSignalNeeded"
    )
    result = run_node_json(
        factory
        + """
const TIME_HAS_DATA=true,timeStartBp=7000;
function timeWindowEndBp(){return 7100} function timeFilterUsesFullExtent(){return false}
function staticAtlasNonnegativeInteger(v){return Number(v)}
const layer={key:'context',applies_time_filter:true,semantic_role:'context'};
const rows=Array.from({length:129},(_,i)=>({asset_key:'nodes:'+i,domain:'nodes',record_count:1,untimed_record_count:1,contextual_chronology_record_count:1,time_min_bp:null,time_max_bp:null,byte_count:1}));
rows.push({...rows[0],asset_key:'nodes:sequence'});
const STATIC_ATLAS_BOOTSTRAP={assets:rows,sequence_context_nodes:{schema_version:'atlas-sequence-context-nodes.v1',asset_keys:['nodes:sequence']},compatibility:{},budgets:{interaction_max_requests:128,interaction_max_bytes:100000}};
"""
        + helper
        + """
const planner=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap:STATIC_ATLAS_BOOTSTRAP,failure:msg=>{throw Error(msg)},nonnegativeInteger:staticAtlasNonnegativeInteger});
const result=planner.planNodeAssets({endpointKeys:new Set(),nodeNeeded:row=>staticAtlasTimeNeeded(row,layer),viewportNeeded:()=>true,layerForRow:()=>layer,isLoaded:()=>false,indexes:()=>[],overhead:{request_count:0,byte_count:0},sourceSelection:()=>null});
console.log(JSON.stringify(result.map(row=>row.asset_key)));
"""
    )
    assert result == ["nodes:sequence"]


def test_sequence_node_inventory_rejects_missing_and_foreign_keys() -> None:
    helper = template_block(
        "function validateSequenceContextNodes", "function validateStaticAtlasBootstrap"
    )
    actual = run_node_json(
        """
function staticAtlasFailure(message){throw Error(message)}
"""
        + helper
        + """
const base={assets:[{domain:'nodes',asset_key:'nodes:1'}]};
const values=[undefined,{schema_version:'atlas-sequence-context-nodes.v1',asset_keys:['nodes:1']},{schema_version:'atlas-sequence-context-nodes.v1',asset_keys:['nodes:foreign']},{schema_version:'atlas-sequence-context-nodes.v1',asset_keys:['nodes:1','nodes:1']}];
console.log(JSON.stringify(values.map(value=>{try{validateSequenceContextNodes({...base,sequence_context_nodes:value});return true}catch(e){return false}})));
"""
    )
    assert actual == [False, True, False, False]
