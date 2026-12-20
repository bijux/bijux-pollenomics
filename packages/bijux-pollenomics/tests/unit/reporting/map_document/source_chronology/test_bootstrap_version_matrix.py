"""A complete generated bootstrap must agree with its index generation."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.calendar_support import SIGNED_CALENDAR_PROFILE
from bijux_pollenomics.reporting.map_document.static_assets import (
    validate_static_atlas_assets,
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets.serialization import (
    canonical_json,
)
from bijux_pollenomics.reporting.map_document.template import NATIVE_LRA_CONTROLLER

from ...atlas.static_assets.fixtures.layers import build_point_layers
from ..browser_semantics.chronology.support import _feature
from ..browser_semantics.support import run_node_json, template_block
from ..lra_products.signed_support import signed_fixture


def _browser_bootstrap(manifest: dict[str, Any]) -> dict[str, Any]:
    constants = template_block(
        "const STATIC_ATLAS_ASSET_TABLE_FIELDS", "const STATIC_ATLAS_BOOTSTRAP"
    )
    helpers = (
        template_block(
            "const STATIC_ATLAS_SCHEMAS", "async function staticAtlasSha256"
        ).replace("__VERSION_JSON__", '"matrix"')
        + template_block(
            "function evidenceToolsDescriptor", "function loadEvidenceTools"
        )
        + template_block(
            "function indexTransportDescriptor",
            "function validateStaticAtlasEdgeAssets",
        )
    )
    native_number = NATIVE_LRA_CONTROLLER[
        NATIVE_LRA_CONTROLLER.index(
            "function nativeCalendarNumber"
        ) : NATIVE_LRA_CONTROLLER.index("function nativeCalendarSame")
    ]
    return run_node_json(
        constants
        + "const STATIC_ATLAS_BOOTSTRAP=normalizeStaticAtlasBootstrap("
        + json.dumps(manifest)
        + ");"
        + native_number
        + helpers
        + """
const binding={tagName:'SCRIPT',type:'application/json',textContent:'null'};
const document={querySelectorAll(){return [binding]}};
try {validateStaticAtlasBootstrap();console.log(JSON.stringify({accepted:true}));}
catch(error) {console.log(JSON.stringify({accepted:false,error:error.message}));}
"""
    )


@pytest.mark.parametrize("mode", ["legacy", "components", "signed"])
def test_generated_bootstrap_requires_compatible_index_generation(
    tmp_path: Path, mode: str
) -> None:
    if mode == "signed":
        view, layers = signed_fixture()
        options = {"temporal_profile": SIGNED_CALENDAR_PROFILE, "native_lra": view}
    elif mode == "components":
        feature = _feature() | {
            "country": "Sweden",
            "latitude": 59.0,
            "longitude": 18.0,
            "title": "sample",
        }
        layers = [{"key": "human", "features": [feature]}]
        options = {}
    else:
        layers = build_point_layers()
        options = {}
    assets = write_static_atlas_assets(
        tmp_path,
        slug="matrix",
        version="matrix",
        point_layers=layers,
        polygon_layers=[],
        **options,
    )
    sequence_nodes = validate_static_atlas_assets(assets)
    good = deepcopy(assets.manifest)
    good["sequence_context_nodes"] = sequence_nodes
    expected = {
        "legacy": "atlas-static-indexes.v3",
        "components": "atlas-static-indexes.v5",
        "signed": "atlas-static-indexes.v4",
    }
    assert good["compatibility"]["index_schema"] == expected[mode]
    assert _browser_bootstrap(good) == {"accepted": True}

    for wrong in {
        "legacy": ("v4",),
        "components": ("v4",),
        "signed": ("v3", "v5"),
    }[mode]:
        altered = deepcopy(good)
        altered["compatibility"]["index_schema"] = "atlas-static-indexes." + wrong
        observed = _browser_bootstrap(altered)
        assert observed["accepted"] is False
        assert "indexes compatibility declaration mismatch" in observed["error"]
        # The persisted producer-side validator must also reject the changed declaration.
        assets.manifest["compatibility"]["index_schema"] = (
            "atlas-static-indexes." + wrong
        )
        assets.manifest_path.write_text(
            canonical_json(assets.manifest) + "\n", encoding="utf-8"
        )
        with pytest.raises(ValueError):
            validate_static_atlas_assets(assets)
