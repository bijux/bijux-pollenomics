"""Equal-sample weighting remains distinct from time support."""

from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.lilla_gloppsjon_horizon_sensitivity import (
    target_vectors,
)


def test_constant_composition_is_invariant_to_unequal_counts() -> None:
    pooled, equal = target_vectors([{"a": 1, "b": 3}, {"a": 10, "b": 30}], ("a", "b"))
    assert pooled == equal == {"a": Fraction(1, 4), "b": Fraction(3, 4)}


def test_equal_sample_and_pooled_weights_answer_distinct_questions() -> None:
    pooled, equal = target_vectors([{"a": 9, "b": 1}, {"a": 0, "b": 2}], ("a", "b"))
    assert pooled == {"a": Fraction(3, 4), "b": Fraction(1, 4)}
    assert equal == {"a": Fraction(9, 20), "b": Fraction(11, 20)}


@pytest.mark.parametrize(
    "samples",
    [[], [{"a": 0, "b": 0}], [{"a": True, "b": 1}], [{"a": 1}], [{"a": -1, "b": 2}]],
)
def test_unsupported_samples_do_not_enter_either_target(
    samples: list[dict[str, int]],
) -> None:
    with pytest.raises(ValueError):
        target_vectors(samples, ("a", "b"))


def test_donor_tokens_keep_site_and_dataset_ownership(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gzip
    import json

    from bijux_pollenomics_dev.source_completion.nordic import (
        lilla_gloppsjon_horizon_sensitivity as module,
    )

    profile = (
        tmp_path
        / "docs/report/regions/nordic/sambosjon-direct-pollen/inputs/training.json.gz"
    )
    profile.parent.mkdir(parents=True)
    training = {
        "FI:neotoma:site:4": {"bins": {"0": {"sample_ids": ["neotoma:sample:1"]}}},
        "SE:7": {"bins": {"0": {"sample_ids": ["2"]}}},
    }
    with gzip.open(profile, "wt", encoding="utf-8") as stream:
        json.dump(training, stream)
    rows: list[dict[str, Any]] = [
        {
            "sample_id": "neotoma:sample:1",
            "country_code": "FI",
            "site_id": "neotoma:site:4",
            "dataset_id": "neotoma:dataset:6",
            "source_thickness": None,
            "source_depth": None,
        },
        {
            "sample_id": "neotoma:sample:2",
            "country_code": "SE",
            "site_id": "neotoma:site:5",
            "dataset_id": "neotoma:dataset:7",
            "source_thickness": 1,
            "source_depth": 3,
        },
    ]
    monkeypatch.setattr(module, "_read_rows", lambda path: rows)
    manifest = {"surfaces": {"samples": {"parts": [{"path": "samples.json"}]}}}
    result = module.donor_thickness_inventory(tmp_path, manifest, {0})
    assert result == {
        "profile_keys": 2,
        "sample_tokens": 2,
        "qualified_sample_tokens": 1,
        "bare_sample_tokens": 1,
        "missing_source_thickness": 1,
        "missing_source_depth": 1,
    }
    rows[1]["dataset_id"] = "neotoma:dataset:8"
    with pytest.raises(ValueError, match="owner differ"):
        module.donor_thickness_inventory(tmp_path, manifest, {0})
