"""Published substring postings feed the real search renderer without changing matches."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets.asset_inventory import (
    normalize_asset_inventory,
)
from bijux_pollenomics.reporting.map_document.static_assets.index_bundles import (
    build_index_bundle,
    decode_index_bundle,
)
from bijux_pollenomics.reporting.map_document.static_assets.indexes import build_indexes
from bijux_pollenomics.reporting.map_document.static_assets.search import (
    SEARCH_ABI,
    SEARCH_KIND,
    validate_search_index,
    validate_search_membership,
)
from bijux_pollenomics.reporting.map_document.static_assets.serialization import (
    decode_chunk_script,
)
from bijux_pollenomics.reporting.map_document.template import MAP_DOCUMENT_TEMPLATE

from ..support import index_transport_helpers, run_node_json, template_block
from .search_index.native_inputs import layers


def test_utf16_gram_encoding_preserves_exact_reference_order() -> None:
    texts = [
        "",
        "a",
        "ab",
        "abc",
        "Åa",
        "💠",
        "\ud83d",
        "\udc00",
        "a\u0308",
        ".(a)",
        "𐐀a",
        "a💠Å" * 2048,
    ]
    sizes = [[1, 2, 3], [1], [2], [3], [3, 1, 2], [1, 1, 2], [0]]
    expected = []
    for text in texts:
        encoded = text.encode("utf-16-be", errors="surrogatepass").hex()
        expected.append(
            [
                list(
                    dict.fromkeys(
                        encoded[offset : offset + size * 4]
                        for size in widths
                        for offset in range(0, len(encoded) - size * 4 + 1, 4)
                    )
                )
                for widths in sizes
            ]
        )
    helper = template_block(
        "const ATLAS_SEARCH_CODE_UNITS", "function atlasRememberRestoredSearch"
    )
    observed = run_node_json(
        helper
        + "const data="
        + json.dumps({"texts": texts, "sizes": sizes, "expected": expected})
        + ";"
        + r"""
function reference(text,sizes){
 const units=Array.from({length:text.length},(_,i)=>text.charCodeAt(i).toString(16).padStart(4,'0'));
 const grams=new Set();
 for(const size of sizes)for(let i=0;i+size<=units.length;i++)grams.add(units.slice(i,i+size).join(''));
 return [...grams];
}
console.log(JSON.stringify(Object.isFrozen(ATLAS_SEARCH_CODE_UNITS)&&data.texts.every((text,i)=>data.sizes.every((widths,j)=>{
 const actual=JSON.stringify([...atlasSearchGrams(text,widths)]);
 return actual===JSON.stringify(reference(text,widths))&&actual===JSON.stringify(data.expected[i][j]);
}))));
"""
    )
    assert observed is True


def logical() -> dict[str, Any]:
    return {
        **build_indexes(layers()),
        "detail_record_asset_keys": {},
        "scope_slug": "nordic",
        "version": "controlled-search",
        "build_id": "atlas-" + "a" * 64,
    }


def test_real_writer_codec_and_search_renderer_preserve_visible_substrings(
    tmp_path: Path,
) -> None:
    points = layers()
    capture_root = next(
        parent / "data/source-custody/adna/animal-current-exports"
        for parent in Path(__file__).resolve().parents
        if (parent / "data/source-custody/adna/animal-current-exports").is_dir()
    )
    digest = "b3f7332258ca796bbea68f66cb99e5ceaa22dd029b10ad8f4491c698e41eed67"
    captured = (capture_root / "payloads" / digest).read_bytes()
    assert sha256(captured).hexdigest() == digest
    sample_id = "bos_taurus:sample:prjeb75467:samea115574419"
    (hjorring,) = [
        feature["properties"]
        for feature in json.loads(captured)["features"]
        if feature["properties"].get("genetic_id") == sample_id
    ]
    assert hjorring["locality"] == "Hjørring, Tofte Bæk"
    points[0]["features"][0]["sample_record_ids"] = [sample_id, "sample:other"]
    points[0]["features"][0]["sample_ids"] = [sample_id]
    points[1]["features"][1]["sample_record_ids"] = [sample_id, None, ""]
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="controlled-search",
        point_layers=points,
        polygon_layers=[],
    )
    payloads: dict[str, dict[str, object]] = {}
    for raw_row, path in zip(
        normalize_asset_inventory(assets.manifest["assets"]),
        assets.asset_paths,
        strict=True,
    ):
        row = cast(dict[str, Any], raw_row)
        payloads[row["asset_key"]] = decode_chunk_script(
            path.read_bytes(),
            expected_asset_key=row["asset_key"],
            expected_payload_sha256=row["payload_sha256"],
            expected_payload_encoding=row["payload_encoding"],
            expected_decoded_byte_count=row.get("decoded_byte_count"),
        )
    bundle = next(
        value
        for value in payloads.values()
        if str(value["schema_version"]).startswith("atlas-static-indexes.")
    )
    decoded = decode_index_bundle(bundle)
    validate_search_membership(payloads, decoded, None)
    for mutation in (
        "missing",
        "duplicate",
        "out_of_range",
        "foreign_layer",
        "wrong_text",
        "foreign_record",
    ):
        changed = deepcopy(decoded)
        search = changed[SEARCH_KIND]
        assert isinstance(search, dict)
        doc = search["d:0:0"]
        assert isinstance(doc, dict)
        if mutation == "missing":
            del search["d:0:0"]
        elif mutation == "duplicate":
            search["d:0:999"] = dict(doc)
        elif mutation == "out_of_range":
            doc["feature_index"] = 999
        elif mutation == "foreign_layer":
            doc["layer_key"] = "foreign"
        elif mutation == "wrong_text":
            doc["text"] = "wrong source text"
        else:
            doc["record_id"] = "foreign-record"
        with pytest.raises(ValueError, match="actual published representations"):
            validate_search_membership(payloads, changed, None)
    helper = template_block(
        "// Published UTF-16 postings", "function buildSearchResults"
    )
    start = MAP_DOCUMENT_TEMPLATE.index("function buildSearchResults")
    decoder = template_block(
        "function staticAtlasFailure", "function normalizeStaticAtlasBootstrap"
    )
    decoder += template_block(
        "async function staticAtlasSha256", "function validateStaticAtlasPayload"
    )
    selection = template_block(
        "function staticAtlasLayerForRow", "function refreshStaticAtlasLayers"
    )
    renderer = MAP_DOCUMENT_TEMPLATE[
        start : MAP_DOCUMENT_TEMPLATE.index("async function renderMapState", start)
    ]
    # Search is adjacent to renderMapState; no replacement implementation is used.
    js = (
        "const data="
        + json.dumps(
            {
                "points": points,
                "index": decoded,
                "bundle": bundle,
                "indexRow": next(
                    row
                    for row in normalize_asset_inventory(assets.manifest["assets"])
                    if row["domain"] == "indexes"
                ),
                "edges": next(
                    value
                    for value in payloads.values()
                    if str(value["schema_version"]).startswith("atlas-edges-chunk.")
                ),
                "bootstrap": assets.manifest,
                "assetRows": normalize_asset_inventory(assets.manifest["assets"]),
            }
        )
        + ";\n"
        + r"""
const assert=require('node:assert/strict');
function staticAtlasFailure(message){throw new Error(message)}
let STATIC_ATLAS_INLINE=false; const STATIC_ATLAS_BOOTSTRAP=data.bootstrap;
const STATIC_ATLAS_CHUNKS={indexes:data.index,edges:data.edges,provenance:{scope_slug:data.index.scope_slug,version:data.index.version,build_id:data.index.build_id,layers:data.points.map((layer,layer_index)=>({layer_kind:'point',layer_index,layer,feature_count:layer.features.length}))}};
function visibleGovernedEdges(){return STATIC_ATLAS_CHUNKS.edges.records;}
const staticAtlasSearchFeatureKeys=new WeakMap(),staticAtlasLoadedAssets=new Set(),ALL_LAYERS=data.points,activeLayerKeys=new Set();
let visiblePointEntries=data.points.flatMap((layer,i)=>layer.features.map((feature,j)=>{staticAtlasSearchFeatureKeys.set(feature,`d:${i}:${j}`);return {layer,feature,neighborContext:j===1}}));
let buttons=[],focused=-1,matchedIdentifiers=[];const searchInput={value:''},searchClearButton={},searchCount={dataset:{}},searchResults={hidden:true,innerHTML:'',querySelectorAll(){buttons=[];return Array.from({length:(this.innerHTML.match(/data-search-index=/g)||[]).length},()=>({addEventListener(event,fn){buttons.push(fn)}}))}};
function featureTimeLabel(feature){return feature.time_label||''}
function featureTimeDescriptor(feature){return {label:'Chronology context',value:featureTimeLabel(feature)}}
function escapeHtml(value){return String(value)}
function featureCoordinatePair(feature){return feature}
function focusPointAtVisibleIndex(index, identifiers){focused=index;matchedIdentifiers=identifiers};function setSearchOpen(){};
const map={_loaded:true,getBounds(){return {contains(){return true}}},flyTo(){},getZoom(){return 5}},window={setTimeout(){}},reducedMotionQuery={matches:false};
const mapElement={busy:'false',getAttribute(){return this.busy}},emptyState={dataset:{reason:'not_empty'}};
const document={getElementById(){return mapElement}};
"""
        + decoder
        + index_transport_helpers(common=False, include_search=False)
        + selection
        + template_block(
            "function atlasEdgeIntersectsViewport", "function renderEdgeLayers"
        )
        + helper
        + renderer
        + r"""
(async()=>{
STATIC_ATLAS_CHUNKS.indexes=await staticAtlasMergeIndexShards(data.indexRow,data.bundle);
assert.deepEqual({...STATIC_ATLAS_CHUNKS.indexes.text_search_index},data.index.text_search_index);
function oracle(q){return visiblePointEntries.filter(({layer,feature})=>`${feature.title||''} ${feature.subtitle||''} ${feature.country||''} ${layer.label||''} ${featureTimeLabel(feature)}`.toLowerCase().includes(q)).slice(0,12)}
const originalAssets=STATIC_ATLAS_BOOTSTRAP.assets;STATIC_ATLAS_BOOTSTRAP.assets=data.assetRows;
assert.deepEqual(requiredStaticAtlasNodeAssets().map(row=>row.asset_key),[data.indexRow.asset_key]);
staticAtlasLoadedAssets.add(data.indexRow.asset_key);assert.equal(requiredStaticAtlasNodeAssets().length,0);staticAtlasLoadedAssets.clear();
STATIC_ATLAS_BOOTSTRAP.assets=data.assetRows.filter(row=>row.domain!=='indexes');assert.throws(()=>requiredStaticAtlasNodeAssets(),/missing|duplicated/);
STATIC_ATLAS_BOOTSTRAP.assets=[...data.assetRows,data.indexRow];assert.throws(()=>requiredStaticAtlasNodeAssets(),/missing|duplicated/);
STATIC_ATLAS_BOOTSTRAP.assets=data.assetRows;const budget=STATIC_ATLAS_BOOTSTRAP.budgets.interaction_max_bytes;STATIC_ATLAS_BOOTSTRAP.budgets.interaction_max_bytes=0;assert.throws(()=>requiredStaticAtlasNodeAssets(),/interaction budget/);STATIC_ATLAS_BOOTSTRAP.budgets.interaction_max_bytes=budget;
STATIC_ATLAS_BOOTSTRAP.assets=originalAssets;
const initialEntries=visiblePointEntries;visiblePointEntries=[];searchInput.value='a';
mapElement.busy='true';emptyState.dataset.reason='loading';buildSearchResults();
assert.match(searchCount.textContent,/pending/);assert.equal(searchResults.hidden,true);assert.equal(searchResults.innerHTML,'');
mapElement.busy='false';emptyState.dataset.reason='loading_unavailable';buildSearchResults();
assert.match(searchCount.textContent,/unavailable/);assert.equal(searchResults.hidden,true);
visiblePointEntries=initialEntries;emptyState.dataset.reason='not_empty';preparePublishedSearch();buildSearchResults();
assert.doesNotMatch(searchCount.textContent,/pending|unavailable/);
const originalBuild=STATIC_ATLAS_BOOTSTRAP.build_id;
STATIC_ATLAS_BOOTSTRAP.build_id='another-publication';
assert.throws(()=>preparePublishedSearch(),/publication/);assert.equal(atlasVisibleSearch,null);
buildSearchResults();assert.match(searchCount.textContent,/unavailable/);assert.equal(searchResults.hidden,true);
STATIC_ATLAS_BOOTSTRAP.build_id=originalBuild;
STATIC_ATLAS_CHUNKS.provenance.build_id='another-publication';
assert.throws(()=>preparePublishedSearch(),/selected publication/);
assert.equal(atlasVisibleSearch,null);
STATIC_ATLAS_CHUNKS.provenance.build_id=originalBuild;preparePublishedSearch();buildSearchResults();
assert.doesNotMatch(searchCount.textContent,/unavailable/);atlasVisibleSearch=null;
const restoredPublished=atlasPublishedSearch(STATIC_ATLAS_CHUNKS.indexes,STATIC_ATLAS_CHUNKS.provenance.layers);
for(const [key,posting] of restoredPublished.postings){assert.equal(posting instanceof Set,false);assert.equal(Object.isFrozen(posting),true);assert.deepEqual([...posting],data.index.text_search_index[key]);}
searchInput.value='a';buildSearchResults();
assert.ok(visiblePointEntries.filter(({layer,feature})=>`${feature.title||''} ${feature.subtitle||''} ${feature.country||''} ${layer.label||''} ${featureTimeLabel(feature)}`.toLowerCase().includes('a')).length>12);
assert.equal(buttons.length,12);assert.match(searchCount.textContent,/12 of 30 matching results displayed \(maximum 12\)/);
STATIC_ATLAS_INLINE=true;buildSearchResults();assert.equal(buttons.length,12);assert.match(searchCount.textContent,/12 of 30 matching results displayed \(maximum 12\)/);STATIC_ATLAS_INLINE=false;atlasVisibleSearch=null;
const retainedId='bos_taurus:sample:prjeb75467:samea115574419';
for(const inline of [false,true]){
  STATIC_ATLAS_INLINE=inline;
  for(const identifier of ['SAMEA115574419',retainedId]){
    searchInput.value=identifier;buildSearchResults();
    assert.deepEqual(publishedSearchResults(identifier.toLowerCase()),[visiblePointEntries[0],visiblePointEntries[16]]);
    assert.match(searchCount.textContent,/2 of 2 matching results displayed/);
    assert.match(searchResults.innerHTML,/Sample identifier: bos_taurus:sample:prjeb75467:samea115574419/);
    buttons[1]();assert.equal(focused,16);
    assert.deepEqual(matchedIdentifiers,[{label:'Sample identifier',value:retainedId}]);
  }
  searchInput.value='SAMEA115574418';buildSearchResults();assert.equal(buttons.length,0);
}
STATIC_ATLAS_INLINE=false;

const completeVisible=visiblePointEntries;visiblePointEntries=[];assert.deepEqual(publishedSearchCounts(),{focalCount:0,neighborCount:0});assert.deepEqual(publishedSearchResults('early'),[]);visiblePointEntries=completeVisible;
let cases=0;
for(const subset of [visiblePointEntries,visiblePointEntries.filter((_,i)=>i%2===1),[...visiblePointEntries].reverse(),[visiblePointEntries[29],visiblePointEntries[10]]]){
 visiblePointEntries=subset;preparePublishedSearch();assert.deepEqual(publishedSearchResults(''),[]);
 for(const raw of ['ÄLG','ä','💠','\ud83d','.(','source c14','SWEDEN','pollen layer','missing','x','a']){
  const query=raw.trim().toLowerCase();assert.deepEqual(publishedSearchResults(query),oracle(query));
  searchInput.value=raw;buildSearchResults();assert.equal(searchResults.hidden,false);if(buttons.length){buttons[0]();assert.equal(focused,visiblePointEntries.indexOf(oracle(query)[0]))}cases++;
 }
 searchInput.value='   ';buildSearchResults();assert.equal(searchResults.hidden,true);cases++;
}
assert.equal(Number(searchCount.dataset.normalizationFallbackCount),0);
let browserRefusals=0;
for(const mutation of ['missing','duplicate','range','layer','posting','shape']){
 const bad=JSON.parse(JSON.stringify(data.index)),rows=bad.text_search_index;
 if(mutation==='missing')delete rows['d:0:0'];
 else if(mutation==='duplicate')rows['d:0:999']={...rows['d:0:0']};
 else if(mutation==='range')rows['d:0:0'].feature_index=999;
 else if(mutation==='layer')rows['d:0:0'].layer_key='foreign';
 else if(mutation==='posting')rows[Object.keys(rows).find(key=>key.startsWith('p:'))]=['d:999:999'];
 else rows['d:0:0'].text=null;
 assert.throws(()=>atlasPublishedSearch(bad,STATIC_ATLAS_CHUNKS.provenance.layers),/search/);browserRefusals++;
}
for(const metadata of [null,[{...STATIC_ATLAS_CHUNKS.provenance.layers[0],feature_count:-1}], [...STATIC_ATLAS_CHUNKS.provenance.layers,STATIC_ATLAS_CHUNKS.provenance.layers[0]]])assert.throws(()=>atlasPublishedSearch(JSON.parse(JSON.stringify(data.index)),metadata),/search/);
STATIC_ATLAS_BOOTSTRAP.compatibility.search_index_abi='';assert.throws(()=>preparePublishedSearch(),/search ABI/);
delete STATIC_ATLAS_BOOTSTRAP.compatibility.search_index_abi;preparePublishedSearch();assert.deepEqual(publishedSearchResults('älg'),oracle('älg'));
STATIC_ATLAS_BOOTSTRAP.compatibility.search_index_abi='atlas-substring-postings.v1';preparePublishedSearch();
// A real coercion-format difference is kept explicit rather than losing a match.
const numeric={...data.points[0].features[0],title:1e-7};
const numericLayer={...data.points[0],features:[numeric]};
const fallbackDoc={...data.index.text_search_index['d:0:0'],text:'1e-07 source-native context sweden pollen layer åland source c14 (uncalibrated)'};
const published=atlasPublishedSearch(data.index,STATIC_ATLAS_CHUNKS.provenance.layers);
const changed={docs:new Map(published.docs),postings:published.postings};changed.docs.set('d:0:0',fallbackDoc);
const state=atlasPrepareVisibleSearch(changed,[{layer:numericLayer,feature:numeric}],()=> 'd:0:0',featureTimeLabel);
assert.equal(state.normalizationFallbackCount,1);assert.equal(atlasLookupSearch(state,'1e-7').length,1);
assert.throws(()=>atlasPrepareVisibleSearch(published,[{layer:data.points[0],feature:{...data.points[0].features[0],record_id:'foreign'}}],()=> 'd:0:0',featureTimeLabel),/representation differs/);
const runtime=atlasPrepareVisibleSearch(published,[{layer:numericLayer,feature:numeric}],()=>undefined,featureTimeLabel);assert.equal(runtime.runtimeRepresentationCount,1);assert.equal(atlasLookupSearch(runtime,'1e-7').length,1);
console.log(JSON.stringify({cases,first12:12,normalizationFallback:state.normalizationFallbackCount,browserRefusals}));
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    )
    observed = run_node_json(js)
    assert observed["cases"] == 48 and observed["normalizationFallback"] == 1
    assert observed["browserRefusals"] == 6
    assert (
        cast(dict[str, Any], assets.manifest["compatibility"])["search_index_abi"]
        == SEARCH_ABI
    )


def test_search_codec_keeps_legacy_and_postings_exact() -> None:
    incoming = logical()
    assert decode_index_bundle(build_index_bundle(incoming)) == incoming
    legacy = {
        key: value
        for key, value in incoming.items()
        if key not in {SEARCH_KIND, "search_index_abi"}
    }
    assert decode_index_bundle(build_index_bundle(legacy)) == legacy
    assert decode_index_bundle(legacy) == legacy
    assert all(key.isascii() for key in incoming[SEARCH_KIND] if key.startswith("p:"))


@pytest.mark.parametrize(
    "change",
    ["missing_posting", "duplicate_reference", "foreign_reference", "unknown_abi"],
)
def test_corrupt_declared_search_never_becomes_legacy(change: str) -> None:
    incoming = deepcopy(logical())
    postings = incoming[SEARCH_KIND]
    key = next(key for key in postings if key.startswith("p:"))
    if change == "missing_posting":
        del postings[key]
    elif change == "duplicate_reference":
        postings[key].append(postings[key][0])
    elif change == "foreign_reference":
        postings[key].append("d:999:999")
    else:
        incoming["search_index_abi"] = "unsupported"
    with pytest.raises(ValueError):
        decode_index_bundle(build_index_bundle(incoming))


def test_missing_or_changed_document_payload_refuses() -> None:
    index = logical()[SEARCH_KIND]
    cases: list[dict[str, Any]] = [{}, {"foreign": {}}, {**index, "p:0078": ["d:0:0"]}]
    for value in cases:
        if value == {}:
            validate_search_index(
                value
            )  # Empty corpus itself is legitimate; membership adjudicates size.
        else:
            with pytest.raises(ValueError):
                validate_search_index(value)


def test_owned_posting_views_keep_literal_membership_and_readonly_identity() -> None:
    helper = template_block(
        "// Published UTF-16 postings", "function buildSearchResults"
    )
    observed = run_node_json(
        "const data="
        + json.dumps(logical())
        + ";function staticAtlasFailure(message){throw Error(message)};"
        + helper
        + r"""
const assert=require('node:assert/strict');
const unregistered=JSON.parse(JSON.stringify(data));
const metadata=[0,1].map(layer_index=>({layer_kind:'point',layer_index,feature_count:15,layer:{key:`layer:${layer_index}`}}));
const fallback=atlasPublishedSearch(unregistered,metadata);
assert([...fallback.postings.values()].every(value=>value instanceof Set));
const rows=data.text_search_index,derived=Object.fromEntries(Object.entries(rows).filter(([key])=>key.startsWith('p:')));
atlasRememberRestoredSearch(data,derived);
const restored=atlasSearchIndexes.get(data).restored;
let checked=0;
for(const [key,view] of restored.postings){
 const values=rows[key],reference=new Set(values);
 assert.equal(view instanceof Set,false);assert(Object.isFrozen(view));
 assert.equal(view.size,reference.size);assert.deepEqual([...view],[...reference]);
 for(const value of [...values,'d:0:10','d:0:2','d:0:999','missing',''])assert.equal(view.has(value),reference.has(value));
 assert.equal(Reflect.set(view,'size',999),false);assert.equal(view.add,undefined);assert.equal(view.delete,undefined);assert.equal(view.clear,undefined);
 assert.equal(Reflect.set(rows,key,[]),false);assert.equal(Reflect.set(values,'0','foreign'),false);
 const hostile={toString(){throw Error('coercion')},valueOf(){throw Error('coercion')}};
 for(const value of [null,undefined,1,1n,Symbol('key'),hostile,new String(values[0])])assert.equal(view.has(value),false);
 checked++;
}
const literals=['','d:0:10','d:0:2','\ud800','\udc00','💠'].sort();
for(const values of [literals,[]]){
 const owned={'p:literal':values},index={text_search_index:owned};atlasRememberRestoredSearch(index,owned);
 const view=atlasSearchIndexes.get(index).restored.postings.get('p:literal');
 assert.equal(view instanceof Set,false);assert.equal(view.size,values.length);assert.deepEqual([...view],values);
 for(const value of [...literals,'d:0:1','d:0:20','\ud801'])assert.equal(view.has(value),new Set(values).has(value));
}
assert(literals.indexOf('d:0:10')<literals.indexOf('d:0:2'));
console.log(JSON.stringify({checked,readonly:true,literalOrder:true,empty:true}));
"""
    )
    assert observed["checked"] > 0
    assert observed["readonly"] and observed["literalOrder"] and observed["empty"]


def test_ineligible_postings_retain_native_set_snapshot_semantics() -> None:
    helper = template_block(
        "// Published UTF-16 postings", "function buildSearchResults"
    )
    observed = run_node_json(
        "function staticAtlasFailure(message){throw Error(message)};"
        + helper
        + r"""
const assert=require('node:assert/strict');
let checked=0;
function snapshot(values,mutate=()=>{},foreign=false,setSnapshot=true){
 const rows={'p:test':foreign?['owned']:values},index={text_search_index:rows};
 const expected=[...new Set(values)];atlasRememberRestoredSearch(index,{'p:test':values});
 const view=atlasSearchIndexes.get(index).restored.postings.get('p:test');
 assert.equal(view instanceof Set,setSnapshot);assert.deepEqual([...view],expected);mutate();assert.deepEqual([...view],expected);checked++;
}
snapshot(['d:0:0','d:0:0']);snapshot(['d:0:2','d:0:10']);snapshot(['d:0:0',1]);
snapshot(Object.freeze(new Array(2)));
let accessor='before',accessorReads=0;const accessorArray=[];Object.defineProperty(accessorArray,'0',{get(){accessorReads++;return accessor},enumerable:true,configurable:true});accessorArray.length=1;
snapshot(accessorArray,()=>{accessor='after'},false,false);assert.equal(accessorReads,2);
const prototype=Object.create(Array.prototype);prototype[0]='inherited';const inherited=new Array(1);Object.setPrototypeOf(inherited,prototype);
snapshot(inherited,()=>{prototype[0]='changed'});
let reverse=true;const custom=['d:0:10','d:0:2'];custom[Symbol.iterator]=function*(){yield* (reverse?['d:0:2','d:0:10']:['changed'])};
snapshot(custom,()=>{reverse=false});
const duplicateIterator=['d:0:10','d:0:2'];duplicateIterator[Symbol.iterator]=function*(){yield 'd:0:2';yield 'd:0:2'};snapshot(duplicateIterator);
let captured='d:0:0';const customOrdered=[];customOrdered[Symbol.iterator]=function*(){yield captured};snapshot(customOrdered,()=>{captured='changed'});
const object={field:'before'};snapshot([NaN,NaN,0,-0,object],()=>{object.field='after'});
let iteratorReads=0,yields=0;const duplicateCapture=[];
Object.defineProperty(duplicateCapture,Symbol.iterator,{get(){iteratorReads++;return function*(){yields++;yield 'same';yields++;yield 'same'};}});
const duplicateIndex={text_search_index:{'p:test':duplicateCapture}};atlasRememberRestoredSearch(duplicateIndex,{'p:test':duplicateCapture});
assert.equal(iteratorReads,1);assert.equal(yields,2);assert.deepEqual([...atlasSearchIndexes.get(duplicateIndex).restored.postings.get('p:test')],['same']);
for(const method of [null,undefined,42]){
 const invalid=[];Object.defineProperty(invalid,Symbol.iterator,{value:method});
 assert.throws(()=>atlasRememberRestoredSearch({text_search_index:{'p:test':invalid}},{'p:test':invalid}),TypeError);
}
let throwingReads=0;const throwingMarker=new Error('index getter'),throwingArray=[];
Object.defineProperty(throwingArray,'0',{get(){throwingReads++;throw throwingMarker},enumerable:true,configurable:true});throwingArray.length=1;
assert.throws(()=>atlasRememberRestoredSearch({text_search_index:{'p:test':throwingArray}},{'p:test':throwingArray}),error=>error===throwingMarker);assert.equal(throwingReads,1);
for(const stage of ['get-iterator','call-iterator','next','done','value']){
 function execute(candidate){
  const events=[],marker=new Error(stage),values=[];
  Object.defineProperty(values,Symbol.iterator,{get(){events.push('get-iterator');if(stage==='get-iterator')throw marker;return function(){events.push('call-iterator');if(stage==='call-iterator')throw marker;return {next(){events.push('next');if(stage==='next')throw marker;return {get done(){events.push('done');if(stage==='done')throw marker;return false},get value(){events.push('value');throw marker}}},return(){events.push('return');return {done:true}}}};}});
  Object.freeze(values);assert.throws(()=>candidate?atlasRememberRestoredSearch({text_search_index:{'p:test':values}},{'p:test':values}):new Set(values),error=>error===marker);
  return events;
 }
 assert.deepEqual(execute(true),execute(false));
}

const mutable=['foreign'];snapshot(mutable,()=>mutable.push('later'),true);
snapshot(Object.freeze(['foreign']),()=>{},true);
const values=['mutable'],rows=Object.freeze({'p:test':values});
const view=atlasRestoredPostingFactory(rows)('p:test',values);assert(view instanceof Set);values[0]='changed';assert.deepEqual([...view],['mutable']);checked++;
const laterValues=Object.freeze(['later']),laterRows={'p:test':laterValues},laterMembership=atlasRestoredPostingFactory(laterRows);
Object.freeze(laterRows);const later=laterMembership('p:test',laterValues);assert(later instanceof Set);assert.deepEqual([...later],['later']);
console.log(JSON.stringify({checked}));
"""
    )
    assert observed["checked"] == 13


def test_restored_registration_checks_each_owned_dictionary_once() -> None:
    helper = template_block(
        "// Published UTF-16 postings", "function buildSearchResults"
    )
    observed = run_node_json(
        "const data="
        + json.dumps([build_indexes([]), logical()])
        + ";function staticAtlasFailure(message){throw Error(message)};"
        + helper
        + r"""
const assert=require('node:assert/strict'),observations=[];
for(const index of data){
 const rows=index.text_search_index,derived=Object.fromEntries(Object.entries(rows).filter(([key])=>key.startsWith('p:')));
 const original=Object.isFrozen;let dictionaryChecks=0,arrayChecks=0;
 Object.isFrozen=function(value){if(value===rows)dictionaryChecks++;else if(Array.isArray(value))arrayChecks++;return Reflect.apply(original,this,[value]);};
 try{atlasRememberRestoredSearch(index,derived);}finally{Object.isFrozen=original;}
 assert.equal(Object.isFrozen,original);assert.equal(dictionaryChecks,1);assert.equal(arrayChecks,Object.keys(derived).length);
 const restored=atlasSearchIndexes.get(index).restored;
 for(const [key,view] of restored.postings){assert(Object.isFrozen(view));assert.deepEqual([...view],rows[key]);}
 observations.push({dictionaryChecks,postingKeys:Object.keys(derived).length,arrayChecks});
}
console.log(JSON.stringify(observations));
"""
    )
    assert [row["dictionaryChecks"] for row in observed] == [1, 1]
    assert observed[0]["postingKeys"] == 0
    assert observed[1]["postingKeys"] > 1
