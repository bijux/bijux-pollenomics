"""Exercise declared taxon partitions and source-bound score semantics."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    PINS,
    ROOT,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.taxon_partition_scores import (
    retained_bokesjon_partition,
    score_partition,
)

GROUP = (("AB", ("A", "B")), ("C", ("C",)))


def _required(value: float | None) -> float:
    """Require a numeric score in controls with complete supported data."""
    assert value is not None
    return value


def test_total_variation_rank_reversal_on_same_observation() -> None:
    """A native-panel winner need not win after taxa are pooled."""
    observed = {"A": 1, "B": 1, "C": 0}
    first = score_partition({"A": 0.4, "B": 0.4, "C": 0.2}, observed, GROUP)
    second = score_partition({"A": 1.0, "B": 0.0, "C": 0.0}, observed, GROUP)
    assert first.native.total_variation == pytest.approx(0.2)
    assert second.native.total_variation == pytest.approx(0.5)
    assert first.pooled.total_variation == pytest.approx(0.2)
    assert second.pooled.total_variation == pytest.approx(0.0)
    assert _required(first.native.total_variation) < _required(
        second.native.total_variation
    )
    assert _required(first.pooled.total_variation) > _required(
        second.pooled.total_variation
    )
    assert first.native.observed_total_count == first.pooled.observed_total_count == 2


def test_redundant_split_changes_mae_not_total_variation() -> None:
    """A proportional split changes the per-taxon divisor but not total variation."""
    result = score_partition(
        {"A": 0.375, "B": 0.375, "C": 0.25}, {"A": 1, "B": 1, "C": 2}, GROUP
    )
    assert result.native.total_variation == pytest.approx(result.pooled.total_variation)
    assert result.native.mae_fraction == pytest.approx(1 / 6)
    assert result.pooled.mae_fraction == pytest.approx(1 / 4)
    assert result.native_hellinger_squared == pytest.approx(
        result.pooled_hellinger_squared
    )
    assert result.native.count_conditioned_deviance == pytest.approx(
        result.pooled.count_conditioned_deviance
    )
    assert result.native.taxon_count == 3 and result.pooled.taxon_count == 2


def test_strict_contraction_and_impossible_support_are_distinct() -> None:
    """Pooling can hide a strict difference or an impossible positive count."""
    counts = {"A": 1, "B": 1, "C": 2}
    result = score_partition({"A": 0.45, "B": 0.05, "C": 0.5}, counts, GROUP)
    assert _required(result.native.total_variation) > _required(
        result.pooled.total_variation
    )
    assert _required(result.native_hellinger_squared) > _required(
        result.pooled_hellinger_squared
    )
    assert _required(result.native.count_conditioned_deviance) > _required(
        result.pooled.count_conditioned_deviance
    )
    impossible = score_partition({"A": 0.5, "B": 0.0, "C": 0.5}, counts, GROUP)
    assert impossible.native.zero_probability_positive_count
    assert impossible.native.count_conditioned_deviance is None
    assert not impossible.pooled.zero_probability_positive_count
    assert impossible.pooled.count_conditioned_deviance == pytest.approx(0)


def test_empty_observed_group_needs_no_conditional_composition() -> None:
    """A zero observation group contributes no within-group deviance."""
    result = score_partition(
        {"A": 0.25, "B": 0.25, "C": 0.5}, {"A": 0, "B": 0, "C": 2}, GROUP
    )
    assert result.native.total_variation == pytest.approx(result.pooled.total_variation)
    assert result.native_hellinger_squared == pytest.approx(
        result.pooled_hellinger_squared
    )
    assert result.native.count_conditioned_deviance == pytest.approx(
        result.pooled.count_conditioned_deviance
    )
    zero_prediction = score_partition(
        {"A": 0.0, "B": 0.0, "C": 1.0}, {"A": 1, "B": 1, "C": 2}, GROUP
    )
    assert zero_prediction.native_hellinger_squared == pytest.approx(
        zero_prediction.pooled_hellinger_squared
    )
    assert zero_prediction.native.zero_probability_positive_count
    assert zero_prediction.pooled.zero_probability_positive_count
    assert zero_prediction.native.count_conditioned_deviance is None
    assert zero_prediction.pooled.count_conditioned_deviance is None


def test_partition_admission_missing_and_zero_total() -> None:
    """Missing observations remain unresolved and partitions cannot lose owners."""
    prediction = {"A": 0.25, "B": 0.25, "C": 0.5}
    missing = score_partition(prediction, {"A": 1, "B": None, "C": 2}, GROUP)
    assert missing.native.status == missing.pooled.status == "missing_observation"
    assert missing.native_hellinger_squared is missing.pooled_hellinger_squared is None
    zero = score_partition(prediction, {"A": 0, "B": 0, "C": 0}, GROUP)
    assert zero.native.status == zero.pooled.status == "zero_total_count"
    assert zero.native_hellinger_squared is zero.pooled_hellinger_squared is None
    for invalid in (
        (("AB", ("A", "B")),),
        (("AB", ("A", "B")), ("C", ("B", "C"))),
        (("AB", ("A", "B")), ("AB", ("C",))),
    ):
        with pytest.raises(ValueError):
            score_partition(prediction, {"A": 1, "B": 1, "C": 2}, invalid)


@pytest.mark.parametrize("changed", tuple(PINS))
def test_retained_observation_owner_and_source_refusals(
    tmp_path: Path, changed: str
) -> None:
    """Use pinned source observations with explicitly hypothetical predictions."""
    repository = Path(__file__).resolve().parents[6]
    base = repository / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    if any(sha256(raw[name]).hexdigest() != digest for name, digest in PINS.items()):
        pytest.fail("Retained source identity differs", pytrace=False)
    request = json.loads(raw["request.json"])
    taxa = request["taxa"]
    sample = request["regional"]["samples"][0]
    prediction = dict(zip(taxa, (0.25, 0.25, 0.5), strict=True))
    partition = (("group", tuple(taxa[:2])), ("other", (taxa[2],)))
    result = retained_bokesjon_partition(repository, prediction, partition)
    reverse_prediction = dict(reversed(tuple(prediction.items())))
    reordered = retained_bokesjon_partition(repository, reverse_prediction, partition)
    if (
        result.source is None
        or result.source.site_id != sample["site_id"]
        or result.source.sample_id != sample["sample_id"]
        or result.source.bin_id != sample["bin_id"]
        or result.source.raw_evidence_id != sample["raw_evidence_id"]
        or result.source.sha256 != tuple(sorted(PINS.items()))
        or result.panel != tuple(taxa)
        or result.native.observed_total_count != sum(sample["counts"])
        or result.pooled.observed_total_count != result.native.observed_total_count
    ):
        pytest.fail("Retained source identity or denominator differs", pytrace=False)
    if reordered != result:
        pytest.fail("Retained source taxon ordering differs", pytrace=False)
    if (
        result.native.total_variation is None
        or result.pooled.total_variation is None
        or result.native.total_variation + 1e-12 < result.pooled.total_variation
        or result.native_hellinger_squared is None
        or result.pooled_hellinger_squared is None
        or result.native_hellinger_squared + 1e-12 < result.pooled_hellinger_squared
    ):
        pytest.fail("Retained represented score relationship differs", pytrace=False)
    destination = tmp_path / ROOT
    for name, payload in raw.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload + (b"\n" if name == changed else b""))
    with pytest.raises(ValueError, match="source identity"):
        retained_bokesjon_partition(tmp_path, deepcopy(prediction), partition)
