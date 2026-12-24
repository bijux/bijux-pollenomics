"""Exercise the public Bökesjön host and conditional exact comparison."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison import (
    workflow,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.retained import (
    verify_retained,
)


def test_source_case_and_adversarial_controls() -> None:
    root = Path(__file__).resolve().parents[6]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="regional-reference-", dir=artifacts) as directory:
        result_path = Path(directory) / "result"
        result = workflow.generate(root, result_path)
        assert result["case"]["taxa"] == ["Betula", "Fraxinus", "Ulmus"]
        assert result["case"]["counts"] == [355, 9, 11]
        assert (
            result["method_configuration"]["reveals"]["distance_weighting"]
            == "gpm neutral"
        )
        assert result["disqover_assessment"]["transport_choices"] == [
            "gpm neutral",
            "lsm unstable",
        ]
        assert result["disqover_assessment"]["fresh_r_execution"] is False
        assert result["reported_percent"] == pytest.approx(
            [78.475, 9.314, 12.211], abs=0.001
        )
        assert result["controls"]["zero_support"]["status"] == "refused"
        assert result["controls"]["missing_factor"]["status"] == "refused"
        assert result["controls"]["zero_support"]["reference_status"] == "refused"
        assert result["controls"]["missing_factor"]["reference_status"] == "refused"
        assert result["controls"]["missing_factor"]["deposition"] == [1.0]
        assert (
            result["controls"]["one_count_increase"]["current_percent"]
            != result["case"]["current_percent"]
        )
        assert sum(
            result["controls"]["zero_count"]["current_percent"]
        ) == pytest.approx(100)
        assert all(
            0 <= Fraction(value) <= Fraction(1, 2)
            for value in result["case"]["log_weight_jacobian_row_sum_fraction"]
        )
        product = result_path / "host-product"
        read_lra_product(
            product, expected_manifest_sha256=result["current_product_manifest_sha256"]
        )
        report = result_path / "comparison.json"
        report_hash = hashlib.sha256(report.read_bytes()).hexdigest()
        assert (
            verify_retained(root, result_path, expected_report_sha256=report_hash)
            == result
        )
        report.write_bytes(report.read_bytes() + b"tampered")
        with pytest.raises(ValueError, match="expected digest"):
            verify_retained(root, result_path, expected_report_sha256=report_hash)
        original = report.read_bytes()[: -len(b"tampered")]
        altered = json.loads(original)
        altered["controls"]["one_count_increase"] = altered["case"]
        altered_bytes = json.dumps(altered, sort_keys=True).encode()
        report.write_bytes(altered_bytes)
        with pytest.raises(ValueError, match="count perturbation"):
            verify_retained(
                root,
                result_path,
                expected_report_sha256=hashlib.sha256(altered_bytes).hexdigest(),
            )
        altered = json.loads(original)
        altered["controls"]["missing_factor"]["deposition"] = [1.0, 1.0]
        altered_bytes = json.dumps(altered, sort_keys=True).encode()
        report.write_bytes(altered_bytes)
        with pytest.raises(ValueError, match="refusal controls"):
            verify_retained(
                root,
                result_path,
                expected_report_sha256=hashlib.sha256(altered_bytes).hexdigest(),
            )
        altered = json.loads(original)
        altered["controls"]["zero_count"]["current_percent"][0] = 1e-12
        altered["controls"]["zero_count"]["signed_error_rational"][0] = str(
            Fraction.from_float(1e-12)
        )
        altered_bytes = json.dumps(altered, sort_keys=True).encode()
        report.write_bytes(altered_bytes)
        with pytest.raises(ValueError, match="exceeds its tolerance"):
            verify_retained(
                root,
                result_path,
                expected_report_sha256=hashlib.sha256(altered_bytes).hexdigest(),
            )
        report.write_bytes(original)
        factors = product / "numerical/deposition_factors.csv"
        factors.write_bytes(factors.read_bytes() + b"tampered")
        with pytest.raises(ValueError):
            read_lra_product(
                product,
                expected_manifest_sha256=result["current_product_manifest_sha256"],
            )


def test_stale_source_identity_refuses_before_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[6]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="regional-source-refusal-", dir=artifacts
    ) as directory:
        destination = Path(directory) / "result"
        monkeypatch.setattr(workflow, "REQUEST_SHA256", "0" * 64)
        with pytest.raises(ValueError, match="source request identity changed"):
            workflow.generate(root, destination)
        assert not destination.exists()


def test_published_comparison_and_product_match_the_governed_pin() -> None:
    root = Path(__file__).resolve().parents[6]
    output = root / "reports/science/pollen-reconstruction/swedish-regional-comparison"
    lock = json.loads((root / "reports/source-lock.json").read_bytes())
    relative = (output / "comparison.json").relative_to(root).as_posix()
    expected = lock["sources"][relative]
    assert (
        expected == "b0e457f62ac9241e2405de03f42c450daf8be82061dbbfce06e2f22ab5221200"
    )
    report = verify_retained(root, output, expected_report_sha256=expected)
    assert (
        report["current_product_manifest_sha256"]
        == "fc62507079cbc8897772e1c389e38d7409ef53036e03fc060d8024d901f296d8"
    )
