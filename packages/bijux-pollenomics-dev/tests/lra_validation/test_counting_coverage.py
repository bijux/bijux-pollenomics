"""Reject altered scientific protocols and unsafe retained-review destinations."""

import csv
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.counting_coverage import run_counting_coverage
from bijux_pollenomics_dev.lra_validation.counting_coverage_verification import (
    verify_counting_coverage,
)


def test_altered_counting_protocol_is_refused_before_simulation(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[4]
    packet = Path(
        os.environ.get(
            "BIJUX_COUNTING_COVERAGE_FIXTURE",
            repository / "data/synthetic-validation/finite-count-coverage",
        )
    )
    shutil.copytree(packet, tmp_path / "packet")
    protocol = tmp_path / "packet/protocol.json"
    protocol.write_bytes(protocol.read_bytes() + b" ")
    output = tmp_path / "artifacts/counting"
    with pytest.raises(ValueError, match="frozen scientific contract"):
        run_counting_coverage(
            repository=tmp_path,
            protocol=protocol,
            output=output,
            source_candidate="0" * 40,
            plan_sha256="0" * 64,
        )
    assert not output.exists()


def test_review_output_cannot_overwrite_source(tmp_path: Path) -> None:
    output = tmp_path / "source.json"
    output.write_text("preserved")
    with pytest.raises(ValueError, match="absent artifacts file"):
        verify_counting_coverage(
            repository=tmp_path,
            protocol_path=tmp_path / "protocol.json",
            products=tmp_path / "products",
            output=output,
        )
    assert output.read_text() == "preserved"


def test_review_output_cannot_escape_repository(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="owned by the repository"):
        verify_counting_coverage(
            repository=tmp_path,
            protocol_path=tmp_path / "protocol.json",
            products=tmp_path / "products",
            output=tmp_path.parent / "escaped-review.json",
        )


@pytest.fixture
def retained_counting_review(tmp_path: Path) -> tuple[Path, Path]:
    repository = Path(__file__).resolve().parents[4]
    source = Path(
        os.environ.get(
            "BIJUX_COUNTING_COVERAGE_FIXTURE",
            repository / "data/synthetic-validation/finite-count-coverage",
        )
    )
    products = tmp_path / "products"
    products.mkdir()
    for name in (
        "protocol.json",
        "report.json",
        "replicate-taxon-results.csv",
        "actual-multinomial-draws.jsonl",
    ):
        shutil.copyfile(source / name, products / name)
    return products / "protocol.json", products


def _review(tmp_path: Path, inputs: tuple[Path, Path]) -> dict[str, Any]:
    protocol, products = inputs
    return verify_counting_coverage(
        repository=tmp_path,
        protocol_path=protocol,
        products=products,
        output=tmp_path / "artifacts/review.json",
    )


def _read_rows(products: Path) -> tuple[list[str], list[dict[str, str]]]:
    with (products / "replicate-taxon-results.csv").open(newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        assert reader.fieldnames is not None
        return list(reader.fieldnames), rows


def _write_rows(products: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    with (products / "replicate-taxon-results.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_review_recomputes_retained_draws_and_distinguishes_zero_count_from_zero_se(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    result = _review(tmp_path, retained_counting_review)
    assert (
        result["draws_reviewed"],
        result["marginals_reviewed"],
        result["scalar_cover_and_variance_comparisons"],
    ) == (3000, 30000, 60000)
    _, rows = _read_rows(retained_counting_review[1])
    assert any(
        r["zero_pooled_count"] == "True" and r["zero_standard_error"] == "True"
        for r in rows
    )
    assert any(
        r["zero_pooled_count"] == "False" and r["zero_standard_error"] == "False"
        for r in rows
    )


def test_review_refuses_repeated_draw_keys(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    path = retained_counting_review[1] / "actual-multinomial-draws.jsonl"
    lines = path.read_text().splitlines()
    lines[:1000] = [lines[0]] * 1000
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="Duplicate or unexpected draw key"):
        _review(tmp_path, retained_counting_review)
    assert not (tmp_path / "artifacts/review.json").exists()


def test_checked_draw_pairing_at_counting_review(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    checker = os.environ.get("BIJUX_LRA_PAIRING_CHECKER")
    if checker is None:
        pytest.skip("Compiled pairing checker was not selected")
    protocol, products = retained_counting_review
    design = json.loads(protocol.read_bytes())
    cases = {case["name"]: i for i, case in enumerate(design["cases"])}
    path = products / "actual-multinomial-draws.jsonl"
    lines = path.read_text().splitlines()

    def checked(sample: list[str], accepted: bool) -> None:
        draws = [json.loads(line) for line in sample]
        keys = [
            {
                "numerator": cases[draw["case"]] * design["replicates_per_case"]
                + draw["replicate"],
                "denominator": 1,
            }
            for draw in draws
        ]
        request = {
            "localKeys": keys,
            "regionalKeys": keys,
            "mapping": list(range(len(keys))),
        }
        result = subprocess.run(
            [checker],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) == (
            (0, b"accepted\n") if accepted else (1, b"rejected\n")
        )

    checked(lines[:3], True)
    assert _review(tmp_path, retained_counting_review)["draws_reviewed"] == 3000
    (tmp_path / "artifacts/review.json").unlink()
    lines[1] = lines[0]
    checked(lines[:3], False)
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="Duplicate or unexpected draw key"):
        _review(tmp_path, retained_counting_review)


def test_review_refuses_orphan_marginal_key(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    products = retained_counting_review[1]
    fields, rows = _read_rows(products)
    rows[0]["replicate"] = "1000"
    _write_rows(products, fields, rows)
    with pytest.raises(ValueError, match="Marginal keys"):
        _review(tmp_path, retained_counting_review)


@pytest.mark.parametrize("kind", ["interval", "zero_count", "zero_se"])
def test_review_refuses_consistently_relabelled_outcome_and_summary(
    tmp_path: Path, retained_counting_review: tuple[Path, Path], kind: str
) -> None:
    products = retained_counting_review[1]
    report_path = products / "report.json"
    report = json.loads(report_path.read_text())
    case = report["cases"][0]
    taxon = case["metrics"][0]["taxon"]
    fields, rows = _read_rows(products)
    selected = [
        row
        for row in rows
        if row["case"] == case["case"]["name"] and row["taxon"] == taxon
    ]
    assert len(selected) == 1000
    for row in selected:
        if kind == "interval":
            row.update(
                unclipped_wald_lower="0", unclipped_wald_upper="1", truth_covered="True"
            )
        elif kind == "zero_count":
            assert int(row["pooled_count"]) > 0
            row["zero_pooled_count"] = "True"
        else:
            assert float(row["standard_error"]) > 0
            row["zero_standard_error"] = "True"
    if kind == "interval":
        case["metrics"][0].update(
            covered=1000, coverage=1.0, coverage_monte_carlo_standard_error=0.0
        )
    elif kind == "zero_count":
        case["metrics"][0]["zero_pooled_count_replicates"] = 1000
    else:
        case["metrics"][0]["zero_standard_error_replicates"] = 1000
    _write_rows(products, fields, rows)
    report_path.write_text(json.dumps(report))
    with pytest.raises(
        ValueError, match="Wald interval|Zero pooled count|Zero standard error"
    ):
        _review(tmp_path, retained_counting_review)
    assert not (tmp_path / "artifacts/review.json").exists()


def _recalculate_case_report(
    products: Path, rows: list[dict[str, str]]
) -> tuple[int, int]:
    path = products / "report.json"
    report = json.loads(path.read_text())
    case = report["cases"][0]
    first_metric = case["metrics"][0]
    original_covered = first_metric["covered"]
    for metric in case["metrics"]:
        selected = [
            row
            for row in rows
            if row["case"] == case["case"]["name"] and row["taxon"] == metric["taxon"]
        ]
        n = len(selected)
        values = [float(row["cover"]) for row in selected]
        truth = float(selected[0]["truth"])
        mean = math.fsum(values) / n
        covered = sum(row["truth_covered"] == "True" for row in selected)
        coverage = covered / n
        metric.update(
            covered=covered,
            coverage=coverage,
            coverage_monte_carlo_standard_error=math.sqrt(
                coverage * (1 - coverage) / n
            ),
            bias=mean - truth,
            rmse=math.sqrt(math.fsum((value - truth) ** 2 for value in values) / n),
            empirical_variance=math.fsum((value - mean) ** 2 for value in values)
            / (n - 1),
            mean_plugin_counting_variance=math.fsum(
                float(row["counting_variance"]) for row in selected
            )
            / n,
            zero_pooled_count_replicates=sum(
                row["zero_pooled_count"] == "True" for row in selected
            ),
            zero_standard_error_replicates=sum(
                row["zero_standard_error"] == "True" for row in selected
            ),
        )
    path.write_text(json.dumps(report))
    return original_covered, first_metric["covered"]


def test_review_refuses_coherent_replacement_of_retained_miss(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    protocol_path, products = retained_counting_review
    protocol = json.loads(protocol_path.read_text())
    case, taxon = protocol["cases"][0]["name"], protocol["taxon_axis"][0]
    fields, rows = _read_rows(products)
    target = next(
        row["replicate"]
        for row in rows
        if row["case"] == case
        and row["taxon"] == taxon
        and row["truth_covered"] == "False"
    )
    donor = next(
        row["replicate"]
        for row in rows
        if row["case"] == case
        and row["taxon"] == taxon
        and row["truth_covered"] == "True"
    )
    lookup = {
        (row["replicate"], row["taxon"]): row for row in rows if row["case"] == case
    }
    for name in protocol["taxon_axis"]:
        lookup[(target, name)].update(
            {
                k: v
                for k, v in lookup[(donor, name)].items()
                if k not in {"case", "replicate", "taxon"}
            }
        )
    _write_rows(products, fields, rows)
    draw_path = products / "actual-multinomial-draws.jsonl"
    draws = [json.loads(line) for line in draw_path.read_text().splitlines()]
    target_draw = next(
        row for row in draws if row["case"] == case and str(row["replicate"]) == target
    )
    donor_draw = next(
        row for row in draws if row["case"] == case and str(row["replicate"]) == donor
    )
    target_draw["site_counts"] = donor_draw["site_counts"]
    draw_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in draws)
    )
    assert _recalculate_case_report(products, rows) == (956, 957)
    with pytest.raises(
        ValueError, match="draw source differs from the retained historical packet"
    ):
        _review(tmp_path, retained_counting_review)
    assert not (tmp_path / "artifacts/review.json").exists()


def test_review_distinguishes_positive_count_from_zero_variance(
    tmp_path: Path, retained_counting_review: tuple[Path, Path]
) -> None:
    protocol_path, products = retained_counting_review
    protocol = json.loads(protocol_path.read_text())
    case, first_taxon = protocol["cases"][0]["name"], protocol["taxon_axis"][0]
    draw_path = products / "actual-multinomial-draws.jsonl"
    draws = [json.loads(line) for line in draw_path.read_text().splitlines()]
    draw = next(row for row in draws if row["case"] == case and row["replicate"] == 0)
    draw["site_counts"] = [
        [n] + [0] * (len(protocol["taxon_axis"]) - 1)
        for n in protocol["fixed_panel_totals"]
    ]
    draw_path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in draws)
    )
    fields, rows = _read_rows(products)
    for row in rows:
        if row["case"] == case and row["replicate"] == "0":
            first = row["taxon"] == first_taxon
            row.update(
                cover=str(int(first)),
                counting_variance="0.0",
                standard_error="0.0",
                unclipped_wald_lower=str(float(first)),
                unclipped_wald_upper=str(float(first)),
                truth_covered="False",
                pooled_count=str(sum(protocol["fixed_panel_totals"]) if first else 0),
                zero_pooled_count=str(not first),
                zero_standard_error="True",
            )
    _write_rows(products, fields, rows)
    _recalculate_case_report(products, rows)
    # Reaching the final historical-draw refusal confirms the scalar review admitted
    # both the positive-count/zero-variance and zero-count/zero-variance rows.
    with pytest.raises(
        ValueError, match="draw source differs from the retained historical packet"
    ):
        _review(tmp_path, retained_counting_review)
    assert not (tmp_path / "artifacts/review.json").exists()
    positive = next(
        row
        for row in rows
        if row["case"] == case
        and row["replicate"] == "0"
        and row["taxon"] == first_taxon
    )
    positive["zero_pooled_count"] = "True"
    _write_rows(products, fields, rows)
    with pytest.raises(ValueError, match="Zero pooled count flag differs"):
        _review(tmp_path, retained_counting_review)
