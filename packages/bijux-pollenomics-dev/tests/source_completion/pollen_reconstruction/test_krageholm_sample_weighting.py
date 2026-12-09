"""Single-owner requests preserve the source identities and weighting estimand."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.krageholm_sample_weighting import (
    sample_request,
    summarize,
)


def test_single_owner_request_binds_source_counts_and_point_bounds() -> None:
    base = {
        "regional": {
            "samples": [
                {
                    "bin_id": "pooled",
                    "counts": [506, 36],
                    "age_points_bp": [2701, 2826],
                    "reported_age_bounds_bp": [[2203, 3272], [2320, 3404]],
                    "native_source": {
                        "sample_ids": [233252, 233253],
                        "full_pollen_nisp": 3973,
                    },
                }
            ]
        },
        "temporal_matching": {
            "bins": [{"bin_id": "pooled", "younger_bp": 2700, "older_bp": 3200}]
        },
    }
    row = {
        "sample_id": 233252,
        "panel_counts": [83, 11],
        "pollen_N": 711,
        "selected_age": {"age": 2701, "ageyounger": 2203, "ageolder": 3272},
    }
    original = deepcopy(base)
    request = sample_request(base, row)
    assert base == original
    sample = request["regional"]["samples"][0]
    assert sample["counts"] == [83, 11]
    assert sample["native_source"]["sample_ids"] == [233252]
    assert sample["native_source"]["full_pollen_nisp"] == 711
    assert sample["reported_age_bounds_bp"] == [[2203, 3272]]
    assert request["temporal_matching"]["bins"] == [
        {"bin_id": "sample-233252", "younger_bp": 2701, "older_bp": 2702}
    ]


def test_equal_sample_mean_is_not_count_pooled_and_rejects_incomplete() -> None:
    result = summarize(
        [[83, 11], [157, 8], [118, 6], [148, 11]],
        [0.1910061044381428, 0.14168177842739596],
        [5.106, 1.27],
    )
    assert result["equal_sample_betula_percent"] == pytest.approx(
        71.558133065, abs=1e-9
    )
    assert result["pooled_betula_percent"] == pytest.approx(72.1697308375, abs=1e-9)
    assert result["difference_pp"] == pytest.approx(-0.6115977725, abs=1e-9)
    with pytest.raises(ValueError):
        summarize(
            [[83, 11], [157, 8], [118, 6]],
            [0.1910061044381428, 0.14168177842739596],
            [5.106, 1.27],
        )


def test_nonfinite_factors_are_refused() -> None:
    with pytest.raises(ValueError, match="Positive paired"):
        summarize(
            [[83, 11], [157, 8], [118, 6], [148, 11]],
            [float("nan"), 1.0],
            [5.106, 1.27],
        )


def test_changed_request_and_source_are_refused_before_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    from pathlib import Path

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        krageholm_sample_weighting as owner,
    )

    location = os.environ.get("BIJUX_KRAGEHOLM_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout not selected")
    root = Path(location)
    output = root / "artifacts/krageholm-weighting-negative-control"
    with monkeypatch.context() as patch:
        patch.setattr(owner, "REQUEST_SHA", "0" * 64)
        with pytest.raises(ValueError, match="Pooled request identity differs"):
            owner.run(root, output)
    with monkeypatch.context() as patch:
        patch.setattr(owner, "SOURCE_SHA", "0" * 64)
        with pytest.raises(ValueError, match="Native source identity differs"):
            owner.run(root, output)
    assert not output.exists()


@pytest.mark.parametrize("replacement", [None, 233253])
def test_missing_or_duplicate_cohort_refused(
    monkeypatch: pytest.MonkeyPatch, replacement: int | None
) -> None:
    import os
    from pathlib import Path
    from uuid import uuid4

    from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
        sample_account,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        krageholm_sample_weighting as owner,
    )

    location = os.environ.get("BIJUX_KRAGEHOLM_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout not selected")
    root = Path(location)
    output = root / "artifacts" / ("krageholm-cohort-refusal-" + uuid4().hex)

    def altered(*args: Any, **kwargs: Any) -> Any:
        account = sample_account(*args, **kwargs)
        if account["sample_id"] == 233252:
            account["sample_id"] = replacement
        return account

    monkeypatch.setattr(owner, "sample_account", altered)
    with pytest.raises(ValueError, match="Native selected owner support differs"):
        owner.run(root, output)
    assert not output.exists()


def test_substituted_native_owner_refuses_through_host_source_validation() -> None:
    import json
    import os
    from pathlib import Path

    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
    from bijux_pollenomics.analysis.lra.inputs.point_age_source import (
        validate_point_source,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        krageholm_sample_weighting as owner,
    )

    location = os.environ.get("BIJUX_KRAGEHOLM_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout not selected")
    root = Path(location)
    base = json.loads((root / owner.REQUEST).read_bytes())
    raw = json.loads((root / owner.SOURCE).read_bytes())
    site = next(
        row["site"]
        for row in raw["rows"]
        if row["site"]["dataset"]["datasetid"] == 23013
    )
    selected = next(
        s
        for s in site["collectionunit"]["dataset"]["samples"]
        if s["sampleid"] == 233252
    )
    from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
        sample_account,
    )

    account = sample_account(selected, 0)
    request = owner.sample_request(base, account)
    validate_point_source(request, root)
    request["regional"]["samples"][0]["native_source"]["sample_ids"] = [233253]
    with pytest.raises(LRARefusal, match="membership differs"):
        validate_point_source(request, root)


def test_mutated_host_product_is_refused_before_scoring(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    from pathlib import Path
    from uuid import uuid4

    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        krageholm_sample_weighting as owner,
    )

    location = os.environ.get("BIJUX_KRAGEHOLM_REPOSITORY")
    if location is None:
        pytest.skip("public source checkout not selected")
    root = Path(location)
    output = root / "artifacts" / ("krageholm-product-mutation-" + uuid4().hex)
    from bijux_pollenomics.analysis.lra.execution.service import run_lra_request

    original = run_lra_request

    def tamper(*args: Any, **kwargs: Any) -> Any:
        product = original(*args, **kwargs)
        factors = product.directory / "numerical/deposition_factors.csv"
        factors.write_bytes(factors.read_bytes() + b"\n")
        return product

    monkeypatch.setattr(owner, "run_lra_request", tamper)
    with pytest.raises((ValueError, LRARefusal)):
        owner.run(root, output)
    assert not (output / "result.json").exists()
