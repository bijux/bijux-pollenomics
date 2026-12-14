"""Source-site support remains distinct from dated events and site envelopes."""

import csv
from fractions import Fraction
import io
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.sead import site_support as reader
from bijux_pollenomics_dev.source_completion.sead import temporal_support


def test_retained_site_gap_and_claim_credit() -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    result = reader.site_support(repository, "3840")
    assert result["phases_bp"] == [(82, 83), (105, 107)]
    assert result["gaps_bp"] == [(84, 104)]
    assert result["covered_integer_years"] == 5
    assert len(result["claim_coverage"]) == 79
    assert (
        sum(
            Fraction(row["equal_credit_numerator"], row["equal_credit_denominator"])
            for row in result["claim_coverage"]
        )
        == 5
    )
    assert "not continuous occupation" in result["limitations"]
    assert all(
        screen["claim_id"].startswith(f"sead:{result['site_uuid']}:")
        and screen["context_only"] is True
        for screen in result["one_sided_from_screens"]
    )
    split_site = reader.site_support(repository, "4098")
    assert any(
        row["claim_id"].endswith(":dating_range:8")
        and row["phase_bp"] == [215, 565]
        and row["remaining_supported_years"] == 348
        for row in split_site["individual_withdrawal_splits"]
    )


def test_claim_identity_is_preserved_for_conditional_screens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = {
        "site_source_ids": {"one": "1", "two": "2"},
        "sites": {
            "one": {
                "phases": [],
                "gaps": [],
                "support": {},
                "splits": [],
                "credit": {},
                "exclusive": {},
            }
        },
        "from_claim_ids": ["sead:one:dating:1", "sead:two:dating:2"],
        "from_inputs": [([], "From", 2007), ([], "From", 1900)],
        "from": [{"context_only": True}, {"context_only": True}],
    }
    monkeypatch.setattr(reader, "retained", lambda _root: source)
    assert reader.site_support(Path("."), "1")["one_sided_from_screens"] == [
        {
            "claim_id": "sead:one:dating:1",
            "source_qualifier": "From",
            "source_year_ad": 2007,
            "context_only": True,
        }
    ]
    with pytest.raises(ValueError, match="missing or ambiguous"):
        reader.site_support(Path("."), "missing")


def test_equal_size_site_inventory_cannot_hide_a_substituted_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(root)))
    original_source = temporal_support._source

    def replace_site(root: Path, path: str) -> bytes:
        raw = original_source(root, path)
        if path != "docs/report/source-relations/sead/interval-sets/sites.csv":
            return raw
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        rows[-1]["site_uuid"] = rows[0]["site_uuid"]
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue().encode()

    monkeypatch.setattr(temporal_support, "_source", replace_site)
    with pytest.raises(ValueError, match="Site inventory identities differ"):
        temporal_support.retained(repository)
