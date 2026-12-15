"""Named inputs nested inside positional arrays must not lose their axes."""

from collections import deque
from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.api import MultisiteRevealsInput, ValidationError
from bijux_pollenomics_lra.reconstruction.likelihood.multisite_likelihood import (
    fit_multisite_likelihood,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.multisite_counting import (
    multisite_two_taxon_counting_set,
)


@pytest.mark.parametrize("field", ["counts", "responses", "taxon_measured"])
@pytest.mark.parametrize("labels", [["B", "A"], ["A", "foreign"], ["A", "A"]])
@pytest.mark.parametrize(
    "consumer", [fit_multisite_likelihood, multisite_two_taxon_counting_set]
)
def test_multisite_consumers_refuse_nested_series(
    field: str, labels: list[str], consumer: Any
) -> None:
    inputs: dict[str, Any] = {
        "counts": [[10, 20], [30, 40]],
        "responses": [[1.0, 2.0], [2.0, 1.0]],
        "taxon_measured": [[True, True], [True, True]],
    }
    inputs[field] = [pd.Series(row, index=labels) for row in inputs[field]]
    with pytest.raises(ValidationError, match="label"):
        consumer(**inputs)


@pytest.mark.parametrize(
    "field", ["counts", "bin_bounds_bp", "availability", "basin_radius_m", "basin_type"]
)
def test_publication_refuses_unbound_labels(
    publication_inputs: MultisiteRevealsInput, field: str
) -> None:
    if field == "counts":
        value: Any = [pd.DataFrame(row) for row in publication_inputs.counts]
    elif field == "bin_bounds_bp":
        value = pd.DataFrame(
            publication_inputs.bin_bounds_bp,
            index=["foreign"] * len(publication_inputs.bin_ids),
            columns=["wrong", "endpoints"],
        )
    else:
        value = [pd.Series(row) for row in getattr(publication_inputs, field)]
    with pytest.raises(ValidationError, match="label"):
        replace(publication_inputs, **{field: value})


def test_object_array_cannot_hide_nested_labels() -> None:
    counts = np.empty(2, dtype=object)
    counts[:] = [pd.Series([10, 20], index=["B", "A"]), [30, 40]]
    with pytest.raises(ValidationError, match="label"):
        fit_multisite_likelihood(
            counts,
            [[1.0, 2.0], [2.0, 1.0]],
            taxon_measured=[[True, True], [True, True]],
        )


def test_other_positional_sequences_cannot_hide_nested_labels() -> None:
    counts = deque([pd.Series([10, 20], index=["B", "A"]), [30, 40]])
    with pytest.raises(ValidationError, match="label"):
        fit_multisite_likelihood(
            counts,
            [[1.0, 2.0], [2.0, 1.0]],
            taxon_measured=[[True, True], [True, True]],
        )


def test_opaque_array_conversion_cannot_discard_labels() -> None:
    class Opaque:
        def __array__(self, dtype: Any = None, copy: Any = None) -> np.ndarray:
            del copy
            return np.asarray([[10, 20], [30, 40]], dtype=dtype)

    with pytest.raises(ValidationError, match="label"):
        fit_multisite_likelihood(
            Opaque(),
            [[1.0, 2.0], [2.0, 1.0]],
            taxon_measured=[[True, True], [True, True]],
        )


def test_array_subclass_cannot_hide_axis_metadata() -> None:
    class LabeledArray(np.ndarray):
        pass

    counts = np.array([[10, 20], [30, 40]]).view(LabeledArray)
    with pytest.raises(ValidationError, match="label"):
        fit_multisite_likelihood(
            counts,
            [[1.0, 2.0], [2.0, 1.0]],
            taxon_measured=[[True, True], [True, True]],
        )
