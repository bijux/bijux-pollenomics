"""Run a declared synthetic chronology comparison through the maintained LOVE map."""

from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
from inspect import getsourcefile
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import scipy

from bijux_pollenomics.analysis.chronology.scenario_inversion import (
    ChronologyScenario,
    CountSample,
    compare_chronology_orders,
)
import bijux_pollenomics_lra
from bijux_pollenomics_lra.api import LoveConfig, run_love

TAXA = ("herb", "tree")
COUNTS = ((300, 700), (600, 400))


def _model_tree_sha256() -> str:
    """Identify the installed Python model tree without asserting its provenance."""
    if bijux_pollenomics_lra.__file__ is None:
        raise ValueError("LOVE model tree is unavailable")
    root = Path(bijux_pollenomics_lra.__file__).parent
    files = sorted(root.rglob("*.py"))
    if not files:
        raise ValueError("LOVE model tree is empty")
    inventory = [
        (path.relative_to(root).as_posix(), sha256(path.read_bytes()).hexdigest())
        for path in files
    ]
    return sha256(json.dumps(inventory, separators=(",", ":")).encode()).hexdigest()


def compare_synthetic_chronology() -> dict[str, Any]:
    """Compare two complete, equally weighted invented sample assignments.

    Both states use the same site, window, taxon axis, total and LOVE inputs.
    The example is a finite sensitivity control, not an age model or a fit to
    Swedish source samples; its equal weights are not a chronology posterior.
    """
    model_source = getsourcefile(run_love)
    if model_source is None:
        raise ValueError("LOVE source identity is unavailable")
    source_path = Path(model_source)
    source_sha256 = sha256(source_path.read_bytes()).hexdigest()
    model_tree_sha256 = _model_tree_sha256()
    regional = pd.DataFrame([{"age": 1.0, "herb": 400, "tree": 600}])
    local = pd.DataFrame([{"age": 1.0, "herb": 0.0, "tree": 0.0}])
    parameters = pd.DataFrame(
        [
            {"Taxon": "herb", "fallspeed": 0.02, "ppe": 1.0, "ppe.error": 0.0},
            {"Taxon": "tree", "fallspeed": 0.03, "ppe": 2.0, "ppe.error": 0.0},
        ]
    )
    rings = pd.DataFrame(
        [
            {
                "no": number,
                "mean": (inner + outer) / 2,
                "ring": math.pi * (outer**2 - inner**2),
                "circle": math.pi * outer**2,
                "inner": inner,
                "outer": outer,
                "terrestrial": math.pi * (outer**2 - inner**2),
                "peatland": 0.0,
            }
            for number, (inner, outer) in enumerate(((600, 800), (800, 1000)), 1)
        ]
    )
    config = LoveConfig(
        "analytical",
        "lake",
        300,
        12.9,
        2,
        repeats=2,
        stochastic=False,
        analytical_cover_policy="source-raw",
    )

    def inverse(composition: tuple[float, ...]) -> tuple[float, ...]:
        data = local.copy(deep=True)
        data.loc[:, list(TAXA)] = [1000 * item for item in composition]
        cover = run_love(data, regional, parameters, rings, config).cover["mean"]
        if tuple(cover.columns) != TAXA or tuple(
            float(item) for item in cover.index
        ) != tuple(float(item) for item in rings["mean"]):
            raise ValueError("LOVE output taxon or ring axis differs")
        return tuple(
            float(item)
            for row in cover.itertuples(index=False, name=None)
            for item in row
        )

    samples = (
        CountSample("sample-a", "synthetic-site", COUNTS[0]),
        CountSample("sample-b", "synthetic-site", COUNTS[1]),
    )
    ages = (
        ("a-in-window", (("sample-a", 150), ("sample-b", 300))),
        ("b-in-window", (("sample-a", 300), ("sample-b", 150))),
    )

    def window_for(age: int) -> str:
        if 100 <= age < 225:
            return "target"
        if 225 <= age < 350:
            return "adjacent"
        raise ValueError("Synthetic age is outside both declared windows")

    states = tuple(
        ChronologyScenario(
            identity,
            Fraction(1, 2),
            tuple((sample_id, window_for(age)) for sample_id, age in assignments),
        )
        for identity, assignments in ages
    )
    result = compare_chronology_orders(
        samples,
        states,
        taxon_axis=TAXA,
        source="synthetic-site",
        window="target",
        inverse=inverse,
    )
    if (
        sha256(source_path.read_bytes()).hexdigest() != source_sha256
        or _model_tree_sha256() != model_tree_sha256
    ):
        raise ValueError("LOVE model source changed during calculation")
    return {
        "kind": "synthetic_not_field_validation",
        "probability_basis": "declared_equal_scenario_weights_not_a_chronology_posterior",
        "scenario_assignments": tuple(
            (state.identity, state.assignments) for state in states
        ),
        "scenario_probability": "1/2 each",
        "scenario_ages_cal_bp": ages,
        "window_bounds_cal_bp_half_open": {
            "target": [100, 225],
            "adjacent": [225, 350],
        },
        "sample_cores": {
            "sample-a": "synthetic-core-a",
            "sample-b": "synthetic-core-b",
        },
        "love_age_label": 1.0,
        "love_age_label_scope": "synthetic_placeholder_not_chronology_input",
        "sample_counts": tuple((sample.identity, sample.counts) for sample in samples),
        "regional_counts": {"herb": 400, "tree": 600},
        "parameters": parameters.to_dict(orient="records"),
        "rings": rings.to_dict(orient="records"),
        "love_configuration": asdict(config),
        "love_entrypoint_source_sha256": source_sha256,
        "love_python_tree_sha256": model_tree_sha256,
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scipy_version": scipy.__version__,
        "output_axes": tuple(
            (float(rings.iloc[i]["mean"]), taxon) for i in range(2) for taxon in TAXA
        ),
        "calculation": result,
        "limitations": "Invented samples, taxa, ages, parameters and geometry. No source-qualified age law, basin, model accuracy or field interpretation is asserted.",
    }


def _exact_json(value: object) -> str:
    if isinstance(value, Fraction):
        return str(value)
    raise TypeError(f"Unsupported report value: {type(value).__name__}")


if __name__ == "__main__":
    print(
        json.dumps(
            compare_synthetic_chronology(),
            default=_exact_json,
            sort_keys=True,
            allow_nan=False,
        )
    )
