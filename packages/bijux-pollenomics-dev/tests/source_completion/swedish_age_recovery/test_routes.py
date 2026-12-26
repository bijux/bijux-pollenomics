"""Age routes are exclusive, source-owned and preserve refused alternatives."""

from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery.routes import (
    classify_refused_sample,
)


def claim(key: str, **fields: Any) -> dict[str, Any]:
    return {
        "chronology_claim_id": key,
        "subject_id": "sample",
        "subject_type": "sample",
        "source_age_type": None,
        "source_age_value": None,
        "source_age_younger": None,
        "source_age_older": None,
        "refusal_reason": None,
        "comparability_status": "unresolved",
        **fields,
    }


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        ([], "no_source_age_claim"),
        ([claim("a")], "no_typed_or_numeric_age"),
        (
            [claim("a", source_age_type="Varve years BP", source_age_value=0)],
            "varve_only",
        ),
        (
            [claim("a", source_age_type="Radiocarbon years BP", source_age_value=3)],
            "radiocarbon_only",
        ),
        (
            [
                claim("a", refusal_reason="negative_bp", source_age_value=-1),
                claim(
                    "b",
                    refusal_reason="negative_bp",
                    source_age_value=0,
                    source_age_younger=-1,
                ),
            ],
            "negative_refused_point",
        ),
        (
            [
                claim(
                    "a",
                    refusal_reason="negative_bp",
                    source_age_value=0,
                    source_age_younger=-1,
                )
            ],
            "nonnegative_point_refused_negative_bound",
        ),
        (
            [claim("a", refusal_reason="negative_bp", source_age_value=None)],
            "unresolved_negative_point",
        ),
        ([claim("a", source_age_type="other", source_age_value=0)], "unresolved_other"),
    ],
)
def test_route_uses_all_claims_without_imputing_an_age(
    claims: list[dict[str, Any]], expected: str
) -> None:
    result = classify_refused_sample("sample", claims)
    assert result.route == expected
    assert result.claim_ids == tuple(sorted(c["chronology_claim_id"] for c in claims))


def test_claim_order_and_refused_alternatives_are_preserved() -> None:
    claims = [
        claim(
            "b", refusal_reason="negative_bp", source_age_value=1, source_age_younger=-1
        ),
        claim("a", refusal_reason="other", source_age_value=-2),
    ]
    first = classify_refused_sample("sample", claims)
    assert first == classify_refused_sample("sample", list(reversed(claims)))
    assert first.secondary_reasons == ("negative_bp", "other")


@pytest.mark.parametrize(
    "claims",
    [
        [claim("a"), claim("a")],
        [claim("a", subject_id="other")],
        [claim("a", refusal_reason="")],
    ],
)
def test_invalid_or_foreign_claim_identity_is_rejected(
    claims: list[dict[str, Any]],
) -> None:
    with pytest.raises(ValueError):
        classify_refused_sample("sample", claims)


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), "0"])
def test_invalid_source_age_value_is_not_interpreted_as_missing_or_zero(
    value: object,
) -> None:
    with pytest.raises(ValueError):
        classify_refused_sample("sample", [claim("a", source_age_value=value)])


def test_missing_field_is_not_a_source_null() -> None:
    row = claim("a")
    del row["source_age_type"]
    with pytest.raises(ValueError):
        classify_refused_sample("sample", [row])


def test_comparable_claim_cannot_be_attributed_to_a_refused_sample() -> None:
    with pytest.raises(ValueError):
        classify_refused_sample(
            "sample", [claim("a", comparability_status="comparable")]
        )


def test_negative_refusal_without_negative_source_is_unresolved() -> None:
    result = classify_refused_sample(
        "sample", [claim("a", refusal_reason="negative_bp", source_age_value=0)]
    )
    assert result.route == "unresolved_negative_point"


@pytest.mark.parametrize("state", [None, [], "unknown"])
def test_unknown_comparability_is_not_a_refusal(state: object) -> None:
    with pytest.raises(ValueError):
        classify_refused_sample("sample", [claim("a", comparability_status=state)])
