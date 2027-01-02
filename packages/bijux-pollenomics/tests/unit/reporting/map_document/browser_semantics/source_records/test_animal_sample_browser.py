"""Search and revisit a retained animal member in the packaged atlas."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.map_document import render
from bijux_pollenomics.reporting.map_document.static_assets import (
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.scope_policy import MAP_SCOPE_POLICIES

from ..source_context.source_resources.conftest import build_browser_probe
from .test_animal_sample_focus import retained_feature


@pytest.mark.parametrize(
    "multiple", (False, True), ids=("retained", "ambiguous-owners")
)
@pytest.mark.parametrize("transport", ("inline", "chunk"))
def test_packaged_search_and_revisit_open_the_same_sample(
    tmp_path: Path, multiple: bool, transport: str
) -> None:
    feature = retained_feature()
    selected = "bos_taurus:sample:prjeb75467:samea115574419"
    if multiple:
        second = deepcopy(feature["sample_chronologies"][0])
        second["sample_id"] = "prjeb99999:samea115574419"
        second["source_release"] = "PRJEB99999"
        second["provenance_locator"] = "controlled alternative source"
        feature["sample_ids"].append(second["sample_id"])
        feature["sample_chronologies"].append(second)
        feature["sample_count"] = 2
        selected = "bos_taurus:sample:prjeb99999:samea115574419"
        feature["sample_record_ids"].append(selected)
    feature.update(
        title="Hjørring, Tofte Bæk",
        latitude=57.2407065497517,
        longitude=9.8686973853874,
    )
    layers = [
        {
            "key": "progenitor-animal-localities",
            "label": "Wild and progenitor animals",
            "group": "animal-adna",
            "source_name": "Retained animal evidence",
            "style": {"fill": "#92400e", "stroke": "#78350f"},
            "default_enabled": True,
            "features": [feature],
        }
    ]
    output = tmp_path / "atlas"
    output.mkdir()
    arguments = {
        "title": "Animal evidence",
        "version": "retained-member",
        "generated_on": "Retained fixture",
        "countries": ("Denmark",),
        "policy": MAP_SCOPE_POLICIES["custom"],
        "point_layers": layers,
        "polygon_layers": [],
        "asset_base_path": "_map_assets",
    }
    if transport == "chunk":
        assets = write_static_atlas_assets(
            output,
            slug="nordic",
            version="retained-member",
            point_layers=layers,
            polygon_layers=[],
        )
        render.write_static_map_document(
            output / "index.html", **arguments, static_assets=assets
        )
    else:
        (output / "index.html").write_text(
            render.render_multi_country_map_html(**arguments), encoding="utf-8"
        )
    probe = build_browser_probe({"root": output, "routes": {}}, tmp_path)
    result = probe(
        "",
        width=1280,
        height=900,
        driver="""
for(let i=0;i<400;i++){if(await evaluate(cdp,"document.getElementById('map')?.getAttribute('aria-busy')!=='true'"))break;await new Promise(ok=>setTimeout(ok,20));}
await evaluate(cdp,"document.getElementById('search-toggle').click();const q=document.getElementById('search-input');q.value='SAMEA115574419';q.dispatchEvent(new Event('input',{bubbles:true}));");
for(let i=0;i<400;i++){if(await evaluate(cdp,"Boolean(document.querySelector('#search-results [data-search-index]'))"))break;await new Promise(ok=>setTimeout(ok,20));}
if(!await evaluate(cdp,"Boolean(document.querySelector('#search-results [data-search-index]'))"))return {error:await evaluate(cdp,"({count:document.getElementById('search-count').textContent,state:document.getElementById('empty-state').textContent,busy:document.getElementById('map').getAttribute('aria-busy'),reason:document.getElementById('topbar-state-pill').textContent})")};
await evaluate(cdp,"document.querySelector('#search-results [data-search-index]').click()");
if(MULTIPLE){
 for(let i=0;i<400;i++){if(await evaluate(cdp,"document.querySelectorAll('#focus-detail [data-animal-sample]').length===2"))break;await new Promise(ok=>setTimeout(ok,20));}
 await evaluate(cdp,"document.querySelectorAll('#focus-detail [data-animal-sample]')[1].click()");
}
for(let i=0;i<400;i++){if(await evaluate(cdp,`Boolean(document.querySelector('#focus-detail [aria-label="Selected animal sample"]'))`))break;await new Promise(ok=>setTimeout(ok,20));}
const first=await evaluate(cdp,"({text:document.getElementById('focus-detail').textContent,hash:location.hash})");
const loadedAgain=cdp.waitFor('Page.loadEventFired',15000);await cdp.send('Page.reload');await loadedAgain;
for(let i=0;i<400;i++){if(await evaluate(cdp,`Boolean(document.querySelector('#focus-detail [aria-label="Selected animal sample"]'))`))break;await new Promise(ok=>setTimeout(ok,20));}
const second=await evaluate(cdp,"({text:document.getElementById('focus-detail').textContent,hash:location.hash})");
await evaluate(cdp,"const p=new URLSearchParams(location.hash.slice(1));p.set('focus_sample','bos_taurus:sample:foreign');history.replaceState(null,'','#'+p.toString())");
const foreignReload=cdp.waitFor('Page.loadEventFired',15000);await cdp.send('Page.reload');await foreignReload;
for(let i=0;i<400;i++){if(await evaluate(cdp,"document.getElementById('map')?.getAttribute('aria-busy')!=='true'"))break;await new Promise(ok=>setTimeout(ok,20));}
await new Promise(ok=>setTimeout(ok,250));
const foreign=await evaluate(cdp,`({hash:location.hash,selected:Boolean(document.querySelector('#focus-detail [aria-label="Selected animal sample"]')),archive:Boolean(document.querySelector('#focus-detail a[href^="https://www.ebi.ac.uk/ena/browser/view/"]'))})`);
return {first,second,foreign};
""".replace("MULTIPLE", "true" if multiple else "false"),
    )
    assert not result["failures"]
    assert "first" in result["result"], json.dumps(result)
    assert "focus_sample=" in result["result"]["first"]["hash"]
    assert "focus_sample=" not in result["result"]["foreign"]["hash"]
    assert not result["result"]["foreign"]["selected"]
    assert not result["result"]["foreign"]["archive"]
    for view in (result["result"]["first"], result["result"]["second"]):
        assert selected in view["text"]
        assert "Open archive sample SAMEA115574419" in view["text"]
