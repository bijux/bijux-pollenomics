"""Taxa must remain distinct after the engine converts their labels to strings."""

from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.validation import (
    ensure_same_taxa,
    normalise_parameters,
    sample_counts,
)
from bijux_pollenomics_lra.reconstruction.analytical import lov
from bijux_pollenomics_lra.workflows.regional import run_reveals


def _parameters() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "species": ["1", "2"],
            "fallspeed": [0.03, 0.04],
            "ppe": [1.0, 2.0],
            "ppe.error": [0.0, 0.0],
        }
    )


@pytest.mark.parametrize("missing", [None, np.nan, pd.NA, pd.NaT])
def test_missing_taxon_identity_is_not_a_string_label(missing: Any) -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", missing, "2"])
    params = _parameters()
    params.loc[0, "species"] = missing
    with pytest.raises(ValidationError, match="missing taxon"):
        sample_counts(pollen)
    with pytest.raises(ValidationError, match="missing taxon"):
        normalise_parameters(params)
    with pytest.raises(ValidationError, match="missing taxon"):
        run_reveals(
            pollen, params, RevealsConfig("lake", 300, stochastic=False, iterations=2)
        )


def test_literal_nan_taxon_label_remains_a_label() -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", "nan", "2"])
    params = _parameters()
    params.loc[0, "species"] = "nan"
    assert sample_counts(pollen)[1] == ["nan", "2"]
    assert list(normalise_parameters(params).index) == ["nan", "2"]


@pytest.mark.parametrize(
    "blank", ["", " \t", b"", b" \t", np.bytes_(b" "), (), ("oak", " ")]
)
def test_blank_taxon_identity_is_refused_before_reconstruction(blank: Any) -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", blank, "2"])
    params = _parameters()
    params["species"] = pd.Series([blank, "2"], dtype=object)
    with pytest.raises(ValidationError, match="blank taxon"):
        sample_counts(pollen)
    with pytest.raises(ValidationError, match="blank taxon"):
        normalise_parameters(params)
    with pytest.raises(ValidationError, match="blank taxon"):
        run_reveals(
            pollen, params, RevealsConfig("lake", 300, stochastic=False, iterations=2)
        )


def test_blank_identity_cannot_hide_behind_custom_string_conversion() -> None:
    class MisleadingString(str):
        def strip(self, chars: str | None = None) -> str:
            return "not blank"

    class BlankLabel:
        def __str__(self) -> str:
            return "  "

    for blank in (MisleadingString(" "), BlankLabel()):
        pollen = pd.DataFrame([[225, 10, 20]], columns=["age", blank, "2"])
        params = _parameters()
        params["species"] = pd.Series([blank, "2"], dtype=object)
        with pytest.raises(ValidationError, match="blank taxon"):
            sample_counts(pollen)
        with pytest.raises(ValidationError, match="blank taxon"):
            normalise_parameters(params)
        with pytest.raises(ValidationError, match="blank taxon"):
            run_reveals(
                pollen,
                params,
                RevealsConfig("lake", 300, stochastic=False, iterations=2),
            )


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_love_and_series_refuse_blank_taxon_identity(ownership: str) -> None:
    from bijux_pollenomics_lra.api import (
        LoveConfig,
        LRAConfig,
        run_love,
        run_lra_series,
    )
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, params, rings = load_love_example()
    local.columns = [local.columns[0], "  ", *local.columns[2:]]
    regional.columns = [regional.columns[0], "  ", *regional.columns[2:]]
    love = LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False)
    with pytest.raises(ValidationError, match="blank taxon"):
        run_love(
            local, regional, params["ppes"], rings, love, input_ownership=ownership
        )
    config = LRAConfig(RevealsConfig("lake", 300, stochastic=False, iterations=2), love)
    with pytest.raises(ValidationError, match="blank taxon"):
        run_lra_series(
            local, regional, params["ppes"], rings, config, input_ownership=ownership
        )


def test_signaling_decimal_nan_taxon_is_refused() -> None:
    with pytest.raises(ValidationError, match="missing taxon"):
        normalise_parameters(_parameters(), [Decimal("sNaN"), "2"])


@pytest.mark.parametrize("missing", [np.ma.masked, ("oak", None), ("oak", np.nan)])
def test_masked_or_partially_missing_composite_taxon_is_refused(missing: Any) -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", missing, "2"])
    params = _parameters()
    params["species"] = pd.Series([missing, "2"], dtype=object)
    with pytest.raises(ValidationError, match="missing taxon"):
        sample_counts(pollen)
    with pytest.raises(ValidationError, match="missing taxon"):
        normalise_parameters(params)


def test_complete_composite_taxon_remains_supported() -> None:
    taxon = ("oak", "leaf")
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", taxon, "2"])
    params = _parameters()
    params["species"] = pd.Series([taxon, "2"], dtype=object)
    assert sample_counts(pollen)[1] == [str(taxon), "2"]
    assert list(normalise_parameters(params).index) == [str(taxon), "2"]


def test_installed_love_refuses_matching_missing_taxon() -> None:
    from bijux_pollenomics_lra.api import LoveConfig, run_love
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, params, rings = load_love_example()
    local.columns = [local.columns[0], None, *local.columns[2:]]
    regional.columns = [regional.columns[0], None, *regional.columns[2:]]
    params["ppes"].iloc[0, 0] = None
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="missing taxon"):
        run_love(local, regional, params["ppes"], rings, config)


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("table_name", ["local", "regional"])
def test_installed_love_refuses_masked_taxon_before_frame_lookup(
    ownership: str, table_name: str
) -> None:
    from bijux_pollenomics_lra.api import LoveConfig, run_love
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, params, rings = load_love_example()
    affected = local if table_name == "local" else regional
    affected.columns = [affected.columns[0], np.ma.masked, *affected.columns[2:]]
    config = LoveConfig(
        "analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False
    )
    with pytest.raises(ValidationError, match="missing taxon"):
        run_love(
            local, regional, params["ppes"], rings, config, input_ownership=ownership
        )


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
def test_installed_reveals_refuses_masked_taxon_before_frame_lookup(
    ownership: str,
) -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", np.ma.masked, "2"])
    config = RevealsConfig("lake", 300, stochastic=False, iterations=2)
    with pytest.raises(ValidationError, match="missing taxon"):
        run_reveals(pollen, _parameters(), config, input_ownership=ownership)


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("table_name", ["local", "regional"])
def test_installed_series_refuses_masked_taxon_before_frame_lookup(
    ownership: str, table_name: str
) -> None:
    from bijux_pollenomics_lra.api import LoveConfig, LRAConfig, run_lra_series
    from bijux_pollenomics_lra.resources.examples import load_love_example

    local, regional, params, rings = load_love_example()
    affected = local if table_name == "local" else regional
    affected.columns = [affected.columns[0], np.ma.masked, *affected.columns[2:]]
    config = LRAConfig(
        RevealsConfig("lake", 300, stochastic=False, iterations=2),
        LoveConfig("analytical", "lake", 300, 12.9, 10, repeats=2, stochastic=False),
    )
    with pytest.raises(ValidationError, match="missing taxon"):
        run_lra_series(
            local, regional, params["ppes"], rings, config, input_ownership=ownership
        )


def test_love_refuses_distinct_columns_that_normalize_to_one_taxon() -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", 1, "1"])
    with pytest.raises(ValidationError, match="taxon labels collide"):
        lov(
            pollen,
            [0.1, 0.1],
            {"ppes": _parameters(), "error": False},
            stochastic=False,
        )


def test_parameter_and_table_helpers_refuse_normalization_collisions() -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", 1, "1"])
    with pytest.raises(ValidationError, match="taxon labels collide"):
        sample_counts(pollen)
    with pytest.raises(ValidationError, match="taxon labels collide"):
        normalise_parameters(_parameters(), [1, "1"])
    with pytest.raises(ValidationError, match="taxon labels collide"):
        ensure_same_taxa(pollen)


def test_reveals_refuses_colliding_taxa_before_parameter_alignment() -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", 1, "1"])
    config = RevealsConfig("lake", 300, stochastic=False, iterations=2)
    with pytest.raises(ValidationError, match="taxon labels collide"):
        run_reveals(pollen, _parameters(), config)


def test_distinct_labels_keep_their_input_order() -> None:
    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", 2, "1"])
    counts, taxa, _ = sample_counts(pollen)
    assert taxa == ["2", "1"]
    np.testing.assert_array_equal(counts, [10, 20])
    table = normalise_parameters(_parameters(), taxa)
    assert list(table.index) == ["2", "1"]
    assert ensure_same_taxa(pollen) == taxa
    assert np.isfinite(
        lov(
            pollen,
            [0.1, 0.1],
            {"ppes": _parameters(), "error": False},
            stochastic=False,
        )
    ).all()
    regional = run_reveals(
        pollen,
        _parameters(),
        RevealsConfig("lake", 300, stochastic=False, iterations=2),
    )
    assert list(regional.deposition.index) == taxa
    assert np.isfinite(regional.deposition.to_numpy()).all()


def test_series_rejects_collision_before_invoking_a_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig, LRAConfig
    from bijux_pollenomics_lra.workflows import series

    pollen = pd.DataFrame([[225, 10, 20]], columns=["age", 1, "1"])
    config = LRAConfig(
        RevealsConfig("lake", 300, stochastic=False, iterations=2),
        LoveConfig("analytical", "lake", 300, 12.9, 1, repeats=2, stochastic=False),
    )
    monkeypatch.setattr(
        series, "run_lra", lambda *_a, **_kw: pytest.fail("child invoked")
    )
    with pytest.raises(ValidationError, match="taxon labels collide"):
        series.run_lra_series(pollen, pollen, _parameters(), pd.DataFrame(), config)


def test_exact_duplicates_remain_invalid_but_whitespace_is_not_rewritten() -> None:
    duplicate = pd.DataFrame([[225, 1, 2]], columns=["age", "oak", "oak"])
    with pytest.raises(ValidationError, match="duplicate column names"):
        sample_counts(duplicate)
    separate = pd.DataFrame([[225, 1, 2]], columns=["age", "oak", " oak"])
    assert sample_counts(separate)[1] == ["oak", " oak"]
    assert ensure_same_taxa(separate) == ["oak", " oak"]


def test_parameter_taxon_index_is_independent_of_ancillary_column_order() -> None:
    import pandas as pd

    params = pd.DataFrame(
        {
            "note": ["B", "A"],
            "fallspeed": [0.03, 0.03],
            "ppe": [1.0, 4.0],
            "ppe.error": [0.0, 0.0],
        },
        index=pd.Index(["A", "B"], name="taxon"),
    )
    first = normalise_parameters(params, ["A", "B"])
    reordered = normalise_parameters(
        params[["fallspeed", "note", "ppe", "ppe.error"]], ["A", "B"]
    )
    assert first["ppe"].tolist() == reordered["ppe"].tolist() == [1.0, 4.0]


def test_parameter_declared_taxon_column_and_existing_index_are_consistent() -> None:
    import pandas as pd

    base = pd.DataFrame(
        {
            "ppe": [1.0, 4.0],
            "Taxon": ["A", "B"],
            "fallspeed": [0.03, 0.03],
            "ppe.error": [0.0, 0.0],
        }
    )
    assert normalise_parameters(base, ["B", "A"])["ppe"].tolist() == [4.0, 1.0]
    positional = base.set_axis(pd.Index(["1", "0"]))
    assert normalise_parameters(positional)["ppe"].tolist() == [1.0, 4.0]
    named_numeric = base.set_axis(pd.Index(["0", "1"], name="taxon"))
    with pytest.raises(ValidationError, match="conflicts"):
        normalise_parameters(named_numeric)
    matching = base.set_axis(pd.Index(["A", "B"], name="owner"))
    assert normalise_parameters(matching)["ppe"].tolist() == [1.0, 4.0]
    conflicting = base.set_axis(pd.Index(["B", "A"], name="owner"))
    with pytest.raises(ValidationError, match="conflicts"):
        normalise_parameters(conflicting)
    with pytest.raises(ValidationError, match="multiple taxon"):
        normalise_parameters(base.assign(species=["A", "B"]))


def test_unnamed_positional_parameter_index_cannot_hide_legacy_taxon_column() -> None:
    import pandas as pd

    params = pd.DataFrame(
        {
            "name": ["1", "0"],
            "fallspeed": [0.03, 0.03],
            "ppe": [1.0, 4.0],
            "ppe.error": [0.0, 0.0],
        }
    )
    with pytest.raises(ValidationError, match="taxon identity is ambiguous"):
        normalise_parameters(params, ["0", "1"])
    with pytest.raises(ValidationError, match="taxon identity is ambiguous"):
        normalise_parameters(params.assign(name=["A", "B"]), ["A", "B"])
    with pytest.raises(ValidationError, match="taxon identity is ambiguous"):
        normalise_parameters(params.drop(columns="name"), ["0", "1"])
    declared = normalise_parameters(
        params.rename(columns={"name": "species"}), ["0", "1"]
    )
    assert declared["ppe"].tolist() == [4.0, 1.0]
    indexed = params.drop(columns="name").set_axis(pd.Index(["0", "1"], name="taxon"))
    assert normalise_parameters(indexed, ["0", "1"])["ppe"].tolist() == [1.0, 4.0]


@pytest.mark.parametrize(
    "index", [pd.RangeIndex(1, 3), pd.Index(["1", "2"]), pd.Index(["A", "B"])]
)
def test_unnamed_parameter_index_requires_declared_taxon_identity(
    index: pd.Index,
) -> None:
    params = pd.DataFrame(
        {
            "name": ["2", "1"],
            "fallspeed": [0.03, 0.03],
            "ppe": [1.0, 4.0],
            "ppe.error": [0.0, 0.0],
        },
        index=index,
    )
    with pytest.raises(ValidationError, match="taxon identity is ambiguous"):
        normalise_parameters(params, ["1", "2"])
    declared = normalise_parameters(
        params.rename(columns={"name": "species"}).reset_index(drop=True), ["1", "2"]
    )
    assert declared["ppe"].tolist() == [4.0, 1.0]
    if isinstance(index, pd.RangeIndex):
        shifted = normalise_parameters(
            params.rename(columns={"name": "species"}), ["1", "2"]
        )
        assert shifted["ppe"].tolist() == [4.0, 1.0]
    if list(index) == ["1", "2"]:
        named = params.drop(columns="name").rename_axis("taxon")
        assert normalise_parameters(named, ["1", "2"])["ppe"].tolist() == [1.0, 4.0]
