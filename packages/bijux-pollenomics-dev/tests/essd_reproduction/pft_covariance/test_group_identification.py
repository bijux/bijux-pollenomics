"""Source-bound controls for finite PFT grouping and printed SE arithmetic."""

from __future__ import annotations

from copy import deepcopy
import csv
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import io
import json
import os
from pathlib import Path
from typing import Any
import zipfile

import pytest

from bijux_pollenomics_dev.essd_reproduction import pft_crosswalk as source
from bijux_pollenomics_dev.essd_reproduction.pft_covariance.group_identification import (
    GROUPS,
    TAXA,
    Window,
    analyze,
    assess_errors,
    check_with_lean,
    propose,
    read_archive,
    verify_archive,
    verify_source_fit,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)


@pytest.fixture(scope="module")
def checker() -> Path:
    """Use the same compiled checker selected for the governed formal consumer."""
    path = os.environ.get("BIJUX_LRA_BINARY_GROUPING_CHECKER")
    if not path:
        pytest.skip("compiled binary grouping checker not selected")
    return Path(path)


def test_source_certificates_and_printed_error_squares(checker: Path) -> None:
    """Reopen every archive row independently of the maintained producer parser."""
    assert checker == Path(os.environ["BIJUX_LRA_BINARY_GROUPING_CHECKER"])
    product: dict[str, Any] = analyze(ROOT, checker)
    assert product["grouping_equal_across_windows"] is True
    assert len(product["windows"]) == 25
    assert len(product["source_certificates"]) == 25
    total = 0
    max_mean = Decimal(0)
    max_se = Decimal(0)
    lower, upper = Fraction(-1, TAXA - 1), Fraction(1)
    payload = (ROOT / source.ARCHIVE).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == source.PINNED[source.ARCHIVE]
    with zipfile.ZipFile(io.BytesIO(payload)) as archive, localcontext() as context:
        context.prec = 200
        for window, certificate in zip(
            product["windows"], product["source_certificates"], strict=True
        ):
            number = window["window"]
            mean_name = f"LANDCLIMII.RV.means.JUN2021/TW{number}.RV.estimates.jun21.csv"
            error_name = f"LANDCLIMII.RV.standarderrors.JUN2021/TW{number}.RV.standarderrors.jun21.csv"
            means = list(
                csv.DictReader(io.StringIO(archive.read(mean_name).decode("utf-8-sig")))
            )
            errors = list(
                csv.DictReader(
                    io.StringIO(archive.read(error_name).decode("utf-8-sig"))
                )
            )
            assert len(means) == len(errors) == 420
            assert [row["LCGRID_ID"] for row in means] == [
                row["LCGRID_ID"] for row in errors
            ]
            names = product["input_taxa"]
            groups = certificate["groups"]
            names_out = [group["name"] for group in window["output_groups"]]
            row_lower, row_upper = Fraction(-1, TAXA - 1), Fraction(1)
            for group in groups:
                count = sum(group["bits"])
                if count > 1:
                    row_lower = max(row_lower, Fraction(-1, count - 1))
            for mean, error in zip(means, errors, strict=True):
                for j, group in enumerate(groups):
                    bits = group["bits"]
                    selected = [
                        name for name, bit in zip(names, bits, strict=True) if bit
                    ]
                    residual = abs(
                        sum((Decimal(mean[name]) for name in selected), Decimal(0))
                        - Decimal(mean[names_out[j]])
                    )
                    component_errors = [Decimal(error[name]) for name in selected]
                    sum_squares = sum(
                        (value**2 for value in component_errors), Decimal(0)
                    )
                    signed_residual = Decimal(error[names_out[j]]) ** 2 - sum_squares
                    squared = abs(signed_residual)
                    cross = sum(component_errors, Decimal(0)) ** 2 - sum_squares
                    if cross > 0:
                        row_lower = max(
                            row_lower,
                            Fraction(signed_residual - Decimal("1e-9"))
                            / Fraction(cross),
                        )
                        row_upper = min(
                            row_upper,
                            Fraction(signed_residual + Decimal("1e-9"))
                            / Fraction(cross),
                        )
                    assert residual <= Decimal("1e-9")
                    assert squared <= Decimal("1e-9")
                    max_mean = max(max_mean, residual)
                    max_se = max(max_se, squared)
                    total += 1
            assert (
                Fraction(window["squared_se"]["common_correlation_lower"]) == row_lower
            )
            assert (
                Fraction(window["squared_se"]["common_correlation_upper"]) == row_upper
            )
            lower = max(lower, row_lower)
            upper = min(upper, row_upper)
    assert total == 168_000
    assert max_mean == Decimal("7.4e-14")
    assert max_se == Decimal("1.89444336733300678031e-10")
    assert Fraction(product["common_correlation_lower"]) == lower
    assert Fraction(product["common_correlation_upper"]) == upper
    assert lower <= 0 <= upper
    verify_archive(ROOT, product, checker)
    published = (
        ROOT
        / "reports/science/publication-correspondence/pft-crosswalk/group-identification"
    )
    certificate_bytes = (published / "certificates.json").read_bytes()
    summary = json.loads((published / "report.json").read_bytes())
    assert (
        summary["certificate_product"]["sha256"]
        == hashlib.sha256(certificate_bytes).hexdigest()
    )
    assert summary["certificate_product"]["bytes"] == len(certificate_bytes)
    published_product = json.loads(certificate_bytes)
    verify_archive(ROOT, published_product, checker)
    assert summary["schema_version"] == "landclim-group-identification-summary.v1"
    assert summary["dataset_doi"] == "10.1594/PANGAEA.937075"
    assert summary["source_path"] == source.ARCHIVE.as_posix()
    assert summary["source_sha256"] == source.PINNED[source.ARCHIVE]
    assert Fraction(summary["mean_tolerance"]) == Fraction(1, 10**9)
    assert Fraction(summary["squared_se_tolerance"]) == Fraction(1, 10**9)
    assert summary["window_count"] == 25
    assert summary["rows_per_window"] == 420
    assert summary["input_taxa_count"] == TAXA
    assert summary["output_group_count"] == GROUPS
    assert summary["squared_se_comparisons"] == total
    assert summary["grouping_equal_across_windows"] is True
    assert summary["output_groups"] == published_product["windows"][0]["output_groups"]
    assert summary["certificate_product"]["path"] == "certificates.json"
    assert summary["historical_transform_authenticated"] is False
    assert summary["ecological_grouping_authenticated"] is False
    assert summary["historical_independence_authenticated"] is False
    assert Fraction(summary["max_mean_residual"]) == Fraction(max_mean)
    assert Fraction(summary["max_squared_se_residual"]) == Fraction(max_se)
    assert Fraction(summary["common_correlation_lower"]) == lower
    assert Fraction(summary["common_correlation_upper"]) == upper
    changed = deepcopy(product)
    changed["windows"][0]["squared_se"]["comparisons"] -= 1
    with pytest.raises(ValueError, match="differs from source replay"):
        verify_archive(ROOT, changed, checker)


def test_checker_rejects_changed_bits_duplicate_columns_and_missing_support(
    checker: Path,
) -> None:
    """A source witness cannot survive changed groups or a degenerate separator."""
    assert checker == Path(os.environ["BIJUX_LRA_BINARY_GROUPING_CHECKER"])
    window = read_archive(ROOT)[0]
    proposal: dict[str, Any] = propose(window)
    verify_source_fit(window, proposal)
    check_with_lean([proposal], checker)
    group = proposal["groups"][0]
    changed = deepcopy(proposal)
    changed["groups"][0]["bits"][0] = 1 - group["bits"][0]
    with pytest.raises(ValueError, match="fit every source row"):
        verify_source_fit(window, changed)
    with pytest.raises(ValueError, match="Lean grouping checker refused"):
        check_with_lean([changed], checker)
    boolean = deepcopy(proposal)
    boolean["matrix"][0][0] = True
    with pytest.raises(ValueError, match="exact integer source dimensions"):
        verify_source_fit(window, boolean)
    duplicate = deepcopy(proposal)
    for row in duplicate["matrix"]:
        row[1] = row[0]
    with pytest.raises(ValueError, match="Lean grouping checker refused"):
        check_with_lean([duplicate], checker)
    with pytest.raises(ValueError, match="source values"):
        verify_source_fit(window, duplicate)
    incomplete = replace(window, ids=window.ids[:-1], means=window.means[:-1])
    with pytest.raises(ValueError, match="Complete unique source rows"):
        verify_source_fit(incomplete, proposal)
    duplicate_selection = deepcopy(proposal)
    duplicate_selection["selected_rows"][1] = duplicate_selection["selected_rows"][0]
    with pytest.raises(ValueError, match="distinct and present"):
        verify_source_fit(window, duplicate_selection)
    missing = deepcopy(proposal)
    missing["matrix"].pop()
    with pytest.raises(ValueError, match="Lean grouping checker refused"):
        check_with_lean([missing], checker)
    weak = deepcopy(proposal)
    weak["tolerance"] = abs(weak["scale"])
    with pytest.raises(ValueError, match="Lean grouping checker refused"):
        check_with_lean([weak], checker)
    wrong_order = deepcopy(proposal)
    wrong_order["groups"][0], wrong_order["groups"][1] = (
        wrong_order["groups"][1],
        wrong_order["groups"][0],
    )
    with pytest.raises(ValueError, match="targets differ"):
        verify_source_fit(window, wrong_order)


def test_zero_support_does_not_create_correlation_evidence() -> None:
    """Zero terms retain no correlation information and nonzero outputs refuse."""
    empty = tuple(Decimal(0) for _ in range(TAXA + GROUPS))
    window = Window(1, (), ("grid",), (empty,), (empty,))
    groups = [[0] * TAXA for _ in range(GROUPS)]
    result = assess_errors(window, groups)
    assert result["comparisons"] == GROUPS
    assert result["correlation_informative_rows"] == 0
    assert result["common_correlation_lower"] == "-1/30"
    assert result["common_correlation_upper"] == "1/1"
    bad = list(empty)
    bad[TAXA] = Decimal(1)
    with pytest.raises(ValueError, match="squared SEs differ"):
        assess_errors(Window(1, (), ("grid",), (empty,), (tuple(bad),)), groups)
