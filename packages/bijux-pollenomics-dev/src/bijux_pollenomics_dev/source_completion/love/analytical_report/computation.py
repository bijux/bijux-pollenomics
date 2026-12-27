"""Compute the existing deterministic diagnostic from authenticated example bytes."""

from __future__ import annotations

import csv
import hashlib
from io import StringIO
import json
from typing import Any
import warnings

import numpy as np
import pandas as pd

from bijux_pollenomics_lra.reconstruction.analytical import LOVEr
from bijux_pollenomics_lra.resources.examples import _decode

from .custody import ExecutionCapture, runtime_bytes

RESOURCES = ("LOVEexamplePollen", "LOVEexampleParams", "LOVEexampleRings")
PROTOCOL = {"rings": 10, "repeats": 2, "stochastic": False, "error": False}


def compute(capture: ExecutionCapture) -> tuple[bytes, dict[str, Any]]:
    """Preserve the packaged example's age label, rows and signed estimates."""
    data = []
    pins = dict(capture.files)
    for name in RESOURCES:
        relative = "resources/data/" + name + ".json"
        raw = runtime_bytes(capture.engine_root / relative)
        if hashlib.sha256(raw).hexdigest() != pins[relative]:
            raise ValueError("Consumed resource differs from the captured bytes")
        data.append(_decode(json.loads(raw))[name])
    pollen, parameters, rings = data
    if (
        not isinstance(pollen, pd.DataFrame)
        or not isinstance(rings, pd.DataFrame)
        or not isinstance(parameters, dict)
    ):
        raise ValueError("Packaged example has an unsupported shape")
    pollen = pollen.copy(deep=True)
    pollen.insert(0, "age", 1.0)
    parameters = {**parameters, "error": False}
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        result = LOVEr(
            pollen.iloc[[0]],
            pollen.iloc[[1]],
            parameters,
            rings,
            10,
            repeats=2,
            stochastic=False,
            return_samples=True,
        )
    values = result["Mean"].to_numpy(dtype=float)
    valid = result["valid_ring"].to_numpy(dtype=bool)
    if (
        values.shape != (10, 10)
        or int(valid.sum()) != 3
        or not np.isnan(values[~valid]).all()
        or not np.isfinite(values[valid]).all()
        or not np.array_equal(
            result["samples"][0], result["samples"][1], equal_nan=True
        )
    ):
        raise ValueError(
            "Deterministic diagnostic shape, mask or repeat contract differs"
        )
    stream = StringIO(newline="")
    writer = csv.DictWriter(
        stream,
        fieldnames=[
            "ring",
            "inner",
            "outer",
            "mean_radius",
            "valid",
            "taxon",
            "cover_fraction",
        ],
        lineterminator="\n",
    )
    writer.writeheader()
    for index in range(10):
        for taxon, value in zip(result["Mean"].columns, values[index], strict=True):
            writer.writerow(
                {
                    "ring": index + 1,
                    "inner": float(rings["inner"].iloc[index]),
                    "outer": float(rings["outer"].iloc[index]),
                    "mean_radius": float(rings["mean"].iloc[index]),
                    "valid": str(bool(valid[index])).lower(),
                    "taxon": taxon,
                    "cover_fraction": "" if np.isnan(value) else format(value, ".17g"),
                }
            )
    raw_csv = stream.getvalue().encode("utf-8")
    admitted = values[valid]
    return raw_csv, {
        "schema_version": "analytical-love-executed-report.v1",
        "profile": "disqover-0.9.14-source-compatible-deterministic",
        "status": "computed_diagnostic_not_validated_cover",
        "protocol": dict(PROTOCOL),
        "execution": capture.provenance(),
        "ring_count": 10,
        "valid_ring_count": int(valid.sum()),
        "valid_mean_radii": [float(x) for x in rings["mean"].to_numpy()[:10][valid]],
        "taxon_count": admitted.shape[1],
        "negative_cells": int((admitted < 0).sum()),
        "above_one_cells": int((admitted > 1).sum()),
        "min_cover_fraction": float(admitted.min()),
        "max_cover_fraction": float(admitted.max()),
        "largest_taxon_ring_span": float(np.ptp(admitted, axis=0).max()),
        "ring_cover_sha256": hashlib.sha256(raw_csv).hexdigest(),
        "reference_case": "C0023 is a separately retained R comparison; this run does not execute R",
        "scope": "Packaged deterministic diagnostic only; no empirical cover, selected chronology, physical basin or whole-process authentication",
    }
