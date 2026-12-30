"""Machine chronology-review preparation tests."""

from decimal import Decimal
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.species.homo_sapiens.materialization import (
    classify_aadr_date_method,
    parse_aadr_full_date,
    parse_aadr_numeric_evidence,
    prepare_aadr_chronology_evidence,
)


@pytest.mark.parametrize(
    ("raw_value", "status", "parsed_value", "sign"),
    [
        ("0", "parsed", Decimal("0"), "zero"),
        (" -120.50 ", "parsed", Decimal("-120.50"), "negative"),
        ("−7", "parsed", Decimal("-7"), "negative"),
        ("+12", "parsed", Decimal("12"), "positive"),
        ("..", "missing", None, None),
        ("", "missing", None, None),
        ("not-a-year", "invalid", None, None),
        ("NaN", "non_finite", None, None),
        ("Infinity", "non_finite", None, None),
    ],
)
def test_numeric_evidence_preserves_raw_signed_and_null_values(
    raw_value: str,
    status: str,
    parsed_value: Decimal | None,
    sign: str | None,
) -> None:
    evidence = parse_aadr_numeric_evidence(raw_value)

    assert evidence.raw_value == raw_value
    assert evidence.status == status
    assert evidence.parsed_value == parsed_value
    assert evidence.sign == sign


def test_full_date_parser_retains_multiple_source_expressions_without_conversion() -> (
    None
):
    raw_value = " 7643-7492 calBCE (8432+-50 BP, Ua-1) "

    evidence = parse_aadr_full_date(raw_value)

    assert evidence.raw_value == raw_value
    assert evidence.status == "parsed"
    assert [
        (token.kind, token.first_value, token.second_value, token.era)
        for token in evidence.tokens
    ] == [
        ("range", Decimal("7643"), Decimal("7492"), "CALBCE"),
        ("uncertainty", Decimal("8432"), Decimal("50"), "BP"),
    ]
    assert all(
        token.normalized_start < token.normalized_end for token in evidence.tokens
    )


def test_full_date_parser_keeps_signed_range_endpoints_visible() -> None:
    evidence = parse_aadr_full_date("−12--3 BP")

    [token] = evidence.tokens
    assert token.kind == "range"
    assert token.first_value == Decimal("-12")
    assert token.second_value == Decimal("-3")
    assert not hasattr(token, "younger_bp")
    assert not hasattr(token, "older_bp")


@pytest.mark.parametrize(
    "text", ["34290±970-870 BP", "34290 +/- 970–870 BP", "34290±970−870 BP"]
)
def test_asymmetric_uncertainty_is_not_reported_as_an_independent_range(
    text: str,
) -> None:
    evidence = parse_aadr_full_date(text)
    assert evidence.status == "unparsed"
    assert evidence.tokens == ()
    assert evidence.raw_value == text


def test_partial_date_evidence_keeps_independent_token_offsets() -> None:
    from bijux_pollenomics.adna.species.homo_sapiens.materialization.projection import (
        _project_full_date_token,
    )

    text = "  100 BCE–100 CE\t (34290±970-870 BP,   1000-500 BCE)"
    evidence = parse_aadr_full_date(text)
    assert evidence.status == "partial"
    assert len(evidence.tokens) == 1
    token = evidence.tokens[0]
    assert token.kind == "range"
    assert token.raw_value == "1000-500 BCE"
    assert token.source_start is not None and token.source_end is not None
    assert (
        evidence.normalized_value[token.normalized_start : token.normalized_end]
        == token.raw_value
    )
    assert text[token.source_start : token.source_end] == token.raw_value
    assert token.source_start != token.normalized_start
    projected = _project_full_date_token(token)
    assert projected["source_start"] == token.source_start
    assert projected["source_end"] == token.source_end


def test_cross_era_without_other_tokens_is_unparsed() -> None:
    evidence = parse_aadr_full_date("100 BCE–100 CE")
    assert evidence.status == "unparsed"
    assert evidence.tokens == ()


def test_reverse_cross_era_with_independent_uncertainty_is_partial() -> None:
    evidence = parse_aadr_full_date("100 CE–100 BCE (100 ± 10 BP)")
    assert evidence.status == "partial"
    assert [token.kind for token in evidence.tokens] == ["uncertainty"]


@pytest.mark.parametrize(
    "text",
    [
        "1000 BCE–500 BCE (100 ± 10 BP)",
        "100 BCE−100 CE (100 ± 10 BP)",
        "34290±970−870 BP (100 ± 10 BP)",
    ],
)
def test_unresolved_date_next_to_supported_uncertainty_is_partial(text: str) -> None:
    evidence = parse_aadr_full_date(text)
    assert evidence.status == "partial"
    assert [token.kind for token in evidence.tokens] == ["uncertainty"]


def test_source_offsets_preserve_whitespace_within_a_token() -> None:
    text = " \t1000  -\t500   BCE "
    evidence = parse_aadr_full_date(text)
    (token,) = evidence.tokens
    assert token.source_start is not None and token.source_end is not None
    assert text[token.source_start : token.source_end] == "1000  -\t500   BCE"
    assert evidence.normalized_value[token.normalized_start : token.normalized_end] == (
        "1000 - 500 BCE"
    )


def test_retained_full_date_sources_preserve_unresolved_claims() -> None:
    from bijux_pollenomics.adna.species.homo_sapiens.materialization import (
        load_aadr_source_table,
    )

    source = os.environ.get("BIJUX_AADR_1240K_SOURCE")
    if not source:
        pytest.skip("set BIJUX_AADR_1240K_SOURCE to the verified v66 annotation file")
    table = load_aadr_source_table(
        Path(source),
        source_release="v66",
        dataset_name="1240k",
        expected_sha256="a2b204a4d1bedb9d2e2930c1402f8414c1176afb2a1634ad3d6c7b38aaf288b3",
    )
    assert len(table.rows) == 23250
    wanted = {"Oase1.AG.BY.AA", "Oase1_d.AG.BY.AA", "I5608.AG", "JK2888.AG"}
    selected = {
        row.genetic_id_raw: row for row in table.rows if row.genetic_id_raw in wanted
    }
    assert set(selected) == wanted
    for name in ("Oase1.AG.BY.AA", "Oase1_d.AG.BY.AA"):
        full_date = selected[name].chronology.full_date
        assert full_date.status == "partial"
        assert all(token.raw_value != "970-870 BP" for token in full_date.tokens)
    assert selected["I5608.AG"].chronology.full_date.status == "unparsed"
    assert selected["JK2888.AG"].chronology.full_date.status == "partial"
    for row in table.rows:
        full_date = row.chronology.full_date
        for token in full_date.tokens:
            assert token.source_start is not None and token.source_end is not None
            assert (
                " ".join(
                    full_date.raw_value[token.source_start : token.source_end].split()
                )
                == token.raw_value
            )


@pytest.mark.parametrize(
    "method",
    ["Direct", "Context", "Modern", "Historical", "Method", "unclassified"],
)
def test_every_date_method_remains_unadmitted_without_policy(method: str) -> None:
    evidence = prepare_aadr_chronology_evidence(
        date_method=classify_aadr_date_method(method),
        date_mean_bp_raw="-25",
        date_stddev_bp_raw="10",
        full_date_raw="100-50 BP",
    )

    assert evidence.evaluation_status == "review_required"
    assert evidence.refusal_reason_code == "method_specific_policy_required"
    assert not evidence.scientifically_admitted
    assert evidence.date_mean_bp.parsed_value == Decimal("-25")
    assert evidence.date_mean_bp.sign == "negative"


def test_missing_and_invalid_chronology_have_explicit_refusals() -> None:
    missing = prepare_aadr_chronology_evidence(
        date_method=classify_aadr_date_method(""),
        date_mean_bp_raw="..",
        date_stddev_bp_raw="",
        full_date_raw="..",
    )
    invalid = prepare_aadr_chronology_evidence(
        date_method=classify_aadr_date_method("Direct"),
        date_mean_bp_raw="unknown",
        date_stddev_bp_raw="20",
        full_date_raw="120-80 BP",
    )

    assert missing.evaluation_status == "refused"
    assert missing.refusal_reason_code == "source_chronology_missing"
    assert invalid.evaluation_status == "refused"
    assert invalid.refusal_reason_code == "invalid_numeric_evidence"
    assert not missing.scientifically_admitted
    assert not invalid.scientifically_admitted


def test_present_but_unparsed_full_date_still_requires_scientific_review() -> None:
    evidence = prepare_aadr_chronology_evidence(
        date_method=classify_aadr_date_method("Modern"),
        date_mean_bp_raw="0",
        date_stddev_bp_raw="0",
        full_date_raw="living participant",
    )

    assert evidence.full_date.status == "unparsed"
    assert evidence.full_date.raw_value == "living participant"
    assert evidence.evaluation_status == "review_required"
    assert not evidence.scientifically_admitted
