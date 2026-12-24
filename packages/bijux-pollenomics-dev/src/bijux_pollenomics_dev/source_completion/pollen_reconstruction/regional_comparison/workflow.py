"""Compare a source-qualified Swedish regional result with an exact reference."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tarfile
from typing import Any

from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.inputs.lock_custody import prepare_current_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from . import reference
from .reference import exact_cover, log_weight_conditioning, ratio_sensitivity_bounds

REQUEST = Path(
    "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
)
PRODUCT = REQUEST.parent
REQUEST_SHA256 = "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c"
PRODUCT_SHA256 = "7955b4a0480a08cc59654f36c4081720a72a3be65e05fb007a112ee6241b81ae"
HISTORICAL_LOCK = Path(
    "data/provenance/dependency-locks/df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)
DISQOVER_ARCHIVE = Path("packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
DISQOVER_SHA256 = "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c"


def _disqover_assessment(repository: Path) -> dict[str, object]:
    """Inspect the retained reference source without claiming a fresh R run."""
    archive = repository / DISQOVER_ARCHIVE
    archive_bytes = archive.read_bytes()
    if hashlib.sha256(archive_bytes).hexdigest() != DISQOVER_SHA256:
        raise ValueError("DISQOVER source archive identity differs")
    with tarfile.open(archive, "r:gz") as bundle:
        contents = {}
        for name in ("REVEALS.R", "dispersal_models.R"):
            member = bundle.getmember("disqover/R/" + name)
            if not member.isfile() or member.size > 1024 * 1024:
                raise ValueError("DISQOVER regional source member is unsafe")
            stream = bundle.extractfile(member)
            if stream is None:
                raise ValueError("DISQOVER regional source member is absent")
            contents[name] = stream.read()
    if (
        b"gpm neutral" not in contents["REVEALS.R"]
        or b'if (dwm=="gpm neutral")' not in contents["dispersal_models.R"]
        or b'else if (dwm=="lsm unstable")' not in contents["dispersal_models.R"]
    ):
        raise ValueError("DISQOVER declared transport choices differ")
    if archive.read_bytes() != archive_bytes:
        raise ValueError("DISQOVER archive changed during inspection")
    return {
        "archive_sha256": DISQOVER_SHA256,
        "regional_source_sha256": hashlib.sha256(contents["REVEALS.R"]).hexdigest(),
        "dispersal_source_sha256": hashlib.sha256(
            contents["dispersal_models.R"]
        ).hexdigest(),
        "source_license": "GPL-2.0-or-later; see packages/bijux-pollenomics-lra/NOTICE",
        "transport_choices": ["gpm neutral", "lsm unstable"],
        "matching_requirement": "The transport model, axes and physical inputs must match; Gaussian-plume and Lagrangian-stochastic outputs are not interchangeable.",
        "fresh_r_execution": False,
        "independence": "The maintained Python engine is an adaptation of DISQOVER, so historical parity is not independent implementation evidence.",
    }


def compare(
    taxa: list[str], counts: list[int], ppe: list[float], factors: list[float]
) -> dict[str, Any]:
    """Compare B1 outputs with an independent exact represented-input ratio."""
    if not taxa or len(set(taxa)) != len(taxa) or any(not name for name in taxa):
        raise ValueError("unique taxon axis required")
    expected = exact_cover(counts, ppe, factors)
    actual = reveals_cover(counts, ppe, factors, round_digits=None)
    if len(taxa) != len(expected):
        raise ValueError("taxon and numerical axes differ")
    bounds = ratio_sensitivity_bounds(expected, Fraction(1, 100))
    differences = [
        Fraction.from_float(float(value)) - exact
        for value, exact in zip(actual, expected, strict=True)
    ]
    for output, exact, difference in zip(actual, expected, differences, strict=True):
        if exact == 0 and output != 0:
            raise ValueError("current output changed structural zero support")
        if abs(difference) > Fraction(1, 10**10):
            raise ValueError(
                "current output differs from exact represented-input reference"
            )
        if exact > 0 and (output <= 0 or abs(difference) > exact / 10**10):
            raise ValueError(
                "current output lost or materially distorted positive support"
            )
    return {
        "taxa": taxa,
        "counts": counts,
        "ppe": ppe,
        "deposition": factors,
        "current_percent": [float(value) for value in actual],
        "exact_percent_rational": [str(value) for value in expected],
        "signed_error_rational": [str(value) for value in differences],
        "absolute_tolerance_pp": "1/10000000000",
        "positive_support_relative_tolerance": "1/10000000000",
        "relative_weight_box": "1/100",
        "marginal_box_percent": [[str(low), str(high)] for low, high in bounds],
        "log_weight_jacobian_row_sum_fraction": [
            str(value) for value in log_weight_conditioning(expected)
        ],
    }


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def generate(repository: Path, destination: Path) -> dict[str, Any]:
    """Recompute and compare a permitted saved case and controlled input variants."""
    repository = repository.resolve()
    destination = require_absent_artifact_output(repository, destination)
    owner_dir = (
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/regional_comparison"
    )
    owner_paths = (owner_dir / "workflow.py", owner_dir / "reference.py")
    if (
        Path(__file__).resolve() != owner_paths[0]
        or Path(str(reference.__file__)).resolve() != owner_paths[1]
        or any(path.is_symlink() for path in owner_paths)
    ):
        raise ValueError("comparison owners do not belong to the requested repository")
    owner_hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in owner_paths
    }
    request_bytes = (repository / REQUEST).read_bytes()
    if hashlib.sha256(request_bytes).hexdigest() != REQUEST_SHA256:
        raise ValueError("Bökesjön source request identity changed")
    read_lra_product(repository / PRODUCT, expected_manifest_sha256=PRODUCT_SHA256)
    disqover = _disqover_assessment(repository)
    request = json.loads(request_bytes)
    custody = prepare_current_request(
        request, input_root=repository, archived_lock=HISTORICAL_LOCK
    )
    lock_archive = (
        Path("data/provenance/dependency-locks")
        / custody.current_lock_sha256
        / "uv.lock"
    )
    if read_regular_file(
        repository / lock_archive, max_bytes=8 * 1024 * 1024
    ) != read_regular_file(repository / "uv.lock", max_bytes=8 * 1024 * 1024):
        raise ValueError("current lock archive does not match execution lock")
    taxa = request["taxa"]
    counts = request["regional"]["samples"][0]["counts"]
    ppe = [entry["ppe"] for entry in request["parameters"]]
    if [entry["taxon"] for entry in request["parameters"]] != taxa:
        raise ValueError("source parameter axis differs from request")
    destination.mkdir(parents=True, exist_ok=False)
    product = run_lra_request(
        custody.current_request(),
        input_root=repository,
        destination=destination / "host-product",
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    factor_rows = _rows(product.directory / "numerical/deposition_factors.csv")
    if [row["index"] for row in factor_rows] != taxa:
        raise ValueError("generated factor axis differs from request")
    factors = [float(row["K"]) for row in factor_rows]
    real = compare(taxa, counts, ppe, factors)
    reconstruction = _rows(product.directory / "numerical/reconstruction.csv")
    if len(reconstruction) != 1:
        raise ValueError("source case must have one reconstructed sample")
    reported = [float(reconstruction[0][f"{taxon}.mean"]) for taxon in taxa]
    if any(
        abs(a - b) > 0.000501
        for a, b in zip(reported, real["current_percent"], strict=True)
    ):
        raise ValueError("host output does not correspond to unrounded comparison")
    order = list(reversed(range(len(taxa))))
    permuted = compare(
        [taxa[i] for i in order],
        [counts[i] for i in order],
        [ppe[i] for i in order],
        [factors[i] for i in order],
    )
    if permuted["exact_percent_rational"] != list(
        reversed(real["exact_percent_rational"])
    ):
        raise ValueError("taxon permutation changed the conditional reference")
    changed = counts.copy()
    changed[0] += 1
    changed_case = compare(taxa, changed, ppe, factors)
    if changed_case["exact_percent_rational"] == real["exact_percent_rational"]:
        raise ValueError("positive count perturbation did not change the reference")
    controls = {
        "taxon_permutation": permuted,
        "one_count_increase": changed_case,
        "zero_count": compare(["a", "b"], [0, 1], [1.0, 1.0], [1.0, 1.0]),
        "extreme_positive_response": compare(
            ["a", "b"], [1, 1], [1e308, 1.0], [1.0, 1.0]
        ),
        "extreme_common_scale": compare(["a", "b"], [2, 1], [1e308, 1e308], [2.0, 1.0]),
    }
    for name, invalid in (
        ("zero_support", ([0, 0], [1.0, 1.0], [1.0, 1.0])),
        ("missing_factor", ([1, 1], [1.0, 1.0], [1.0])),
    ):
        try:
            reveals_cover(*invalid, round_digits=None)
        except ValidationError as error:
            host_reason = str(error)
        else:
            raise ValueError(f"host did not refuse {name}")
        try:
            exact_cover(*invalid)
        except ValueError as error:
            reference_reason = str(error)
        else:
            raise ValueError(f"reference did not refuse {name}")
        controls[name] = {
            "taxa": ["a", "b"],
            "counts": invalid[0],
            "ppe": invalid[1],
            "deposition": invalid[2],
            "status": "refused",
            "reason": host_reason,
            "reference_status": "refused",
            "reference_reason": reference_reason,
        }
    if (repository / REQUEST).read_bytes() != request_bytes or prepare_current_request(
        request, input_root=repository, archived_lock=HISTORICAL_LOCK
    ) != custody:
        raise ValueError("source request or lock custody changed")
    if (
        hashlib.sha256(
            read_regular_file(repository / lock_archive, max_bytes=8 * 1024 * 1024)
        ).hexdigest()
        != custody.current_lock_sha256
    ):
        raise ValueError("current lock archive changed")
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    read_lra_product(repository / PRODUCT, expected_manifest_sha256=PRODUCT_SHA256)
    if {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in owner_paths
    } != owner_hashes:
        raise ValueError("comparison owner changed during execution")
    report: dict[str, Any] = {
        "schema": "swedish-regional-exact-comparison.v1",
        "source_request_sha256": REQUEST_SHA256,
        "retained_product_manifest_sha256": PRODUCT_SHA256,
        "current_product_manifest_sha256": product.manifest_sha256,
        "historical_lock_sha256": custody.historical_lock_sha256,
        "current_lock_sha256": custody.current_lock_sha256,
        "current_lock_archive": lock_archive.as_posix(),
        "comparison_owner_sha256": owner_hashes,
        "source_scope": "Bökesjön Neotoma dataset 54001, samples 552391/552390, [0,100) cal BP, three taxa",
        "method_configuration": request["configuration"],
        "basin": request["regional"]["basin"],
        "units": {
            "counts": "pollen grains",
            "ppe": "relative productivity",
            "deposition": "source-compatible K; units not separately qualified",
            "cover": "percent",
        },
        "case": real,
        "reported_percent": reported,
        "reported_rounding_comparison_tolerance_pp": 0.000501,
        "controls": controls,
        "reference_scope": "Exact rational arithmetic on supplied binary64 counts, PPE and host-emitted deposition factors; not an independent transport calculation or source validation.",
        "uncertainty_scope": "Relative 1% independent weight box is a deterministic sensitivity scenario, not an empirical, joint or probabilistic uncertainty model.",
        "conditioning_scope": "Each exact row sum is the local absolute Jacobian norm of a cover fraction with respect to positive log weights, holding structural zero weights fixed; its global upper bound is one half. It is not an error bound for the input factors or an uncertainty distribution.",
        "disqover_assessment": disqover,
    }
    (destination / "comparison.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    """Run a source-qualified regional comparison into a new artifact directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    generate(args.repository, args.output)


if __name__ == "__main__":
    main()
