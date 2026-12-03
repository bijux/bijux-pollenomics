"""Country sample joins require unambiguous stable identities."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.reporting.adna.country_outputs.projection.samples import (
    load_country_sample_lookup,
)


def _samples(root: Path, species: str, rows: list[dict[str, object]]) -> None:
    path = root / "adna" / "species" / species / "normalized" / "sample_records.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"samples": rows}), encoding="utf-8")


@pytest.mark.parametrize("same_file", [True, False])
@pytest.mark.parametrize("identical", [True, False])
def test_duplicate_sample_tokens_refuse_even_when_rows_match(
    tmp_path: Path, same_file: bool, identical: bool
) -> None:
    first = {"identity": {"stable_token": "animal:sample:one"}, "sample_basis": "a"}
    second = {
        "identity": {"stable_token": " animal:sample:one "},
        "sample_basis": "a" if identical else "b",
    }
    if identical:
        second["identity"] = first["identity"]
    _samples(tmp_path, "one", [first, second] if same_file else [first])
    if not same_file:
        _samples(tmp_path, "two", [second])
    with pytest.raises(ValueError, match="duplicate animal sample stable token"):
        load_country_sample_lookup(tmp_path)


def test_distinct_sample_tokens_remain_joinable(tmp_path: Path) -> None:
    _samples(tmp_path, "one", [{"identity": {"stable_token": "one:sample:a"}}])
    _samples(tmp_path, "two", [{"identity": {"stable_token": "two:sample:a"}}])
    assert set(load_country_sample_lookup(tmp_path)) == {"one:sample:a", "two:sample:a"}
