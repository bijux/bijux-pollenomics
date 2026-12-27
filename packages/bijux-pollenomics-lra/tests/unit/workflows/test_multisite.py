"""Scientific counterexamples for the named publication-source profile."""

from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    ValidationError,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.publication import PUBLICATION_LIMITATIONS
from bijux_pollenomics_lra.models.results import MultisiteRevealsResult
from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.reconstruction.publication import bootstrap_cover_variance


def draws() -> dict[str, np.ndarray]:
    return {"recent": np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))}


@pytest.mark.parametrize("taxon", ["bin_id", "draw_index"])
def test_multisite_refuses_taxon_matching_serialized_axis(
    publication_inputs: MultisiteRevealsInput, taxon: str, tmp_path: Path
) -> None:
    inputs = replace(publication_inputs, taxon_ids=(taxon, "B", "C"))
    result = run_reveals_multisite(
        inputs, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices=draws()
    )
    destination = tmp_path / "multisite"
    with pytest.raises(ValueError, match="CSV index and data column labels"):
        result.write(destination)
    assert not destination.exists()


def test_multisite_refuses_site_matching_availability_axis(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    inputs = replace(publication_inputs, site_ids=("bin_id", "large"))
    result = run_reveals_multisite(
        inputs, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices=draws()
    )
    with pytest.raises(ValueError, match="CSV index and data column labels"):
        result.write(tmp_path / "multisite")
    assert not (tmp_path / "multisite").exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("counts", [[[2**53 + 1, 1.0, 1.0]], [[1.0, 1.0, 1.0]]]),
        ("counts", [[[True, 2, 3]], [[1, 1, 1]]]),
        ("ppe", [2**53 + 1, 0.5, 1.0]),
        ("ppe", [np.array(2**53 + 1), 0.5, 1.0]),
        ("ppe", [np.array(True), 0.5, 1.0]),
        ("ppe", [np.ma.array(2**53 + 1, mask=False), 0.5, 1.0]),
        ("ppe", [np.ma.array(True, mask=False), 0.5, 1.0]),
        (
            "ppe_covariance",
            pd.DataFrame(
                {"a": [2**53 + 1, 0, 0], "b": [0.0, 1.0, 0.0], "c": [0.0, 0.0, 1.0]}
            ),
        ),
    ],
)
def test_native_integer_and_boolean_values_are_checked_before_promotion(
    publication_inputs: MultisiteRevealsInput, field: str, value: Any
) -> None:
    with pytest.raises(ValidationError):
        replace(publication_inputs, **{field: value})


def test_multisite_rejects_misleading_integer_subclass(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    class Misleading(int):
        def __int__(self) -> int:
            return 1

    with pytest.raises(ValidationError):
        replace(publication_inputs, ppe=cast(Any, [Misleading(2**53 + 1), 0.5, 1.0]))


def test_multisite_rejects_integer_with_untrusted_float_conversion(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    class Misleading(int):
        def __float__(self) -> float:
            return 999.0

    with pytest.raises(ValidationError):
        replace(publication_inputs, ppe=cast(Any, [Misleading(3), 0.5, 1.0]))


def test_multisite_rejects_untrusted_numpy_integer_subclass(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    class Misleading(np.int64):
        def __int__(self) -> int:
            return 1

    with pytest.raises(ValidationError):
        replace(publication_inputs, ppe=cast(Any, [Misleading(2**53 + 1), 0.5, 1.0]))


@pytest.mark.parametrize("wrap", [lambda x: x, pd.Series])
def test_nullable_integer_source_is_checked_before_missing_value_promotion(
    wrap: Any,
) -> None:
    from bijux_pollenomics_lra.models.publication import _array

    source = wrap(pd.array([2**53 + 1, None], dtype="Int64"))
    with pytest.raises(ValidationError, match="integer values exceed"):
        _array(source, "pollen", (2,))
    np.testing.assert_equal(
        _array(wrap(pd.array([2, None], dtype="Int64")), "pollen", (2,)),
        [2, np.nan],
    )


def test_multisite_snapshots_nested_counts_before_numeric_conversion(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    source: list[Any] = []

    class MutatingFloat(float):
        def __float__(self) -> float:
            source[0][0][1] = 2**53 + 1
            return 1.0

    source.extend([[[MutatingFloat(1), 2, 3]], [[4, 5, 6]]])
    inputs = replace(publication_inputs, counts=cast(Any, source))
    assert inputs.counts[0, 0, 1] == 2
    assert source[0][0][1] == 2**53 + 1
    result = run_reveals_multisite(
        inputs, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices=draws()
    )
    assert np.isfinite(result.cover.to_numpy()).all()


def test_single_site_matches_pinned_independent_r_counterexample(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = publication_inputs
    single = replace(
        inputs,
        site_ids=("small",),
        counts=inputs.counts[:1],
        availability=inputs.availability[:1],
        basin_radius_m=inputs.basin_radius_m[:1],
        basin_type=inputs.basin_type[:1],
    )
    result = run_reveals_multisite(
        single, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices={}
    )
    # Exact standalone 2016 R source; r-experiment/challenge.R in audit receipt.
    np.testing.assert_allclose(
        result.cover.iloc[0],
        [0.254501251306663, 0.316514363146838, 0.428984385546499],
        atol=1e-14,
        rtol=0,
    )
    np.testing.assert_allclose(
        result.standard_error.iloc[0],
        [0.0522386061086609, 0.0830948543677374, 0.147384766103033],
        atol=1e-14,
        rtol=0,
    )
    assert result.site_count.iloc[0] == 1
    assert result.regional_cover_draws == {}


def test_bootstrap_corrects_individual_geometry_and_accumulates_unclosed_ratios() -> (
    None
):
    counts = np.array([[9.0, 1.0], [1.0, 9.0]])
    k = np.array([[1.0, 2.0], [4.0, 1.0]])
    ppe = np.array([1.0, 3.0])
    indices = np.tile([[0, 0], [1, 1]], (500, 1))
    mean, _ = bootstrap_cover_variance(counts, k, ppe, indices)
    # Equal bootstrap frequency of these two same-site pools gives Qa vectors
    # [18/19, 1/57] and [1/37, 12/37], respectively, before final normalization.
    qa = np.array([[18 / 19, 1 / 57], [1 / 37, 12 / 37]])
    expected = qa.sum(axis=0) / qa.sum()
    np.testing.assert_allclose(mean, expected, rtol=1e-13, atol=1e-13)
    assert not np.allclose(mean, (qa / qa.sum(axis=1, keepdims=True)).mean(axis=0))
    assert not np.allclose(mean, [0.75, 0.25])  # A raw count pool with PPE correction.


def test_explicit_source_limitations_and_fixed_ppe_bootstrap(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = publication_inputs
    config = PublicationRevealsConfig("synthetic-bp-v1")
    first = run_reveals_multisite(inputs, config, bootstrap_indices=draws())
    second = run_reveals_multisite(
        replace(inputs, ppe_covariance=inputs.ppe_covariance * 10),
        config,
        bootstrap_indices=draws(),
    )
    np.testing.assert_array_equal(first.cover, second.cover)
    np.testing.assert_array_equal(first.standard_error, second.standard_error)
    assert not np.allclose(
        first.site_standard_error["small"], second.site_standard_error["small"]
    )
    assert first.manifest.parameters["known_source_limitations"] == list(
        PUBLICATION_LIMITATIONS
    )
    assert first.manifest.reference_package == "LRA-REVEALS-release.R"
    assert first.manifest.inputs != second.manifest.inputs
    assert not np.allclose(first.deposition["small"], first.deposition["large"])


def test_bootstrap_indices_use_original_available_site_positions(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    inputs = publication_inputs
    invalid = {"recent": np.full((1000, 2), 2)}
    with pytest.raises(ValidationError, match="unavailable or unknown"):
        run_reveals_multisite(
            inputs,
            PublicationRevealsConfig("synthetic-bp-v1"),
            bootstrap_indices=invalid,
        )
    with pytest.raises(ValidationError, match="exactly"):
        run_reveals_multisite(
            inputs, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices={}
        )


def test_missing_bin_is_masked_and_bundle_preserves_support(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    inputs = publication_inputs
    extended = replace(
        inputs,
        bin_ids=("recent", "absent"),
        counts=np.concatenate(
            [inputs.counts, np.full_like(inputs.counts, np.nan)], axis=1
        ),
        availability=np.array([[True, False], [True, False]]),
        basin_radius_m=np.array([[25.0, np.nan], [100.0, np.nan]]),
        basin_type=np.array([["peatland", None], ["lake", None]], dtype=object),
        bin_bounds_bp=np.array([[0.0, 100.0], [100.0, 350.0]]),
    )
    result = run_reveals_multisite(
        extended, PublicationRevealsConfig("synthetic-bp-v1"), bootstrap_indices=draws()
    )
    assert result.cover.loc["absent"].isna().all()
    assert result.site_count.loc["absent"] == 0
    assert {"bin_id": "absent", "reason_code": "no_site_support"} in result.diagnostics
    result.write(tmp_path)
    assert (tmp_path / "availability.csv").is_file()
    assert (tmp_path / "bootstrap-indices.json").is_file()
    assert (tmp_path / "checksums.json").is_file()
    assert set(result.regional_cover_draws) == {"recent"}
    assert result.regional_cover_draws["recent"].shape == (1000, 3)


def test_multisite_draws_follow_original_site_indices_and_bundle_checksums(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    supplied = draws()
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=supplied,
    )
    values = result.regional_cover_draws["recent"]
    assert values.shape == (1000, len(publication_inputs.taxon_ids))
    assert not values.flags.writeable
    np.testing.assert_allclose(values.sum(axis=1), 1, rtol=0, atol=1e-14)
    corrected = np.stack(
        [
            publication_inputs.counts[position, 0]
            / result.deposition[site_id].loc["recent"].to_numpy()
            for position, site_id in enumerate(publication_inputs.site_ids)
        ]
    )
    for draw_index in (0, 1, 2, 3):
        pooled = corrected[supplied["recent"][draw_index]].sum(axis=0)
        expected = pooled / publication_inputs.ppe
        expected /= expected.sum()
        np.testing.assert_allclose(values[draw_index], expected, rtol=1e-13, atol=1e-13)
    result.write(tmp_path)
    draw_index = json.loads(
        (tmp_path / "regional-cover-draws" / "index.json").read_text()
    )
    assert draw_index == [
        {
            "bin_id": "recent",
            "path": "bin-0.csv",
            "draw_index_base": 0,
            "draw_count": 1000,
            "taxon_ids": ["A", "B", "C"],
        }
    ]
    draw_file = tmp_path / "regional-cover-draws" / "bin-0.csv"
    saved = pd.read_csv(draw_file, index_col="draw_index")
    assert saved.index.tolist() == list(range(1000))
    assert saved.columns.tolist() == list(publication_inputs.taxon_ids)
    np.testing.assert_allclose(saved.to_numpy(), values, rtol=0, atol=2e-16)
    checksums = json.loads((tmp_path / "checksums.json").read_text())
    for relative in (
        "regional-cover-draws/index.json",
        "regional-cover-draws/bin-0.csv",
    ):
        path = tmp_path / relative
        assert checksums[relative]["bytes"] == path.stat().st_size
        assert (
            checksums[relative]["sha256"]
            == hashlib.sha256(path.read_bytes()).hexdigest()
        )


@pytest.mark.parametrize("changed_site", [1, 99])
def test_changed_bootstrap_indices_cannot_be_published_with_stale_manifest(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path, changed_site: int
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    changed = result.bootstrap_indices["recent"].copy()
    changed[0, 0] = changed_site
    result.bootstrap_indices = {"recent": changed}
    destination = tmp_path / "changed"
    with pytest.raises(ValueError, match="bootstrap.*manifest"):
        result.write(destination)
    assert not destination.exists()


def test_bootstrap_serialization_uses_the_snapshot_checked_against_manifest(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    original = publication._write_multisite_files

    def mutate(
        source: MultisiteRevealsResult,
        destination: Path,
        bins: list[tuple[int, str, np.ndarray]],
        captured: dict[str, np.ndarray],
        diagnostics_bytes: bytes,
    ) -> None:
        changed = result.bootstrap_indices["recent"].copy()
        changed[0, 0] = 99
        result.bootstrap_indices = {"recent": changed}
        original(source, destination, bins, captured, diagnostics_bytes)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    with pytest.raises(ValueError, match="changed during publication"):
        result.write(tmp_path / "captured")
    assert not (tmp_path / "captured").exists()


def test_bootstrap_snapshot_refuses_oversized_input_before_publication(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    monkeypatch.setattr(publication, "MAX_BOOTSTRAP_INDEX_ENTRIES", 1999)
    destination = tmp_path / "oversized"
    with pytest.raises(ValueError, match="snapshot resource limit"):
        result.write(destination)
    assert not destination.exists()


def test_masked_bootstrap_indices_are_not_silently_unmasked(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    mask = np.zeros(result.bootstrap_indices["recent"].shape, dtype=bool)
    mask[0, 0] = True
    masked = np.ma.array(result.bootstrap_indices["recent"], mask=mask)
    result.bootstrap_indices = {"recent": masked}
    destination = tmp_path / "masked"
    with pytest.raises(ValueError, match="masked"):
        result.write(destination)
    assert not destination.exists()


@pytest.mark.parametrize("change", ["nonfinite", "closed"])
def test_published_reader_uses_draws_captured_before_external_mutation(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    writable = result.regional_cover_draws["recent"].copy()
    result.regional_cover_draws = {"recent": writable}
    original = publication._write_multisite_files

    def mutate(
        source: MultisiteRevealsResult,
        destination: Path,
        bins: list[tuple[int, str, np.ndarray]],
        captured: dict[str, np.ndarray],
        diagnostics_bytes: bytes,
    ) -> None:
        writable[0] = [float("nan"), 0, 1] if change == "nonfinite" else [1, 0, 0]
        original(source, destination, bins, captured, diagnostics_bytes)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    with pytest.raises(ValueError, match="changed during publication"):
        result.write(tmp_path / "captured-draws")
    assert not (tmp_path / "captured-draws").exists()


def test_draw_snapshot_refuses_mask_and_resource_excess(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    values = result.regional_cover_draws["recent"]
    mask = np.zeros(values.shape, dtype=bool)
    mask[0, 0] = True
    result.regional_cover_draws = {"recent": np.ma.array(values, mask=mask)}
    with pytest.raises(ValueError, match="masked"):
        result.write(tmp_path / "masked-draws")
    result.regional_cover_draws = {"recent": values}
    monkeypatch.setattr(publication, "MAX_REGIONAL_DRAW_VALUES", 2999)
    with pytest.raises(ValueError, match="draw.*resource limit"):
        result.write(tmp_path / "oversized-draws")


@pytest.mark.parametrize("dtype", [np.uint64, np.int64])
def test_integer_overflow_cannot_make_noncomposition_look_closed(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path, dtype: type[Any]
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    values = np.zeros((1000, 3), dtype=dtype)
    values[:, 0] = 1
    maximum = np.iinfo(dtype).max
    values[0] = [maximum, 2, 0] if dtype is np.uint64 else [maximum, maximum, 3]
    result.regional_cover_draws = {"recent": values}
    destination = tmp_path / "integer-overflow"
    with pytest.raises(ValueError, match="closed finite"):
        result.write(destination)
    assert not destination.exists()


@pytest.mark.parametrize("dtype", [np.uint64, np.int64, np.float64])
def test_closed_numeric_draws_remain_supported(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path, dtype: type[Any]
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    values = np.zeros((1000, 3), dtype=dtype)
    values[:, 0] = 1
    result.regional_cover_draws = {"recent": values}
    from bijux_pollenomics_lra.outputs.publication import _validate_draw_csv

    destination = tmp_path / "numeric.csv"
    pd.DataFrame(values, columns=result.taxon_ids).to_csv(
        destination, index_label="draw_index"
    )
    assert _validate_draw_csv(destination, result.taxon_ids)
    with pytest.raises(ValueError, match="content.*changed"):
        result.write(tmp_path / "mutated")


@pytest.mark.parametrize(
    "row,valid", [([0.5, 0.5, 1e-8], False), ([0.2, 0.3, 0.5], True)]
)
def test_float32_draw_closure_matches_serialized_reader_values(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    row: list[float],
    valid: bool,
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    result.regional_cover_draws = {
        "recent": np.tile(np.array(row, dtype=np.float32), (1000, 1))
    }
    from bijux_pollenomics_lra.outputs.publication import _validate_draw_csv

    destination = tmp_path / "float32.csv"
    pd.DataFrame(
        result.regional_cover_draws["recent"], columns=result.taxon_ids
    ).to_csv(destination, index_label="draw_index")
    if not valid:
        with pytest.raises(ValueError, match="closed finite"):
            _validate_draw_csv(destination, result.taxon_ids)
    else:
        assert _validate_draw_csv(destination, result.taxon_ids)
    with pytest.raises(ValueError, match="content.*changed"):
        result.write(tmp_path / "mutated")


def test_staged_draw_change_before_checksums_is_refused(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication
    from bijux_pollenomics_lra.outputs.checksums import _write_checksum_manifest

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    original = _write_checksum_manifest

    def mutate(destination: Path) -> None:
        path = destination / "regional-cover-draws" / "bin-0.csv"
        lines = path.read_text().splitlines()
        lines[1] = "0,1,0,0"
        path.write_text("\n".join(lines) + "\n")
        original(destination)

    monkeypatch.setattr(publication, "_write_checksum_manifest", mutate)
    destination = tmp_path / "changed-after-validation"
    with pytest.raises(ValueError, match="[Vv]alidated.*draw|Staged multisite files"):
        result.write(destination)
    assert not destination.exists()


def test_malformed_multisite_draws_are_refused_before_writing(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    malformed = np.array(result.regional_cover_draws["recent"], copy=True)
    malformed[0, 0] = np.nan
    for mapping in ({}, {"recent": malformed}):
        destination = tmp_path / f"refused-{len(list(tmp_path.iterdir()))}"
        with pytest.raises(ValueError, match="Regional cover draws"):
            replace(result, regional_cover_draws=mapping).write(destination)
        assert not destination.exists()
    reordered = tmp_path / "reordered"
    with pytest.raises(ValueError, match="Regional cover axes"):
        replace(result, cover=result.cover.iloc[:, ::-1]).write(reordered)
    assert not reordered.exists()


@pytest.mark.parametrize(
    "field",
    [
        "standard_error",
        "site_count",
        "availability",
        "site_cover",
        "site_standard_error",
        "deposition",
        "site_cover_keys",
    ],
)
def test_relabelled_multisite_result_tables_are_refused_before_writing(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path, field: str
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    if field == "site_count":
        changed_result = replace(
            result, site_count=result.site_count.rename(index={"recent": "wrong"})
        )
    elif field == "availability":
        changed_result = replace(
            result, availability=result.availability.rename(index={"recent": "wrong"})
        )
    elif field == "standard_error":
        changed_result = replace(
            result, standard_error=result.standard_error.rename(columns={"A": "wrong"})
        )
    elif field == "site_cover_keys":
        changed = dict(result.site_cover)
        changed["wrong"] = changed.pop("small")
        changed_result = replace(result, site_cover=changed)
    elif field == "site_cover":
        changed = dict(result.site_cover)
        changed["small"] = changed["small"].rename(columns={"A": "wrong"})
        changed_result = replace(result, site_cover=changed)
    elif field == "site_standard_error":
        changed = dict(result.site_standard_error)
        changed["small"] = changed["small"].rename(columns={"A": "wrong"})
        changed_result = replace(result, site_standard_error=changed)
    else:
        assert field == "deposition"
        changed = dict(result.deposition)
        changed["small"] = changed["small"].rename(columns={"A": "wrong"})
        changed_result = replace(result, deposition=changed)
    destination = tmp_path / field
    with pytest.raises(ValueError, match="axes|bins|sites"):
        changed_result.write(destination)
    assert not destination.exists()


def test_coordinated_site_relabel_cannot_rewrite_source_identity(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    relabelled = replace(
        result,
        availability=result.availability.rename(columns={"small": "fabricated"}),
        site_cover={
            "fabricated": result.site_cover["small"],
            "large": result.site_cover["large"],
        },
        site_standard_error={
            "fabricated": result.site_standard_error["small"],
            "large": result.site_standard_error["large"],
        },
        deposition={
            "fabricated": result.deposition["small"],
            "large": result.deposition["large"],
        },
    )
    assert relabelled.manifest.inputs == result.manifest.inputs
    assert relabelled.site_ids == publication_inputs.site_ids
    destination = tmp_path / "fabricated"
    with pytest.raises(ValueError, match="Availability axes"):
        relabelled.write(destination)
    assert not destination.exists()


def test_replacing_result_ids_and_tables_cannot_leave_stale_source_manifest(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    assert result.manifest.parameters["source_axes"] == {
        "site_ids": list(publication_inputs.site_ids),
        "bin_ids": list(publication_inputs.bin_ids),
        "taxon_ids": list(publication_inputs.taxon_ids),
    }
    assert result.manifest.inputs["source_axes"] == sha256_object(
        result.manifest.parameters["source_axes"]
    )
    replaced = replace(
        result,
        site_ids=("fabricated", "large"),
        availability=result.availability.rename(columns={"small": "fabricated"}),
        site_cover={
            "fabricated": result.site_cover["small"],
            "large": result.site_cover["large"],
        },
        site_standard_error={
            "fabricated": result.site_standard_error["small"],
            "large": result.site_standard_error["large"],
        },
        deposition={
            "fabricated": result.deposition["small"],
            "large": result.deposition["large"],
        },
    )
    destination = tmp_path / "stale-manifest"
    with pytest.raises(ValueError, match="source axes in the scientific manifest"):
        replaced.write(destination)
    assert not destination.exists()
    forged_parameters = dict(result.manifest.parameters)
    forged_parameters["source_axes"] = {
        "site_ids": ["fabricated", "large"],
        "bin_ids": list(publication_inputs.bin_ids),
        "taxon_ids": list(publication_inputs.taxon_ids),
    }
    coordinated_relabel = replace(
        replaced, manifest=replace(result.manifest, parameters=forged_parameters)
    )
    destination = tmp_path / "forged-parameters"
    with pytest.raises(ValueError, match="hashed source axes"):
        coordinated_relabel.write(destination)
    assert not destination.exists()


def test_published_draw_bin_retains_typed_bp_bounds_and_refuses_relabel(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    assert result.bin_bounds_bp == ((0.0, 100.0),)
    assert result.manifest.parameters["bin_bounds_bp"] == [[0.0, 100.0]]
    result.write(tmp_path / "valid")
    published = json.loads((tmp_path / "valid" / "run-manifest.json").read_text())
    assert published["parameters"]["bin_bounds_bp"] == [[0.0, 100.0]]
    with pytest.raises(ValueError, match="BP bin bounds"):
        replace(result, bin_bounds_bp=((10.0, 100.0),)).write(tmp_path / "changed")
    assert not (tmp_path / "changed").exists()
    with pytest.raises(ValueError, match="BP bin bounds"):
        replace(result, bin_bounds_bp=((100.0, 0.0),)).write(tmp_path / "reversed")
    assert not (tmp_path / "reversed").exists()
    forged_parameters = dict(result.manifest.parameters)
    forged_parameters["bin_bounds_bp"] = [[10.0, 110.0]]
    coordinated_relabel = replace(
        result,
        bin_bounds_bp=((10.0, 110.0),),
        manifest=replace(result.manifest, parameters=forged_parameters),
    )
    with pytest.raises(ValueError, match="BP bin bounds"):
        coordinated_relabel.write(tmp_path / "coordinated")
    assert not (tmp_path / "coordinated").exists()


def test_existing_multisite_bundle_is_preserved_when_support_changes(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    multi = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    destination = tmp_path / "bundle"
    multi.write(destination)
    original_checksums = (destination / "checksums.json").read_bytes()
    single_inputs = replace(
        publication_inputs,
        site_ids=("small",),
        counts=publication_inputs.counts[:1],
        availability=publication_inputs.availability[:1],
        basin_radius_m=publication_inputs.basin_radius_m[:1],
        basin_type=publication_inputs.basin_type[:1],
    )
    single = run_reveals_multisite(
        single_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices={},
    )
    with pytest.raises(FileExistsError, match="existing bundle"):
        single.write(destination)
    assert (destination / "checksums.json").read_bytes() == original_checksums
    assert (destination / "regional-cover-draws" / "bin-0.csv").is_file()
    new_destination = tmp_path / "single"
    single.write(new_destination)
    assert (
        json.loads(
            (new_destination / "regional-cover-draws" / "index.json").read_text()
        )
        == []
    )
    assert not (new_destination / "regional-cover-draws" / "bin-0.csv").exists()


def test_parameter_identity_cannot_be_relabelled_before_publication(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    with pytest.raises(AttributeError, match="cannot be replaced"):
        result.regional_parameter_sha256 = "0" * 64
    with pytest.raises(AttributeError, match="cannot be deleted"):
        del result.regional_parameter_sha256
    parameters = result.manifest.as_dict()["parameters"]
    parameters["regional_parameter_identity"]["sha256"] = "0" * 64
    result.manifest = replace(result.manifest, parameters=parameters)
    with pytest.raises(ValueError, match="Regional parameter identity differs"):
        result.write(tmp_path / "relabelled")
    assert not (tmp_path / "relabelled").exists()


def test_parameter_identity_mutated_during_staged_write_is_refused(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_lra.outputs import publication

    result = run_reveals_multisite(
        publication_inputs,
        PublicationRevealsConfig("synthetic-bp-v1"),
        bootstrap_indices=draws(),
    )
    original = publication._write_multisite_files

    def mutate(source: MultisiteRevealsResult, *args: Any) -> None:
        parameters = source.manifest.as_dict()["parameters"]
        parameters["regional_parameter_identity"]["sha256"] = "0" * 64
        source.manifest = replace(source.manifest, parameters=parameters)
        original(source, *args)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    with pytest.raises(
        ValueError, match="Published regional parameter identity differs"
    ):
        result.write(tmp_path / "relabelled-during-write")
    assert not (tmp_path / "relabelled-during-write").exists()
