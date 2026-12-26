"""Reconcile Swedish and unassigned samples against native source occurrences."""

from collections import Counter

from bijux_pollenomics.collection.sources.neotoma.production import (
    load_validated_neotoma_raw_archive,
)
from bijux_pollenomics.collection.sources.neotoma.source_ownership.native_dataset import (
    native_dataset,
)
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    digest,
    optional_source_id,
)

from ..counts import assess_nonnegative_integer
from ..models import SourceRow
from ..reading import NeotomaEvidence


def swedish_native_occurrences(
    evidence: NeotomaEvidence, samples: dict[str, SourceRow]
) -> tuple[
    Counter[tuple[str, str]],
    Counter[tuple[str, str]],
    Counter[tuple[str, str]],
    set[tuple[str, str]],
]:
    """Count native occurrences for Swedish and geographically unassigned samples.

    The frame is supplied by the projection; this comparison does not prove that
    the archive contains every Swedish sample or that assigned geography is true.
    """
    selected = {
        identity: source.payload()
        for identity, source in samples.items()
        if source.payload()["country_code"] in {"SE", "UNASSIGNED"}
    }
    rows, snapshot = load_validated_neotoma_raw_archive(evidence.raw_root)
    if snapshot != evidence.manifest()["source_snapshot_id"]:
        raise ValueError("Swedish source snapshot differs")
    found: set[str] = set()
    expected: Counter[tuple[str, str]] = Counter()
    totals: Counter[tuple[str, str]] = Counter()
    ages: Counter[tuple[str, str]] = Counter()
    models: set[tuple[str, str]] = set()
    for raw in rows:
        site = raw.get("site")
        if not isinstance(site, dict):
            continue
        unit = site.get("collectionunit")
        if not isinstance(unit, dict):
            continue
        dataset = native_dataset(site)
        if not isinstance(dataset, dict):
            continue
        native_samples = dataset.get("samples")
        if not isinstance(native_samples, list):
            continue
        for native in native_samples:
            if not isinstance(native, dict):
                continue
            sample_id = optional_source_id(native.get("sampleid"))
            identity = f"neotoma:sample:{sample_id}"
            if sample_id is None or identity not in selected:
                continue
            if identity in found:
                raise ValueError("Swedish source sample identity is repeated")
            expected_owner = selected[identity]
            country = expected_owner["country_code"]
            for field, prefix, value in (
                ("site_id", "site", site.get("siteid")),
                ("collection_unit_id", "collection-unit", unit.get("collectionunitid")),
                ("dataset_id", "dataset", dataset.get("datasetid")),
            ):
                source_id = optional_source_id(value)
                if (
                    source_id is None
                    or expected_owner[field] != f"neotoma:{prefix}:{source_id}"
                ):
                    raise ValueError("Swedish source sample owner differs")
            native_models = unit.get("chronologies")
            if isinstance(native_models, list):
                for wrapper in native_models:
                    if isinstance(wrapper, dict) and isinstance(
                        wrapper.get("chronology"), dict
                    ):
                        model = {
                            k: v
                            for k, v in wrapper["chronology"].items()
                            if k != "chroncontrols"
                        }
                        models.add(
                            (expected_owner["collection_unit_id"], digest(model))
                        )
            found.add(identity)
            totals[(country, "samples")] += 1
            native_ages = native.get("ages")
            if isinstance(native_ages, list):
                for age in native_ages:
                    if isinstance(age, dict):
                        ages[(identity, digest(age))] += 1
            data = native.get("datum")
            if isinstance(data, list):
                for datum in data:
                    if isinstance(datum, dict):
                        expected[(identity, digest(datum))] += 1
                        totals[(country, "observation_rows")] += 1
                        count, _ = assess_nonnegative_integer(datum.get("value"))
                        if datum.get("units") == "NISP" and count is not None:
                            totals[(country, "NISP_integer_rows")] += 1
                            totals[(country, "NISP_integer_sum")] += count
    if found != selected.keys():
        raise ValueError("Swedish source sample roster differs")
    return expected, totals, ages, models
