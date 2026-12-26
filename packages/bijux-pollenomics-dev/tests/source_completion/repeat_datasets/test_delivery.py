"""Select the complete registered repeat frame before requesting source uses."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.repeat_datasets.delivery import (
    repeat_targets,
)


def rows() -> list[dict[str, Any]]:
    return [
        {
            "entity_kind": "dataset",
            "dataset_id": "neotoma:dataset:1",
            "site_id": "site:a",
            "country_code": "SE",
        },
        {
            "entity_kind": "dataset",
            "dataset_id": "neotoma:dataset:2",
            "site_id": "site:a",
            "country_code": "SE",
        },
        {
            "entity_kind": "dataset",
            "dataset_id": "neotoma:dataset:3",
            "site_id": "site:b",
            "country_code": "SE",
        },
        {
            "entity_kind": "dataset",
            "dataset_id": "neotoma:dataset:4",
            "site_id": "site:a",
            "country_code": "UNASSIGNED",
        },
        {
            "entity_kind": "sample",
            "dataset_id": "neotoma:dataset:1",
            "sample_id": "neotoma:sample:12",
        },
        {
            "entity_kind": "sample",
            "dataset_id": "neotoma:dataset:1",
            "sample_id": "neotoma:sample:11",
        },
        {
            "entity_kind": "sample",
            "dataset_id": "neotoma:dataset:2",
            "sample_id": "neotoma:sample:21",
        },
    ]


def test_complete_repeat_roster_does_not_promote_unassigned_or_single_sites() -> None:
    expected = {1: (11, 12), 2: (21,)}
    assert repeat_targets(rows()) == expected
    assert repeat_targets(list(reversed(rows()))) == expected


def test_missing_duplicated_and_noncanonical_native_samples_refuse() -> None:
    missing = rows()
    missing.pop()
    assert repeat_targets(missing) == {1: (11, 12), 2: ()}
    for change in ("duplicate", "noncanonical"):
        data = deepcopy(rows())
        if change == "duplicate":
            data[-1]["sample_id"] = data[-2]["sample_id"]
        else:
            data[-1]["sample_id"] = "neotoma:sample:021"
        with pytest.raises(ValueError):
            repeat_targets(data)


def test_transaction_preserves_chronology_refusal_before_private_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hashlib import sha256
    from types import SimpleNamespace

    pa = pytest.importorskip("pyarrow")
    pq = pytest.importorskip("pyarrow.parquet")
    from bijux_pollenomics_dev.source_completion.repeat_datasets import delivery
    from bijux_pollenomics_dev.source_completion.swedish_register import coverage

    register = tmp_path / "register.parquet"
    pq.write_table(
        pa.Table.from_pylist(
            rows(),
            schema=pa.schema(
                [
                    (name, pa.string())
                    for name in (
                        "entity_kind",
                        "dataset_id",
                        "sample_id",
                        "site_id",
                        "country_code",
                    )
                ]
            ),
        ),
        register,
    )
    policy = tmp_path / "neotoma-policy.html"
    capture = tmp_path / "current-public-dataset-comparison.json"
    public = tmp_path / "public-downloads"
    public.mkdir()
    first = public / "1.json"
    second = public / "2.json"
    captures = (
        (policy, b"policy"),
        (capture, b"capture"),
        (first, b"one"),
        (second, b"two"),
    )
    for path, value in captures:
        path.write_bytes(value)
    access = SimpleNamespace(files=captures, assert_unchanged=lambda: None)
    evidence = SimpleNamespace(assert_unchanged=lambda: None)
    monkeypatch.setattr(coverage, "coverage", lambda _table: {})
    monkeypatch.setattr(delivery, "read_neotoma_evidence", lambda *_args: evidence)
    monkeypatch.setattr(delivery, "capture_access", lambda *_args, **_kwargs: access)
    monkeypatch.setattr(
        delivery,
        "materialize_count_details",
        lambda _evidence, result, **_kwargs: result,
    )
    monkeypatch.setattr(
        delivery,
        "materialize_selected_chronology",
        lambda *_args, **_kwargs: (
            {1: object()},
            {2: "review_decision_or_condition_refused"},
        ),
    )
    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(
        delivery,
        "collect",
        lambda *_args, **_kwargs: {"pairs": [{"site_id": "site:a"}]},
    )
    monkeypatch.setattr(
        delivery,
        "publish",
        lambda _root, _output, product, _command: captured.append(product),
    )
    result = delivery.deliver(
        tmp_path,
        register,
        sha256(register.read_bytes()).hexdigest(),
        tmp_path,
        "a" * 64,
        tmp_path / "out",
        ["synthetic"],
    )
    assert result == {"datasets": 2, "samples": 3, "pairs": 1, "chronology_refusals": 1}
    assert captured[0]["conditional_followups"]["core_splice"]["status"].startswith(
        "unavailable"
    )
    assert captured[0]["conditional_followups"]["within_basin_local_results"][
        "status"
    ].startswith("deferred")
    assert captured[0]["chronology_refusals"] == {
        "2": "review_decision_or_condition_refused"
    }
