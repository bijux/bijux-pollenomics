"""Source and compact snapshots preserve count availability semantics."""

from bijux_pollenomics.collection.sources.neotoma.site_inventory.snapshots import (
    build_neotoma_dataset_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory.summaries import (
    COUNT_AVAILABILITY_SCHEMA,
)


def test_source_counts_recomputed_to_zero_drop_stale_availability_marker() -> None:
    source = {
        "datasetid": 1,
        "samples": [],
        "chronologies": [],
        "sample_count": None,
        "analysis_unit_count": None,
        "taxon_count": None,
        "count_availability_schema": COUNT_AVAILABILITY_SCHEMA,
    }
    output = build_neotoma_dataset_snapshot(source)
    assert "count_availability_schema" not in output
    assert [
        output[x] for x in ("sample_count", "analysis_unit_count", "taxon_count")
    ] == [0, 0, 0]
    assert build_neotoma_dataset_snapshot(output, input_kind="compact") == output


def test_unavailable_source_counts_keep_the_availability_marker() -> None:
    source = {"datasetid": 1, "samples": [{"sampleid": 3}], "chronologies": []}
    output = build_neotoma_dataset_snapshot(source)
    assert output["analysis_unit_count"] is None
    assert output["count_availability_schema"] == COUNT_AVAILABILITY_SCHEMA
    assert build_neotoma_dataset_snapshot(output, input_kind="compact") == output
