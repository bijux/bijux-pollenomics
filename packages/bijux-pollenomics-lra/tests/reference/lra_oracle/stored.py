"""Parity checks against retained LSM responses embedded with the package."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import hashlib
from importlib.resources import files
from io import BytesIO
import json
import math
from numbers import Real
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics_lra.dispersal.kernels import _lsm_data
from bijux_pollenomics_lra.dispersal.loess import Loess1D
from bijux_pollenomics_lra.models.errors import ParityError
from bijux_pollenomics_lra.version import (
    REFERENCE_ARCHIVE_SHA256,
    REFERENCE_VERSION,
    __version__,
)


@dataclass(frozen=True, slots=True)
class StoredParityReport:
    """Measured parity status for the adopted stored LSM fits."""

    status: str
    reference_package: str
    reference_version: str
    source_archive_sha256: str
    source_archive_provenance: str
    stored_model_bundle_sha256: str
    package_version: str
    models: int
    evaluation_points: int
    evaluation_max_abs_error: float
    evaluation_mean_abs_error: float
    refit_points: int
    refit_max_abs_error: float
    refit_mean_abs_error: float
    tolerance: float
    generated_at_utc: str
    scope: tuple[str, ...]
    excluded_claims: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def write(self, path: str | Path) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(self.as_dict(), indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        return destination


_EXPECTED_MODELS = frozenset(
    [
        *(f"lsm_unstable_{i}" for i in range(1, 16)),
        *(f"lsm_unstable_low_{i}" for i in range(1, 31)),
    ]
)
_SOURCE_SHAPES = {
    "vertices": (65,),
    "values": (65,),
    "derivatives": (65,),
    "domain": (2,),
    "x": (128,),
    "r_fitted": (128,),
    "raw_y": (128,),
    "span": (1,),
    "cell": (1,),
}

# The adoption manifest records this digest for the received model bundle.
_STORED_MODEL_BUNDLE_SHA256 = (
    "b779f6fda16d370fdd6dc1ad958bf212b48c282b8bc001de149398973b7821e5"
)


def _verify_source_identity(data: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    resource = files("bijux_pollenomics_lra").joinpath(
        "resources", "data", "lsm_models.npz"
    )
    payload = resource.read_bytes()
    if hashlib.sha256(payload).hexdigest() != _STORED_MODEL_BUNDLE_SHA256:
        raise ParityError("Stored parity bundle identity differs from adoption record")
    with np.load(BytesIO(payload), allow_pickle=False) as retained:
        if set(data) != set(retained.files):
            raise ParityError(
                "Stored parity data identity differs from retained bundle"
            )
        verified = {}
        for key in retained.files:
            actual, expected = data[key], retained[key]
            if (
                type(actual) is not np.ndarray
                or actual.dtype != expected.dtype
                or actual.shape != expected.shape
                or actual.tobytes(order="C") != expected.tobytes(order="C")
            ):
                raise ParityError(
                    "Stored parity data identity differs from retained bundle"
                )
            verified[key] = expected
    return verified


def _finite_array(
    value: Any, name: str, shape: tuple[int, ...], *, floating: bool = False
) -> np.ndarray:
    if np.ma.isMaskedArray(value) or not isinstance(value, np.ndarray):
        raise ParityError(f"Stored parity {name} is not an ordinary finite array")
    if (
        value.shape != shape
        or value.dtype.kind not in ("f" if floating else "iuf")
        or (floating and value.dtype.itemsize > 8)
        or not np.isfinite(value).all()
    ):
        raise ParityError(f"Stored parity {name} has invalid shape or nonfinite values")
    return value


def _residual(actual: np.ndarray, expected: np.ndarray, name: str) -> np.ndarray:
    with np.errstate(over="ignore", invalid="ignore"):
        residual = np.abs(actual - expected)
    return _finite_array(residual, name, (128,), floating=True)


def _mean_error(values: np.ndarray) -> float:
    largest = float(values.max())
    return 0.0 if largest == 0 else float(np.mean(values / largest) * largest)


def run_stored_parity(tolerance: float = 3e-13) -> StoredParityReport:
    """Evaluate and independently refit every adopted stored LSM model."""
    if isinstance(tolerance, (bool, np.bool_)) or not isinstance(tolerance, Real):
        raise ValueError("tolerance must be a finite nonnegative scalar")
    try:
        tolerance = float(tolerance)
    except (ValueError, OverflowError) as error:
        raise ValueError("tolerance must be a finite nonnegative scalar") from error
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be a finite nonnegative scalar")
    data = _lsm_data()
    model_names = sorted(
        key[: -len("_r_fitted")] for key in data if key.endswith("_r_fitted")
    )
    if frozenset(model_names) != _EXPECTED_MODELS:
        raise ParityError(
            "Stored parity model population differs from the 45-model reference"
        )
    data = _verify_source_identity(data)
    evaluation_errors: list[np.ndarray] = []
    refit_errors: list[np.ndarray] = []
    for name in model_names:
        try:
            source = {
                key: _finite_array(data[f"{name}_{key}"], f"{name}_{key}", shape)
                for key, shape in _SOURCE_SHAPES.items()
            }
        except KeyError as error:
            raise ParityError(
                f"Stored parity model {name} has missing source fields"
            ) from error
        x_values = source["x"]
        r_fitted = _finite_array(
            source["r_fitted"], f"{name} reference", (128,), floating=True
        )
        model = Loess1D(
            source["vertices"],
            source["values"],
            source["derivatives"],
            tuple(source["domain"]),
        )
        evaluated = _finite_array(
            model(x_values), f"{name} evaluation", (128,), floating=True
        )
        evaluation_errors.append(
            _residual(evaluated, r_fitted, f"{name} evaluation residual")
        )

        refitted = Loess1D.fit(
            x_values,
            source["raw_y"],
            span=float(source["span"].item()),
            cell=float(source["cell"].item()),
        )
        refit_values = _finite_array(
            refitted(x_values), f"{name} refit", (128,), floating=True
        )
        refit_errors.append(_residual(refit_values, r_fitted, f"{name} refit residual"))

    evaluation = np.concatenate(evaluation_errors)
    refit = np.concatenate(refit_errors)
    maximum = max(float(evaluation.max()), float(refit.max()))
    return StoredParityReport(
        status="passed" if maximum <= tolerance else "failed",
        reference_package="disqover",
        reference_version=REFERENCE_VERSION,
        source_archive_sha256=REFERENCE_ARCHIVE_SHA256,
        source_archive_provenance=(
            "declared reference only; derivation of the stored model bundle "
            "from this archive has not been verified"
        ),
        stored_model_bundle_sha256=_STORED_MODEL_BUNDLE_SHA256,
        package_version=__version__,
        models=len(model_names),
        evaluation_points=len(evaluation),
        evaluation_max_abs_error=float(evaluation.max()),
        evaluation_mean_abs_error=_mean_error(evaluation),
        refit_points=len(refit),
        refit_max_abs_error=float(refit.max()),
        refit_mean_abs_error=_mean_error(refit),
        tolerance=float(tolerance),
        generated_at_utc=datetime.now(UTC).isoformat(),
        scope=(
            "evaluation of 45 curves in the adopted stored LSM model bundle",
            "independent native LOESS refit from saved raw x/y and fit settings",
        ),
        excluded_claims=(
            "derivation of the stored model bundle from the reference archive",
            "live execution of the R package",
            "identity of NumPy and R random-number streams",
            "identity of SciPy and RcppDE/DEoptim optimizer trajectories",
            "ecological validation against held-out observations",
        ),
    )
