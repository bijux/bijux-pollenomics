"""Exact source-bound comparison margins for represented PPE parameters."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
from math import isqrt
from pathlib import Path
from typing import Any

from bijux_pollenomics_dev.source_completion.landclim_parameter_correspondence import (
    AUTHOR,
    DISPLAY_LIMIT,
    PPE_PATTERN,
    PUBLISHED,
)

RETAINED = Path(
    "docs/report/source-relations/neotoma/parameter-correspondence/report.json"
)
SOURCE_SHA256 = {
    AUTHOR: "94ae944d1bb1f09fd0234f879915ce32c3d58e1587ad04165ef545f8d13ed202",
    PUBLISHED: "6f3290a73db9d5e02c4f66a9c38fe809cbf3d1795515186b7a9f0da9843e3065",
    RETAINED: "0b869d584239390967c226a82ced03acb1e2419a8fa66b4226ff36b586147f16",
}


@dataclass(frozen=True)
class PublishedParameter:
    """An exact represented published parameter on a declared FSP axis."""

    name: str
    ppe: Fraction
    sd: Fraction
    fsp: Fraction

    def __post_init__(self) -> None:
        """Reject ambiguous names and unsupported numeric representations."""
        if (
            type(self.name) is not str
            or not self.name
            or self.name != self.name.strip()
        ):
            raise ValueError("published parameter name is invalid")
        if any(type(x) is not Fraction or x < 0 for x in (self.ppe, self.sd, self.fsp)):
            raise ValueError(
                "published parameter values must be nonnegative exact fractions"
            )


def _number(text: object) -> Fraction:
    """Parse a finite nonnegative decimal without ambient-context arithmetic."""
    if type(text) is not str or not text or len(text) > 80:
        raise ValueError("invalid represented decimal")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("invalid represented decimal") from exc
    exponent = value.as_tuple().exponent
    if (
        not value.is_finite()
        or value < 0
        or not isinstance(exponent, int)
        or abs(exponent) > 100
    ):
        raise ValueError("represented decimal is outside the supported domain")
    return Fraction(value)


def sd_comparison(
    variance: Fraction, displayed: Fraction, tolerance: Fraction
) -> dict[str, Any]:
    """Compare |sqrt(variance)-displayed| to tolerance without rounding the root.

    Decimal endpoints and variance are exact represented inputs. A 12-place
    rational enclosure is diagnostic only; the decision uses squared bounds.
    """
    if (
        any(type(value) is not Fraction for value in (variance, displayed, tolerance))
        or min(variance, displayed, tolerance) < 0
    ):
        raise ValueError("variance, displayed SD and tolerance must be nonnegative")
    lower = max(Fraction(), displayed - tolerance)
    upper = displayed + tolerance
    lower_margin = variance - lower * lower
    upper_margin = upper * upper - variance
    scale = 10**12
    root_floor = isqrt(variance.numerator * scale * scale // variance.denominator)
    root_lower = Fraction(root_floor, scale)
    root_upper = (
        root_lower
        if root_lower * root_lower == variance
        else Fraction(root_floor + 1, scale)
    )
    distance_low = max(Fraction(), root_lower - displayed, displayed - root_upper)
    distance_high = max(abs(root_lower - displayed), abs(root_upper - displayed))
    return {
        "within_tolerance": lower_margin >= 0 and upper_margin >= 0,
        "sqrt_exactly_equals_displayed": variance == displayed * displayed,
        "variance_lower_margin": str(lower_margin),
        "variance_upper_margin": str(upper_margin),
        "sqrt_enclosure": [str(root_lower), str(root_upper)],
        "tolerance_margin_enclosure": [
            str(tolerance - distance_high),
            str(tolerance - distance_low),
        ],
    }


def _snapshot(path: Path, expected: str) -> dict[str, Any]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("retained parameter input identity differs")

    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate parameter input key")
            result[key] = value
        return result

    obj = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise ValueError("parameter input must be an object")
    return obj


def pair_candidates(
    alpha: Fraction, fsp: Fraction, paper: list[PublishedParameter], tolerance: Fraction
) -> dict[str, Any]:
    """Return exact compatible/nearest-excluded sets with explicit tie handling."""
    if (
        any(type(value) is not Fraction for value in (alpha, fsp, tolerance))
        or min(alpha, fsp, tolerance) < 0
    ):
        raise ValueError("parameter and tolerance must be nonnegative")
    if len({row.name for row in paper}) != len(paper):
        raise ValueError("published parameter names are not unique")
    compatible = [(row.name, abs(alpha - row.ppe)) for row in paper if row.fsp == fsp]
    selected = [
        (name, distance) for name, distance in compatible if distance <= tolerance
    ]
    excluded = [
        (name, distance) for name, distance in compatible if distance > tolerance
    ]
    nearest_distance = min((distance for _, distance in excluded), default=None)
    return {
        "within_names": [name for name, _ in selected],
        "within_margins": {
            name: str(tolerance - distance) for name, distance in selected
        },
        "nearest_excluded_names": [
            name for name, distance in excluded if distance == nearest_distance
        ],
        "nearest_excluded_margin": str(nearest_distance - tolerance)
        if nearest_distance is not None
        else None,
        "different_fsp_excluded_count": len(paper) - len(compatible),
    }


def assess(
    repository: Path, *, tolerance: Fraction = Fraction(DISPLAY_LIMIT)
) -> dict[str, Any]:
    """Assess pinned input rows exactly, preserving the retained publisher result.

    This binds represented values only; source truth, scientific admission and
    taxonomy remain external premises. Changed tolerance is hypothetical.
    """
    if type(tolerance) is not Fraction or tolerance < 0:
        raise ValueError("tolerance must be an exact nonnegative Fraction")
    author = _snapshot(repository / AUTHOR, SOURCE_SHA256[AUTHOR])
    published = _snapshot(repository / PUBLISHED, SOURCE_SHA256[PUBLISHED])
    retained = _snapshot(repository / RETAINED, SOURCE_SHA256[RETAINED])
    if (
        author["schema_version"] != "swedish-landclim-author-parameter-binding.v1"
        or published["parameter_row_count"] != 31
        or author["author_target_count"] != 31
    ):
        raise ValueError("retained source profile differs")
    paper: list[PublishedParameter] = []
    for row in published["rows"]:
        text = row["parameter_ppe_source_text"]
        match = PPE_PATTERN.fullmatch(text)
        if match is None:
            raise ValueError("published parameter text differs")
        paper.append(
            PublishedParameter(
                name=row["parameter_source_name"],
                ppe=_number(match.group(1)),
                sd=_number(match.group(2)),
                fsp=_number(row["parameter_fsp_source_text"].rstrip("*")),
            )
        )
    reference = {row["author_target"]: row for row in retained["rows"]}
    if len(paper) != 31 or len(author["parameters"]) != 31 or len(reference) != 31:
        raise ValueError("retained parameter roster differs")
    names = {row.name: row for row in paper}
    if len(names) != 31:
        raise ValueError("published parameter names are not unique")
    results = []
    for row in author["parameters"]:
        target = row["author_target"]
        expected = reference[target]
        alpha, fsp = (
            _number(row["alpha_source_text"]),
            _number(row["fall_speed_source_text"]),
        )
        pairing = pair_candidates(alpha, fsp, paper, tolerance)
        paired_name = expected["published_parameter_name"]
        matched = names[paired_name]
        sd = sd_comparison(
            _number(row["alpha_variance_source_text"]), matched.sd, tolerance
        )
        if tolerance == Fraction(DISPLAY_LIMIT) and (
            pairing["within_names"] != [paired_name]
            or sd["within_tolerance"]
            != (expected["sd_display_correspondence"] == "within_three_decimal_display")
        ):
            raise ValueError("exact result disagrees with retained correspondence")
        results.append(
            {
                "author_target": target,
                "retained_published_name": paired_name,
                "author_alpha": str(alpha),
                "published_ppe": str(matched.ppe),
                "author_variance": str(_number(row["alpha_variance_source_text"])),
                "published_sd": str(matched.sd),
                "author_fsp": str(fsp),
                "alpha_pairing": pairing,
                "sd": sd,
            }
        )
    if len({row["author_target"] for row in results}) != 31:
        raise ValueError("duplicate author target")
    unique_names = [
        row["alpha_pairing"]["within_names"][0]
        for row in results
        if len(row["alpha_pairing"]["within_names"]) == 1
    ]
    one_to_one = len(unique_names) == 31 and len(set(unique_names)) == 31
    included = [
        (Fraction(margin), row["author_target"], name)
        for row in results
        for name, margin in row["alpha_pairing"]["within_margins"].items()
    ]
    excluded = [
        (
            Fraction(row["alpha_pairing"]["nearest_excluded_margin"]),
            row["author_target"],
            name,
        )
        for row in results
        if row["alpha_pairing"]["nearest_excluded_margin"] is not None
        for name in row["alpha_pairing"]["nearest_excluded_names"]
    ]

    def closest(rows: list[tuple[Fraction, str, str]]) -> dict[str, Any] | None:
        if not rows:
            return None
        distance = min(row[0] for row in rows)
        return {
            "margin": str(distance),
            "pairs": [
                {"author_target": target, "published_name": name}
                for value, target, name in rows
                if value == distance
            ],
        }

    return {
        "schema_version": "landclim-exact-parameter-margins.v1",
        "units": {
            "alpha_and_sd": "relative pollen productivity",
            "variance_margins": "squared relative pollen productivity",
            "fsp": "m/s",
        },
        "tightest_alpha_inclusion": closest(included),
        "nearest_same_fsp_exclusion": closest(excluded),
        "matching_status": "unique_one_to_one"
        if one_to_one
        else "ambiguous_or_incomplete",
        "source_sha256": {str(key): value for key, value in SOURCE_SHA256.items()},
        "tolerance": str(tolerance),
        "scope": "represented inputs only; not source or taxonomy admission",
        "rows": results,
    }
