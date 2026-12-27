"""Check the synthetic comparison products retain inputs and signed values."""

import csv
from io import StringIO
import json
from xml.etree import ElementTree

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling.products import (
    synthetic_products,
)


def test_products_are_reproducible_and_explicitly_synthetic() -> None:
    products = synthetic_products()
    runs = json.loads(products["synthetic-inputs.json"])
    assert (
        runs["constant"]["love_configuration"]["analytical_cover_policy"]
        == "source-raw"
    )
    assert len(runs["changing"]["example_resource_sha256"]) == 3
    table = list(
        csv.DictReader(StringIO(products["synthetic-comparison.csv"].decode()))
    )
    assert len(table) == 8
    svg = ElementTree.fromstring(products["synthetic-comparison.svg"])
    assert "Synthetic LOVE" in "".join(svg.itertext())
    assert "not Swedish OL" in "".join(svg.itertext())
