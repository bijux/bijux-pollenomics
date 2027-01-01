"""Keep labelled REVEALS repeats paired within each pollen sample."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import RevealsConfig, ValidationError, run_reveals
from bijux_pollenomics_lra.resources.examples import load_love_example


def inputs() -> tuple[
    pd.DataFrame, pd.DataFrame, RevealsConfig, list[pd.DataFrame], list[pd.DataFrame]
]:
    _, pollen, values, _ = load_love_example()
    pollen = pd.concat([pollen.iloc[:1], pollen.iloc[:1]], ignore_index=True)
    taxa = list(pollen.columns[1:])
    base = np.arange(1, 1 + len(taxa), dtype=float)
    counts = [
        pd.DataFrame(
            [base, base[::-1], np.ones(len(taxa))],
            columns=taxa,
            index=[f"{site}-{i}" for i in range(3)],
        )
        for site in ("a", "b")
    ]
    ppe = [
        pd.DataFrame(
            [base, np.ones(len(taxa)), base[::-1]],
            columns=taxa,
            index=[f"{site}-{i}" for i in range(3)],
        )
        for site in ("a", "b")
    ]
    config = RevealsConfig(
        "lake", 300, iterations=3, stochastic=False, retain_samples=True
    )
    return pollen, values["ppes"], config, counts, ppe


@pytest.mark.parametrize("precision", ["disqover-rounded-v1", "unrounded-v1"])
def test_labelled_repeat_order_and_positional_mode(precision: str) -> None:
    pollen, params, config, counts, ppe = inputs()
    config = replace(config, draw_precision=precision)
    original = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    assert original.manifest.parameters["repeat_pairing"] == "labelled-ordered-v1"
    typed = original.manifest.parameters["typed_input_identity"]
    assert {"captured_ppe_draws", "captured_pollen_draws"}.issubset(typed["digests"])
    with pytest.raises(ValidationError, match="repeat labels or order"):
        run_reveals(
            pollen,
            params,
            config,
            pollen_draws=counts,
            ppe_draws=[ppe[0].iloc[::-1], ppe[1]],
        )
    joint = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=[frame.iloc[::-1] for frame in counts],
        ppe_draws=[frame.iloc[::-1] for frame in ppe],
    )
    assert original.samples is not None and joint.samples is not None
    np.testing.assert_array_equal(original.samples[:, ::-1, :], joint.samples)
    positional = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=np.stack(counts),
        ppe_draws=np.stack(ppe),
        repeat_pairing_mode="positional",
    )
    assert positional.manifest.parameters["repeat_pairing"] == "positional-v1"
    np.testing.assert_array_equal(original.samples, positional.samples)


@pytest.mark.parametrize("precision", ["disqover-rounded-v1", "unrounded-v1"])
@pytest.mark.parametrize(
    "case", ["duplicate", "missing", "disjoint", "cross-sample", "mixed"]
)
def test_ambiguous_repeat_identity_is_refused(case: str, precision: str) -> None:
    pollen, params, config, counts, ppe = inputs()
    config = replace(config, draw_precision=precision)
    if case == "duplicate":
        ppe[0].index = ["a-0", "a-0", "a-2"]
    elif case == "missing":
        ppe[0].index = ["a-0", None, "a-2"]
    elif case == "disjoint":
        ppe[0].index = ["x-0", "x-1", "x-2"]
    elif case == "cross-sample":
        ppe = ppe[::-1]
    else:
        ppe = np.stack(ppe)  # type: ignore[assignment]
    with pytest.raises(ValidationError, match="repeat"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


@pytest.mark.parametrize("other", [[True, "x", "y"], [1.0, "x", "y"]])
def test_typed_repeat_keys_do_not_collapse(other: list[object]) -> None:
    pollen, params, config, counts, ppe = inputs()
    counts[0].index = pd.Index([1, "x", "y"], dtype=object)
    ppe[0].index = pd.Index(other, dtype=object)
    assert counts[0].index.identical(ppe[0].index)
    with pytest.raises(ValidationError, match="repeat labels or order"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


def test_repeat_index_name_is_part_of_the_identity() -> None:
    pollen, params, config, counts, ppe = inputs()
    counts[0].index.name = "repeat"
    ppe[0].index.name = "different_namespace"
    with pytest.raises(ValidationError, match="repeat labels or order"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


@pytest.mark.parametrize("draw_name", ["pollen_draws", "ppe_draws"])
def test_single_sided_labelled_draws_keep_existing_behavior(draw_name: str) -> None:
    pollen, params, config, counts, ppe = inputs()
    selected = counts if draw_name == "pollen_draws" else ppe
    selected[0].index = ["duplicate", "duplicate", "missing-other-owner"]
    result = (
        run_reveals(pollen, params, config, pollen_draws=selected)
        if draw_name == "pollen_draws"
        else run_reveals(pollen, params, config, ppe_draws=selected)
    )
    assert result.samples is not None
    assert "repeat_pairing" not in result.manifest.parameters


def test_repeat_index_class_is_part_of_identity() -> None:
    pollen, params, config, counts, ppe = inputs()
    counts[0].index = pd.RangeIndex(3, name="repeat")
    ppe[0].index = pd.Index([0, 1, 2], dtype="int64", name="repeat")
    assert counts[0].index.equals(ppe[0].index)
    with pytest.raises(ValidationError, match="repeat labels or order"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


@pytest.mark.parametrize("draw_name", ["pollen_draws", "ppe_draws"])
def test_mixed_sample_containers_refuse_discarding_labels(draw_name: str) -> None:
    pollen, params, config, counts, ppe = inputs()
    if draw_name == "pollen_draws":
        count_value: object = [counts[0], counts[1].to_numpy()]
        ppe_value: object = ppe
    else:
        count_value = counts
        ppe_value = [ppe[0], ppe[1].to_numpy()]
    with pytest.raises(ValidationError, match="do not mix"):
        run_reveals(
            pollen, params, config, pollen_draws=count_value, ppe_draws=ppe_value
        )


def test_paired_repeat_index_with_unsupported_type_is_refused() -> None:
    pollen, params, config, counts, ppe = inputs()
    dates = pd.date_range("2020-01-01", periods=3)
    counts[0].index = dates
    ppe[0].index = dates
    with pytest.raises(ValidationError, match="type or metadata is unsupported"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


@pytest.mark.parametrize("reject", [False, True])
def test_paired_calls_preserve_borrowed_frames(reject: bool) -> None:
    pollen, params, config, counts, ppe = inputs()
    if reject:
        ppe[0].index = ppe[0].index[::-1]
        ppe[0].attrs["owner"] = "caller"
    before_counts = [frame.copy(deep=True) for frame in counts]
    before_ppe = [frame.copy(deep=True) for frame in ppe]
    if reject:
        with pytest.raises(ValidationError, match="repeat"):
            run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    else:
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    for actual, before in zip(counts + ppe, before_counts + before_ppe, strict=True):
        pd.testing.assert_frame_equal(
            actual,
            before,
            check_dtype=True,
            check_index_type=True,
            check_column_type=True,
            check_names=True,
        )
        assert actual.attrs == before.attrs


def test_paired_frame_attrs_preserve_explicit_identity_refusal() -> None:
    pollen, params, config, counts, ppe = inputs()
    ppe[0].attrs["owner"] = "caller"
    before = ppe[0].copy(deep=True)
    result = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    typed = result.manifest.parameters["typed_input_identity"]
    assert "ppe_draws" not in typed["digests"]
    assert "ppe_draws" in typed["refusals"]
    assert "not captured" in typed["refusals"]["ppe_draws"]
    assert ppe[0].attrs == before.attrs
    pd.testing.assert_frame_equal(ppe[0], before)


def test_axis_receipt_distinguishes_typed_keys_even_with_attrs_refusal() -> None:
    from hashlib import sha256

    from bijux_pollenomics_lra.provenance.typed_identity import (
        TYPED_IDENTITY_VERSION,
        typed_axis_canonical_json,
    )

    pollen, params, config, counts, ppe = inputs()
    axes = []
    for key in (1, True, 1.0):
        counts[0].index = pd.Index([key, "x", "y"], dtype=object, name="repeat")
        ppe[0].index = counts[0].index.copy()
        ppe[0].attrs["owner"] = "caller"
        result = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
        parameters = result.manifest.as_dict()["parameters"]
        assert "ppe_draws" in parameters["typed_input_identity"]["refusals"]
        assert "captured_ppe_draws" in parameters["typed_input_identity"]["digests"]
        assert parameters["paired_draw_capture"]["excluded_metadata"] == [
            "dataframe-attrs"
        ]
        receipt = parameters["repeat_axis_identity"]
        assert receipt["typed_identity_version"] == TYPED_IDENTITY_VERSION
        assert receipt["algorithm"] == "sha256"
        assert len(receipt["sample_ordered_sha256"]) == len(pollen)
        expected = sha256(
            typed_axis_canonical_json(counts[0].index).encode()
        ).hexdigest()
        assert receipt["sample_ordered_sha256"][0] == expected
        axes.append(expected)
    assert len(set(axes)) == 3


def test_labelled_axis_receipt_survives_result_writer(tmp_path: Path) -> None:
    import json

    pollen, params, config, counts, ppe = inputs()
    result = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    output = result.write(tmp_path / "product")
    saved = json.loads((output / "run_manifest.json").read_bytes())
    assert saved["parameters"]["repeat_pairing"] == "labelled-ordered-v1"
    assert (
        saved["parameters"]["repeat_axis_identity"]
        == result.manifest.as_dict()["parameters"]["repeat_axis_identity"]
    )


def test_repeat_axis_receipt_follows_sample_order() -> None:
    pollen, params, config, counts, ppe = inputs()
    first = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    reversed_result = run_reveals(
        pollen.iloc[::-1],
        params,
        config,
        pollen_draws=counts[::-1],
        ppe_draws=ppe[::-1],
    )
    before = first.manifest.parameters["repeat_axis_identity"]["sample_ordered_sha256"]
    after = reversed_result.manifest.parameters["repeat_axis_identity"][
        "sample_ordered_sha256"
    ]
    assert len(before) == 2 and before[0] != before[1]
    assert after == before[::-1]


@pytest.mark.parametrize("with_attrs", [False, True])
def test_labelled_capture_binds_values_used_despite_later_caller_mutation(
    monkeypatch: pytest.MonkeyPatch,
    with_attrs: bool,
) -> None:
    from bijux_pollenomics_lra.reconstruction.regional import _reconstruct_frame
    import bijux_pollenomics_lra.workflows.regional as owner

    pollen, params, config, counts, ppe = inputs()
    if with_attrs:
        ppe[0].attrs["unrepresentable"] = object()
    baseline = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    original = _reconstruct_frame

    def mutate_caller(*args: object, **kwargs: object) -> object:
        counts[0].iat[0, 0] = 201.0
        ppe[0].iat[0, 0] = 101.0
        counts[0].index = ["changed-0", "changed-1", "changed-2"]
        ppe[0].index = counts[0].index.copy()
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(owner, "_reconstruct_frame", mutate_caller)
    result = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    np.testing.assert_array_equal(result.samples, baseline.samples)
    assert (
        result.manifest.parameters["paired_draw_capture"]
        == baseline.manifest.parameters["paired_draw_capture"]
    )
    assert (
        result.manifest.parameters["repeat_axis_identity"]
        == baseline.manifest.parameters["repeat_axis_identity"]
    )
    assert (
        result.manifest.inputs["captured_ppe_draws"]
        == baseline.manifest.inputs["captured_ppe_draws"]
    )
    assert (
        result.manifest.inputs["captured_pollen_draws"]
        == baseline.manifest.inputs["captured_pollen_draws"]
    )
    assert (
        result.manifest.parameters["typed_input_identity"]["digests"][
            "captured_pollen_draws"
        ]
        == baseline.manifest.parameters["typed_input_identity"]["digests"][
            "captured_pollen_draws"
        ]
    )


def test_labelled_capture_digest_tracks_values_and_sample_order() -> None:
    pollen, params, config, counts, ppe = inputs()
    baseline = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    changed = [frame.copy() for frame in ppe]
    changed[0].iat[0, 0] = 2.0
    revised = run_reveals(
        pollen, params, config, pollen_draws=counts, ppe_draws=changed
    )
    assert (
        baseline.manifest.parameters["paired_draw_capture"]
        != revised.manifest.parameters["paired_draw_capture"]
    )
    swapped = run_reveals(
        pollen.iloc[::-1],
        params,
        config,
        pollen_draws=counts[::-1],
        ppe_draws=ppe[::-1],
    )
    assert (
        baseline.manifest.parameters["paired_draw_capture"]
        != swapped.manifest.parameters["paired_draw_capture"]
    )


def test_labelled_capture_refuses_inexact_integer_before_float_promotion() -> None:
    pollen, params, config, counts, ppe = inputs()
    counts[0] = counts[0].astype(object)
    counts[0].iloc[0, 0] = 9007199254740993
    with pytest.raises(ValidationError, match="integer"):
        run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)


def test_positional_pair_requires_explicit_mode_and_captures_consumed_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import bijux_pollenomics_lra.workflows.regional as owner

    pollen, params, config, counts, ppe = inputs()
    count_values, ppe_values = np.stack(counts), np.stack(ppe)
    with pytest.raises(ValidationError, match="explicit positional"):
        run_reveals(
            pollen, params, config, pollen_draws=count_values, ppe_draws=ppe_values
        )
    expected = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=count_values,
        ppe_draws=ppe_values,
        repeat_pairing_mode="positional",
    )
    from bijux_pollenomics_lra.reconstruction.regional import _reconstruct_frame

    original = _reconstruct_frame

    def mutate_after_reconstruction(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)  # type: ignore[arg-type]
        count_values[0, 0, 0] += 9
        ppe_values[0, 0, 0] += 9
        return result

    monkeypatch.setattr(owner, "_reconstruct_frame", mutate_after_reconstruction)
    actual = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=count_values,
        ppe_draws=ppe_values,
        repeat_pairing_mode="positional",
    )
    np.testing.assert_array_equal(actual.samples, expected.samples)
    assert actual.manifest.inputs["ppe_draws"] == expected.manifest.inputs["ppe_draws"]
    assert (
        actual.manifest.inputs["pollen_draws"]
        == expected.manifest.inputs["pollen_draws"]
    )
    assert (
        actual.manifest.parameters["paired_draw_capture"]
        == expected.manifest.parameters["paired_draw_capture"]
    )


def test_sample_coordinate_receipt_uses_captured_frame(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import bijux_pollenomics_lra.workflows.regional as owner

    pollen, params, config, counts, ppe = inputs()
    expected = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    from bijux_pollenomics_lra.reconstruction.regional import _reconstruct_frame

    original = _reconstruct_frame

    def mutate_after_reconstruction(*args: object, **kwargs: object) -> object:
        result = original(*args, **kwargs)  # type: ignore[arg-type]
        pollen.iat[0, 0] = 987654.0
        return result

    monkeypatch.setattr(owner, "_reconstruct_frame", mutate_after_reconstruction)
    actual = run_reveals(pollen, params, config, pollen_draws=counts, ppe_draws=ppe)
    assert actual.manifest.inputs["pollen"] == expected.manifest.inputs["pollen"]
    assert (
        actual.manifest.parameters["paired_draw_capture"]
        == expected.manifest.parameters["paired_draw_capture"]
    )
    pd.testing.assert_frame_equal(actual.table, expected.table)


def test_positional_object_arrays_preserve_valid_values_and_refuse_inexact_counts() -> (
    None
):
    pollen, params, config, counts, ppe = inputs()
    count_values = np.stack(counts).astype(object)
    ppe_values = np.stack(ppe).astype(object)
    result = run_reveals(
        pollen,
        params,
        config,
        pollen_draws=count_values,
        ppe_draws=ppe_values,
        repeat_pairing_mode="positional",
    )
    assert result.samples is not None
    count_values[0, 0, 0] = 9007199254740993
    with pytest.raises(ValidationError, match="integer"):
        run_reveals(
            pollen,
            params,
            config,
            pollen_draws=count_values,
            ppe_draws=ppe_values,
            repeat_pairing_mode="positional",
        )


def test_string_backends_preserve_repeat_identity_and_refusal() -> None:
    pytest.importorskip("pyarrow")
    results = []
    for storage in ("python", "pyarrow"):
        pollen, params, config, counts, ppe = inputs()
        for frame in [pollen, params, *counts, *ppe]:
            frame.columns = pd.Index(frame.columns, dtype=f"string[{storage}]")
        for frame in [*counts, *ppe]:
            frame.index = pd.Index(frame.index, dtype=f"string[{storage}]")
        result = run_reveals(
            pollen,
            params,
            config,
            pollen_draws=counts,
            ppe_draws=ppe,
        )
        results.append(result)
        with pytest.raises(ValidationError, match="repeat labels or order"):
            run_reveals(
                pollen,
                params,
                config,
                pollen_draws=counts,
                ppe_draws=[ppe[0].iloc[::-1], ppe[1]],
            )
    np.testing.assert_array_equal(results[0].samples, results[1].samples)
    assert (
        results[0].manifest.parameters["typed_input_identity"]
        == results[1].manifest.parameters["typed_input_identity"]
    )


def test_snapshot_string_backends_preserve_reveals_values_and_identity() -> None:
    pytest.importorskip("pyarrow")
    results = []
    for storage in ("python", "pyarrow"):
        pollen, params, config, _, _ = inputs()
        for frame in (pollen, params):
            frame.columns = pd.Index(frame.columns, dtype=f"string[{storage}]")
        results.append(run_reveals(pollen, params, config, input_ownership="snapshot"))
    np.testing.assert_array_equal(results[0].samples, results[1].samples)
    assert (
        results[0].manifest.parameters["typed_input_identity"]
        == results[1].manifest.parameters["typed_input_identity"]
    )
