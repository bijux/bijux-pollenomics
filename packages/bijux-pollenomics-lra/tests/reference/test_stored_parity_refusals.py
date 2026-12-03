"""A stored-fit parity pass must include the complete finite comparison."""

from dataclasses import replace
import json
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ParityError

from .lra_oracle import stored


def test_report_identifies_unverified_archive_to_bundle_derivation(
    tmp_path: Path,
) -> None:
    output = stored.run_stored_parity().write(tmp_path / "report.json")
    report = json.loads(output.read_text())
    assert report["scope"][0] == (
        "evaluation of 45 curves in the adopted stored LSM model bundle"
    )
    assert report["source_archive_provenance"] == (
        "declared reference only; derivation of the stored model bundle "
        "from this archive has not been verified"
    )
    assert (
        "derivation of the stored model bundle from the reference archive"
        in report["excluded_claims"]
    )
    assert "live execution of the R package" in report["excluded_claims"]


def test_model_bundle_pin_matches_adoption_record(project_root: Path) -> None:
    manifest = json.loads((project_root / "docs/adoption-manifest.json").read_text())
    entries = [
        entry
        for entry in manifest["files"]
        if entry["source"] == "src/bijux_pollenomics_lra/data/lsm_models.npz"
    ]
    assert len(entries) == 1
    assert entries[0]["sha256"] == stored._STORED_MODEL_BUNDLE_SHA256


def test_in_place_cached_model_mutation_is_refused() -> None:
    data = stored._lsm_data()
    values = data["lsm_unstable_1_r_fitted"]
    original = values[0].copy()
    try:
        values[0] += 1e-15
        with pytest.raises(ParityError, match="identity"):
            stored.run_stored_parity()
    finally:
        values[0] = original


@pytest.mark.parametrize("change", ["duplicate_model", "finite_reference"])
def test_altered_finite_stored_evidence_is_refused(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    data = dict(stored._lsm_data())
    if change == "duplicate_model":
        for field in stored._SOURCE_SHAPES:
            data[f"lsm_unstable_2_{field}"] = data[f"lsm_unstable_1_{field}"].copy()
    else:
        key = "lsm_unstable_1_r_fitted"
        data[key] = data[key].copy()
        data[key][0] += 1e-15
    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    with pytest.raises(ParityError, match="identity"):
        stored.run_stored_parity()


def test_altered_bundle_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    class AlteredResource:
        def joinpath(self, *_parts: str) -> "AlteredResource":
            return self

        def read_bytes(self) -> bytes:
            return b"altered model bundle"

    monkeypatch.setattr(stored, "files", lambda _package: AlteredResource())
    with pytest.raises(ParityError, match="bundle identity"):
        stored.run_stored_parity()


@pytest.mark.parametrize(
    "value", [True, -1, float("nan"), float("inf"), -float("inf"), np.array([1e-10])]
)
def test_invalid_tolerance_is_refused(value: object) -> None:
    with pytest.raises(ValueError, match="tolerance"):
        stored.run_stored_parity(value)


@pytest.mark.parametrize("change", ["empty", "missing", "wrong_name"])
def test_incomplete_or_wrong_model_population_is_refused(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    data = dict(stored._lsm_data())
    keys = sorted(key for key in data if key.endswith("_r_fitted"))
    if change == "empty":
        data = {}
    else:
        removed = data.pop(keys[0])
        if change == "wrong_name":
            data["unexpected_r_fitted"] = removed
    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    with pytest.raises(ParityError, match="model"):
        stored.run_stored_parity()


@pytest.mark.parametrize(
    "pathology",
    [
        "refit_nan",
        "evaluation_nan",
        "refit_inf",
        "refit_neg_inf",
        "refit_shape",
        "evaluation_shape",
        "refit_integer",
    ],
)
def test_nonfinite_or_broadcastable_prediction_is_refused(
    monkeypatch: pytest.MonkeyPatch, pathology: str
) -> None:
    monkeypatch.setattr(stored, "_verify_source_identity", lambda data: data)
    data = dict(stored._lsm_data())
    for name, value in list(data.items()):
        if name.endswith("_r_fitted"):
            data[name] = np.zeros_like(value)

    class ControlledFit:
        def __init__(self, *_args: object) -> None:
            self.refit = False

        @classmethod
        def fit(cls, *_args: object, **_kwargs: object) -> "ControlledFit":
            result = cls()
            result.refit = True
            return result

        def __call__(self, values: np.ndarray) -> np.ndarray:
            selected = (self.refit and pathology.startswith("refit_")) or (
                not self.refit and pathology.startswith("evaluation_")
            )
            if selected and pathology.endswith("nan"):
                return np.full(values.shape, np.nan, dtype=float)
            if selected and pathology.endswith("inf"):
                return np.full(
                    values.shape,
                    -np.inf if "neg_inf" in pathology else np.inf,
                    dtype=float,
                )
            if selected and pathology.endswith("shape"):
                return np.zeros((values.size, 1))
            if selected and pathology.endswith("integer"):
                return np.zeros(values.shape, dtype=np.int64)
            return np.zeros_like(values, dtype=float)

    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    monkeypatch.setattr(stored, "Loess1D", ControlledFit)
    with pytest.raises(ParityError):
        stored.run_stored_parity()


def test_nonfinite_reference_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stored, "_verify_source_identity", lambda data: data)
    data = dict(stored._lsm_data())
    key = next(key for key in data if key.endswith("_r_fitted"))
    data[key] = data[key].copy()
    data[key][0] = np.nan
    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    with pytest.raises(ParityError):
        stored.run_stored_parity()


@pytest.mark.parametrize("field", ["x", "raw_y", "domain"])
def test_incomplete_source_field_is_refused(
    monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    monkeypatch.setattr(stored, "_verify_source_identity", lambda data: data)
    data = dict(stored._lsm_data())
    name = next(key[: -len("_r_fitted")] for key in data if key.endswith("_r_fitted"))
    data[f"{name}_{field}"] = data[f"{name}_{field}"][:-1]
    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    with pytest.raises(ParityError):
        stored.run_stored_parity()


def test_large_finite_residuals_have_finite_means(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(stored, "_verify_source_identity", lambda data: data)
    data = dict(stored._lsm_data())
    for name, value in list(data.items()):
        if name.endswith("_r_fitted"):
            data[name] = np.zeros_like(value)

    class LargeFit:
        def __init__(self, *_args: object) -> None:
            pass

        @classmethod
        def fit(cls, *_args: object, **_kwargs: object) -> "LargeFit":
            return cls()

        def __call__(self, values: np.ndarray) -> np.ndarray:
            return np.full(values.shape, 1e308, dtype=float)

    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    monkeypatch.setattr(stored, "Loess1D", LargeFit)
    report = stored.run_stored_parity(1e308)
    assert report.status == "passed"
    assert report.evaluation_mean_abs_error == pytest.approx(1e308)
    assert report.refit_mean_abs_error == pytest.approx(1e308)
    report.write(tmp_path / "finite.json")


def test_finite_predictions_with_overflowing_residual_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(stored, "_verify_source_identity", lambda data: data)
    data = dict(stored._lsm_data())
    for name, value in list(data.items()):
        if name.endswith("_r_fitted"):
            data[name] = np.full_like(value, -1e308)

    class LargeFit:
        def __init__(self, *_args: object) -> None:
            pass

        def __call__(self, values: np.ndarray) -> np.ndarray:
            return np.full(values.shape, 1e308, dtype=float)

    monkeypatch.setattr(stored, "_lsm_data", lambda: data)
    monkeypatch.setattr(stored, "Loess1D", LargeFit)
    with pytest.raises(ParityError, match="residual"):
        stored.run_stored_parity()


def test_report_writer_refuses_nonstandard_json(tmp_path: Path) -> None:
    report = replace(stored.run_stored_parity(), refit_max_abs_error=float("nan"))
    with pytest.raises(ValueError):
        report.write(tmp_path / "invalid.json")
