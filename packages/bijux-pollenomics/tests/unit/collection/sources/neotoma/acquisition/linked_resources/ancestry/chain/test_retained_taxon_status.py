"""Bound the recorded Garryidae status to its retained source, not a taxonomic verdict."""

from hashlib import sha256
import json

import pytest

from bijux_pollenomics.collection.sources.neotoma.capture.linked_resources.ancestry.chain import (
    read_neotoma_taxon_chain_target,
)
from tests.support.repository import REPOSITORY_ROOT

ANCESTRY = REPOSITORY_ROOT / "data/neotoma/ancillary-resources/taxon-ancestry"
CAPTURE = "244769f271142c2f11d6f7cd11874d2fa8df6e5328e45ba6ff3851e6a06a402c"
CHAIN = "cf525a56c96f57f4aab43894326500b8ca080800544a3e0fea288296b393db0d"


def test_retained_taxon_and_selected_ancestry_preserve_source_identity() -> None:
    capture = ANCESTRY / "captures" / CAPTURE
    body = (capture / "taxon-9654-current-attempt-1.body").read_bytes()
    receipt_bytes = (capture / "taxon-9654-current-attempt-1.receipt.json").read_bytes()
    receipt = json.loads(receipt_bytes)
    row = json.loads(body)["data"][0]
    assert receipt["http_status"] == 200
    assert receipt["request_target"] == "/v2.0/data/taxa/9654"
    assert receipt["retained_body_bytes"] == len(body)
    assert receipt["retained_body_sha256"] == sha256(body).hexdigest()
    assert (row["taxonid"], row["taxonname"], row["status"]) == (
        9654,
        "Garryidae",
        "extinct",
    )
    assert (row["highertaxonid"], row["publicationid"]) == (9655, 3711)

    sources = {
        path.name: path
        for root in (ANCESTRY, ANCESTRY / "chains")
        for path in root.iterdir()
        if path.is_dir() and len(path.name) == 64
    }
    chain = ANCESTRY / "chains" / CHAIN
    selected = read_neotoma_taxon_chain_target(
        chain,
        expected_manifest_sha256=CHAIN,
        kind="taxon",
        native_id=9654,
        chain_sources=sources,
    )
    source = selected["recorded_node"]["source_result"]["source"]
    assert source["body_sha256"] == sha256(body).hexdigest()
    assert source["receipt_sha256"] == sha256(receipt_bytes).hexdigest()
    assert selected["native_source_fields_revalidated"] is False
    assert selected["current_roles_revalidated"] is False
    assert selected["scientific_admission"] == "not_asserted"
    edges = {
        (edge["json_pointer"], edge["native_id"]) for edge in selected["recorded_edges"]
    }
    assert ("/data/0/highertaxonid", 9655) in edges
    assert ("/data/0/publicationid", 3711) in edges
    with pytest.raises(ValueError):
        read_neotoma_taxon_chain_target(
            chain,
            expected_manifest_sha256="0" * 64,
            kind="taxon",
            native_id=9654,
            chain_sources=sources,
        )
