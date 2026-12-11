"""Independent operational-partition checks on published taxon identities."""

from __future__ import annotations

from fractions import Fraction
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.classification import (
    GROUPS,
    classify_means,
)
from bijux_pollenomics_dev.landscape_history.landclim.partition_check import (
    check_classification,
    check_partition,
    check_partition_total,
)

from .support import means


def test_published_roster_is_a_disjoint_complete_partition() -> None:
    check_partition(GROUPS)
    duplicated = dict(GROUPS)
    duplicated["conifers"] += ("Betula",)
    with pytest.raises(ValueError, match="partition_taxa_invalid"):
        check_partition(duplicated)
    omitted = dict(GROUPS)
    omitted["conifers"] = omitted["conifers"][1:]
    with pytest.raises(ValueError, match="partition_taxa_invalid"):
        check_partition(omitted)
    wrong_cereal = dict(GROUPS)
    wrong_cereal["cereals"] = ("Poaceae", "Secale")
    wrong_cereal["non_cereal_herbs"] = tuple(
        "Cerealia.t" if value == "Poaceae" else value
        for value in wrong_cereal["non_cereal_herbs"]
    )
    with pytest.raises(ValueError, match="partition_cereals_invalid"):
        check_partition(wrong_cereal)


def test_independent_check_detects_changed_components_and_ratios() -> None:
    source = means(Pinus=40, Poaceae=40, **{"Cerealia.t": 20})
    result = classify_means(source)
    check_classification(source, GROUPS, result)
    for name in ("conifers", "tree_assigned", "cereal_share_non_tree", "source_OL"):
        altered = dict(result)
        value = altered[name]
        assert value is not None
        altered[name] = value + 1.0
        with pytest.raises(ValueError, match="partition_.*_mismatch"):
            check_classification(source, GROUPS, altered)
    missing = dict(result)
    del missing["cereal_share_non_tree"]
    with pytest.raises(ValueError, match="partition_result_axis_invalid"):
        check_classification(source, GROUPS, missing)


def test_undefined_cereal_share_is_preserved_as_absent() -> None:
    source = means(Pinus=100)
    result = classify_means(source)
    assert result["cereal_share_non_tree"] is None
    altered = dict(result)
    altered["cereal_share_non_tree"] = 0.0
    with pytest.raises(ValueError, match="partition_ratio_undefined"):
        check_classification(source, GROUPS, altered)


def test_emitted_components_preserve_source_total_within_rounding_bound() -> None:
    source = means(Pinus=40, Poaceae=40, **{"Cerealia.t": 20})
    result = classify_means(source)
    components = {name: result[name] for name in GROUPS}
    assert all(value is not None for value in components.values())
    numeric = {
        name: float(value) for name, value in components.items() if value is not None
    }
    check_partition_total(source, numeric)
    numeric["conifers"] += 1
    with pytest.raises(ValueError, match="partition_total_mismatch"):
        check_partition_total(source, numeric)

    rounded_source = means(Pinus=0.1, Picea=0.2, Betula=99.7)
    rounded_result = classify_means(rounded_source)
    rounded_components = {
        name: value for name in GROUPS if (value := rounded_result[name]) is not None
    }
    exact_source = sum(
        (
            Fraction.from_float(float(rounded_source[taxon]))
            for taxa in GROUPS.values()
            for taxon in taxa
        ),
        Fraction(),
    )
    exact_emitted = sum(
        (Fraction.from_float(value) for value in rounded_components.values()),
        Fraction(),
    )
    assert exact_source != exact_emitted
    check_partition_total(rounded_source, rounded_components)


def test_report_consumers_pin_partition_witness() -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import (
        paired_sensitivity,
        partition_check,
        turnover,
        workflow,
    )

    assert partition_check.__file__ is not None
    digest = hashlib.sha256(Path(partition_check.__file__).read_bytes()).hexdigest()
    label = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/partition_check.py"
    assert {pin["path"]: pin["sha256"] for pin in workflow._source_pins()}[
        label
    ] == digest
    assert turnover.calculation_pins(Path.cwd())[label] == digest
    assert paired_sensitivity._calculation_pins()[partition_check.__name__] == digest
