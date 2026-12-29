"""Storasjö review preserves source owners when reported depth and counts agree."""

from __future__ import annotations

from decimal import Decimal
from hashlib import sha256
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.storasjo_provenance import (
    account,
    delivery,
    sources,
)


def test_changed_source_body_reopens_the_decision(tmp_path: Path) -> None:
    response = tmp_path / "frozen-54004.json"
    original = b'{"sampleid":552532}'
    pin = sha256(original).hexdigest()
    response.write_bytes(original)
    assert sources._reviewed(response, pin) == original

    # The substituted record leaves the body length unchanged.
    response.write_bytes(b'{"sampleid":552533}')
    with pytest.raises(ValueError, match="reopen the repeat decision"):
        sources._reviewed(response, pin)


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("sampleid", 1),
        ("sampleid", Decimal(2)),
        ("depth", Decimal(1)),
    ),
)
def test_duplicate_or_coerced_native_rows_refuse(field: str, value: object) -> None:
    records = [
        {"sampleid": row, "depth": Decimal(row)}
        for row in range(1, account.SAMPLES_PER_DATASET + 1)
    ]
    source = {"data": {"samples": records}}
    assert len(account._sample_indexes(source)) == account.SAMPLES_PER_DATASET
    records[1][field] = value
    with pytest.raises(ValueError, match="sample identities|positive integer"):
        account._sample_indexes(source)


def test_control_comparison_preserves_duplicate_and_missing_rows() -> None:
    dated: dict[str, int | None] = {"chroncontrolid": 4, "age": 130}
    null: dict[str, int | None] = {"chroncontrolid": 5, "age": None}
    rows = [dated, null, dated]
    assert account._multiset(rows) == account._multiset(list(reversed(rows)))
    assert account._multiset(rows) != account._multiset([dated, null])
    assert account._multiset(rows) != account._multiset(
        [dated, {"chroncontrolid": 5}, dated]
    )


def test_reader_refuses_rewritten_source_projection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    product = (
        b'{"reported_depth_comparisons":[],"sample_roster":[],"legacy_holdout":'
        b'{"selected_samples":77},"candidate_physical_splice_controls":[],'
        b'"provider_replacement":"unresolved","physical_sample_identity":"unresolved"}\n'
    )
    dest = tmp_path / "artifacts" / "storasjo"
    dest.parent.mkdir()
    monkeypatch.setattr(delivery, "_product", lambda *_: product)
    inputs = (tmp_path, dest, tmp_path, tmp_path, tmp_path, tmp_path)
    receipt = delivery.publish(*inputs)
    assert delivery.read_account(*inputs) == receipt
    assert receipt["provider_replacement"] == "unresolved"
    account_file = dest / delivery.ACCOUNT
    assert account_file.stat().st_mode & 0o777 == 0o600

    account_file.write_bytes(product.replace(b'"unresolved"', b'"same-core"', 1))
    with pytest.raises(
        ValueError, match="does not match the reviewed source projection"
    ):
        delivery.read_account(*inputs)
