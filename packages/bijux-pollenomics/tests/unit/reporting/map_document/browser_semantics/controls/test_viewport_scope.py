"""Viewport-selected assets stay separate from prior cached chunks."""

from importlib.resources import files

from ..support import run_node_json, template_block


def test_search_discloses_total_without_expanding_display_cap() -> None:
    search = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/search-index.js")
        .read_text()
    )
    observed = run_node_json(
        search
        + r"""
const rows=Array.from({length:29},(_,i)=>({entry:{id:i},order:i,text:'sverige'}));
const keys=rows.map((_,i)=>`d:${i}`);
const state={published:{postings:new Map([['p:007300760065',new Set(keys)]])},
  visible:new Map(keys.map((key,i)=>[key,rows[i]])),fallback:[]};
const indexed=atlasLookupSearchSummary(state,'sve');
const legacy=atlasLookupSearch(state,'sve');
const STATIC_ATLAS_INLINE=true;
let visiblePointEntries=[];
function featureTimeLabel(){return ''}
const entries=rows.map(row=>({layer:{label:''},feature:{title:'Sverige',id:row.entry.id}}));
const inline=publishedSearchSummary('sve',entries);
const empty=publishedSearchSummary('absent',entries);
console.log(JSON.stringify({indexedTotal:indexed.total,indexedIds:indexed.matches.map(x=>x.id),
  legacyIds:legacy.map(x=>x.id),inlineTotal:inline.total,inlineIds:inline.matches.map(x=>x.feature.id),
  emptyTotal:empty.total,emptyDisplayed:empty.matches.length}));
"""
    )
    assert observed == {
        "indexedTotal": 29,
        "indexedIds": list(range(12)),
        "legacyIds": list(range(12)),
        "inlineTotal": 29,
        "inlineIds": list(range(12)),
        "emptyTotal": 0,
        "emptyDisplayed": 0,
    }


def test_actual_planner_hydration_and_search_ignore_inactive_cached_chunks() -> None:
    factory = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/index-transport.js")
        .read_text()
    )
    search = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/search-index.js")
        .read_text()
    )
    observed = run_node_json(
        factory
        + search
        + template_block("function hydrateStaticAtlasLayers", "const SCOPE_KEY")
        + template_block(
            "function pointFeatureVisible", "function polygonFeatureVisible"
        )
        + template_block("function activeBounds", "function updateStats")
        + template_block(
            "function viewportSearchEntries", "function buildSearchResults"
        )
        + r"""
const assets=[{asset_key:'A',domain:'nodes',byte_count:10},{asset_key:'B',domain:'nodes',byte_count:10}];
const bootstrap={assets,compatibility:{},budgets:{interaction_max_requests:10,interaction_max_bytes:1000}};
const controller=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap,failure:m=>{throw Error(m)},nonnegativeInteger:x=>x});
const meta={key:'points',label:'P',applies_country_filter:false,applies_time_filter:false,scientific_selection_enabled:false};
const A={asset_key:'A',layer_kind:'point',layer_index:0,feature_indexes:[0],features:[{record_id:'A',title:'one',latitude:1,longitude:1}]};
const B={asset_key:'B',layer_kind:'point',layer_index:0,feature_indexes:[1],features:[{record_id:'B',title:'two',latitude:9,longitude:9}]};
let STATIC_ATLAS_CHUNKS={nodes:[],provenance:{layers:[{layer_kind:'point',layer_index:0,feature_count:2,layer:meta}]}};
const staticAtlasSearchFeatureKeys=new WeakMap(),activeLayerKeys=new Set(['points']);
let staticAtlasSelectedNodeKeys=new Set(),visiblePointEntries=[],renderedFittablePolygonLayers=[];
function featureCoordinatePair(f){return {latitude:f.latitude,longitude:f.longitude}}
function pointFeatureInTimeWindow(){return true}function sourceChronologyFeatureMatches(){return true}
function featureMatchesAnimalFilters(){return true}function featureMatchesScientificSelection(){return true}
function isRetainedNeighborContext(){return false}function featureTimeLabel(){return ''}
const L={latLngBounds(value){return value}};
const map={_loaded:true,getBounds(){return {contains([lat]){return lat>5}}}};
function outcome(cached,viewport,endpoint=[],allowed=['A','B']){
  const loaded=new Set(cached.map(x=>x.asset_key));
  const options={endpointKeys:new Set(endpoint),nodeNeeded:r=>allowed.includes(r.asset_key),viewportNeeded:r=>r.asset_key===viewport,
    layerForRow:()=>meta,isLoaded:key=>loaded.has(key),indexes:()=>[],overhead:{request_count:0,byte_count:0},sourceSelection:()=>null};
  staticAtlasSelectedNodeKeys=new Set(controller.activeNodeAssets(options).map(r=>r.asset_key));
  const missing=controller.planNodeAssets(options).map(r=>r.asset_key);
  STATIC_ATLAS_CHUNKS.nodes=cached;
  const layer=hydrateStaticAtlasLayers('point')[0];
  visiblePointEntries=layer.features.filter(f=>pointFeatureVisible(layer,f)).map(feature=>({layer,feature,neighborContext:false}));
  const state=atlasPrepareVisibleSearch({docs:new Map(),postings:new Map()},viewportSearchEntries(),()=>undefined,featureTimeLabel);
  return {selected:[...staticAtlasSelectedNodeKeys],missing,ids:visiblePointEntries.map(x=>x.feature.record_id),search:atlasLookupSearch(state,'one').map(x=>x.feature.record_id),fit:activeBounds()};
}
console.log(JSON.stringify({cold:outcome([B],'B'),warm:outcome([A,B],'B'),again:outcome([B,A],'B'),
 edge:outcome([A,B],'B',['A']),missing:outcome([A],'B'),filtered:outcome([A,B],'B',[],['A'])}));
"""
    )
    expected = {
        "selected": ["B"],
        "missing": [],
        "ids": ["B"],
        "search": [],
        "fit": [[9, 9]],
    }
    assert observed["cold"] == observed["warm"] == observed["again"] == expected
    assert observed["edge"]["selected"] == ["A", "B"]
    assert observed["edge"]["search"] == []
    assert observed["missing"]["missing"] == ["B"]
    assert observed["filtered"]["selected"] == []


def test_edge_focus_survives_viewport_loss_but_clears_when_ineligible() -> None:
    """Keep an eligible relation's identity while its endpoints are unloaded."""
    edge = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/edge-display.js")
        .read_text()
    )
    edge = edge[
        edge.index("function availableEdgeFocus(") : edge.index(
            "function edgeFocusSelection("
        )
    ]
    factory = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/index-transport.js")
        .read_text()
    )
    observed = run_node_json(
        factory
        + edge
        + template_block(
            "function visibleGovernedEdges()", "function isRetainedNeighborContext"
        )
        + template_block(
            "function renderFocusCard()", "async function focusPointAtVisibleIndex"
        )
        + r"""
const item={edge_id:'e',source_record_id:'a',target_record_id:'b'};
const GOVERNED_EDGE_RECORDS=[item],activeRelationEventDefinition={},activeRelationFilters={},activeCountries=new Set(['Sweden']),activeCountryPair='all',crossBorderOnly=false,activeScientificSignalIds=new Set(),activeLayerKeys=new Set(['edges']);
let eligible=true,STATIC_ATLAS_INLINE=false,staticAtlasSelectedNodeKeys;
const STATIC_ATLAS_CHUNKS={edges:{endpoint_node_geometry:{a:[{asset_key:'A'}],b:[{asset_key:'B'},{asset_key:'C'}]}}};
const STATIC_ATLAS_BOOTSTRAP={compatibility:{source_facet_routing_schema:'atlas-source-facet-routing.v1'},assets:['A','B','C'].map(asset_key=>({domain:'nodes',asset_key,layer_key:'chronology',layer_kind:'point'}))};
let excluded=new Set(['C']);function staticAtlasNodeSelectionNeeded(row){return !excluded.has(row.asset_key)}function staticAtlasViewportNeeded(row){return row.asset_key==='A'}
const sourceLayer={key:'chronology',semantic_role:'source_chronology_context',node_level:'source_ecological_code',facet_metadata:{source_ecological_codes:[{value:'x',node_count:1},{value:'y',node_count:1}]},static_source_facets:{schema_version:'atlas-source-facet-routing.v1',node_level:'source_ecological_code',facets:{x:{asset_keys:['A'],record_count:1},y:{asset_keys:['B'],record_count:1}}}};
const planner=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap:STATIC_ATLAS_BOOTSTRAP,failure:m=>{throw Error(m)},nonnegativeInteger:x=>x});
function selected(endpoints){return new Set(planner.activeNodeAssets({endpointKeys:new Set(endpoints),nodeNeeded:staticAtlasNodeSelectionNeeded,viewportNeeded:staticAtlasViewportNeeded,layerForRow:()=>sourceLayer,sourceSelection:()=>({code:'x'})}).map(row=>row.asset_key))}
staticAtlasSelectedNodeKeys=selected(['B']);
function relationEventDefinitionSelection(rows){return {selected:rows}}function relationFilterSelection(rows){return {selected:eligible?rows:[]}}function atlasEdgeVisible(){return true}
let visiblePointEntries=[{feature:{record_id:'a'}},{feature:{record_id:'b'}}],focusState={kind:'edge',edgeId:'e',layerKey:'edges',title:'edge',subtitle:'x',meta:[]},pendingEdgeFocus={edgeId:'e'},activeFocusTab='relation';
const edgeFocusLoadState={request:0},focusCard={contains:()=>false},focusTitle={},focusSubtitle={},focusMeta={},focusSourceLink={},focusPreviousButton={},focusNextButton={},focusCopyLinkButton={},focusExportButton={},focusTabs={},focusDetail={},document={activeElement:null};
function visiblePointEntryForFocus(){return null}function highlightPointEntry(){}function renderFocusDetail(){}function restoreFocusFromCard(){}
renderFocusCard();const before={edge:focusState?.edgeId??null,hidden:focusCard.hidden};
staticAtlasSelectedNodeKeys=selected([]);visiblePointEntries=[{feature:{record_id:'a'}}];renderFocusCard();const away={edge:focusState?.edgeId??null,hidden:focusCard.hidden,copyDisabled:focusCopyLinkButton.disabled};
staticAtlasSelectedNodeKeys=selected(['B']);visiblePointEntries=[{feature:{record_id:'a'}},{feature:{record_id:'b'}}];renderFocusCard();const back={edge:focusState?.edgeId??null,hidden:focusCard.hidden,tab:activeFocusTab};
staticAtlasSelectedNodeKeys=selected([]);visiblePointEntries=[];renderFocusCard();const mixed={edge:focusState?.edgeId??null,hidden:focusCard.hidden};
focusState={kind:'edge',edgeId:'e',layerKey:'edges',title:'edge',subtitle:'x',meta:[]};pendingEdgeFocus={edgeId:'e'};visiblePointEntries=[{feature:{record_id:'a'}}];excluded.add('B');renderFocusCard();const nodeFiltered={edge:focusState?.edgeId??null,hidden:focusCard.hidden};
focusState={kind:'edge',edgeId:'e',layerKey:'edges',title:'edge',subtitle:'x',meta:[]};pendingEdgeFocus={edgeId:'e'};eligible=false;renderFocusCard();const filtered={edge:focusState?.edgeId??null,pending:pendingEdgeFocus,hidden:focusCard.hidden};
focusState={kind:'edge',edgeId:'e',layerKey:'edges',title:'edge',subtitle:'x',meta:[]};pendingEdgeFocus={edgeId:'e'};eligible=true;STATIC_ATLAS_INLINE=true;STATIC_ATLAS_CHUNKS.edges=null;visiblePointEntries=[];renderFocusCard();const inline={edge:focusState?.edgeId??null,hidden:focusCard.hidden};
console.log(JSON.stringify({before,away,back,mixed,nodeFiltered,filtered,inline}));
"""
    )
    assert observed["before"] == {"edge": "e", "hidden": False}
    assert observed["away"] == {"edge": "e", "hidden": True, "copyDisabled": True}
    assert observed["back"] == {"edge": "e", "hidden": False, "tab": "relation"}
    assert observed["mixed"] == {"edge": None, "hidden": True}
    assert observed["nodeFiltered"] == {"edge": None, "hidden": True}
    assert observed["filtered"] == {"edge": None, "pending": None, "hidden": True}
    assert observed["inline"] == {"edge": None, "hidden": True}


def test_edge_endpoint_override_can_bypass_source_facet_route() -> None:
    factory = (
        files("bijux_pollenomics.reporting.map_document")
        .joinpath("assets/index-transport.js")
        .read_text()
    )
    observed = run_node_json(
        factory
        + r"""
const rows=['A','B'].map(asset_key=>({domain:'nodes',asset_key,layer_key:'chronology',layer_kind:'point'}));
const bootstrap={assets:rows,compatibility:{source_facet_routing_schema:'atlas-source-facet-routing.v1'}};
const layer={key:'chronology',semantic_role:'source_chronology_context',node_level:'source_ecological_code',
 facet_metadata:{source_ecological_codes:[{value:'x',node_count:1},{value:'y',node_count:1}]},
 static_source_facets:{schema_version:'atlas-source-facet-routing.v1',node_level:'source_ecological_code',facets:{x:{asset_keys:['A'],record_count:1},y:{asset_keys:['B'],record_count:1}}}};
const controller=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap,failure:m=>{throw Error(m)},nonnegativeInteger:x=>x});
const options={endpointKeys:new Set(),nodeNeeded:()=>true,viewportNeeded:()=>true,layerForRow:()=>layer,sourceSelection:()=>({code:'x'})};
const selected=controller.activeNodeAssets(options).map(row=>row.asset_key);
options.endpointKeys=new Set(['B']);const override=controller.activeNodeAssets(options).map(row=>row.asset_key);
console.log(JSON.stringify({selected,override}));
"""
    )
    assert observed == {"selected": ["A"], "override": ["A", "B"]}


def test_superseded_loads_cannot_rehydrate_inactive_cached_chunks() -> None:
    """Exercise real planning, cancellation and hydration across A→B→A."""
    assets = files("bijux_pollenomics.reporting.map_document").joinpath("assets")
    factory = assets.joinpath("index-transport.js").read_text()
    selection = (
        assets.joinpath("selection-loading.js")
        .read_text()
        .split("async function fetchStaticAtlasNodeAsset", 1)[0]
    )
    observed = run_node_json(
        factory
        + selection
        + template_block("function hydrateStaticAtlasLayers", "const SCOPE_KEY")
        + template_block(
            "function requiredStaticAtlasNodeAssets", "const countryColors"
        )
        + r"""
const assert=require('node:assert/strict');
const rows=['A','B'].map(asset_key=>({asset_key,domain:'nodes',layer_kind:'point',layer_key:'points',layer_index:0,byte_count:1}));
const STATIC_ATLAS_BOOTSTRAP={assets:rows,compatibility:{},budgets:{interaction_max_requests:10,interaction_max_bytes:100}};
const layer={key:'points'},POINT_LAYERS=[layer],POLYGON_LAYERS=[];
const STATIC_ATLAS_INLINE=false,STATIC_ATLAS_CHUNKS={nodes:[],edges:{schema_version:'atlas-edges-chunk.v1'},provenance:{layers:[{layer_kind:'point',layer_index:0,feature_count:2,layer}]}};
const staticAtlasSearchFeatureKeys=new WeakMap(),staticAtlasLoadedAssets=new Set(),staticAtlasInFlightAssets=new Map();let staticAtlasSelectedNodeKeys=new Set(),viewport='A';
const staticAtlasIndexTransport=globalThis.BijuxPollenomicsIndexTransport.create({bootstrap:STATIC_ATLAS_BOOTSTRAP,failure:m=>{throw Error(m)},nonnegativeInteger:x=>x});
function staticAtlasIndexOverhead(){return {request_count:0,byte_count:0}}function staticAtlasIndexRows(){return []}function staticAtlasLayerForRow(){return layer}
function staticAtlasNodeSelectionNeeded(){return true}function staticAtlasViewportNeeded(row){return row.asset_key===viewport}function validateLoadedStaticAtlasEdgeAssets(){}
function validateStaticAtlasEdgeAssets(){}function visibleGovernedEdges(){return []}function featureCoordinatePair(){}function atlasEdgeIntersectsViewport(){}
const map={},activeSourceChronologyCode='all',activeSourceChronologyTaxon='all',activeSourceChronologyPreset=null;function sourceChronologyPresetForSelection(){return null}
let requests=[];function loadStaticAtlasAsset(row){return new Promise(resolve=>requests.push({row,resolve}))}
function finish(request){const name=request.row.asset_key;STATIC_ATLAS_CHUNKS.nodes.push({asset_key:name,layer_kind:'point',layer_index:0,feature_indexes:[name==='A'?0:1],features:[{record_id:name}]});staticAtlasLoadedAssets.add(name);request.resolve()}
(async()=>{
 const old=ensureStaticAtlasSelectionLoaded().catch(error=>error.name);viewport='B';const middle=ensureStaticAtlasSelectionLoaded().catch(error=>error.name);viewport='A';const current=ensureStaticAtlasSelectionLoaded();
 assert.equal(await old,'AbortError');assert.equal(await middle,'AbortError');
 finish(requests[1]);finish(requests[2]);await current;
 const afterA={selected:[...staticAtlasSelectedNodeKeys],visible:layer.features.map(feature=>feature.record_id)};
 viewport='B';await ensureStaticAtlasSelectionLoaded();const afterB={selected:[...staticAtlasSelectedNodeKeys],visible:layer.features.map(feature=>feature.record_id)};
 console.log(JSON.stringify({afterA,afterB,requests:requests.map(request=>request.row.asset_key)}));
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    )
    assert observed == {
        "afterA": {"selected": ["A"], "visible": ["A"]},
        "afterB": {"selected": ["B"], "visible": ["B"]},
        "requests": ["A", "B", "A"],
    }
