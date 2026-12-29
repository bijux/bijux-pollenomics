"""Compare source-bound Bökesjön sample weighting with the REVEALS host."""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import inspect
from itertools import product
import json
from math import isfinite, lcm
from pathlib import Path
import subprocess
from typing import Any

import numpy as np

from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.inputs.lock_custody import prepare_current_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from .sample_contributions import read_contributions
from .taxa.native import audit_native_window

REQUEST = Path(
    "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
)
REQUEST_SHA256 = "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c"
ARCHIVED_LOCK = Path(
    "data/provenance/dependency-locks/"
    "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)
OWNERS = [552419, 552422, 552421]
PUBLIC_SOURCE_ATTRIBUTION = (
    "Neotoma Paleoecology Database, European Pollen Database, Marie-José "
    "Gaillard-Lemdahl; LANDCLIM chronology: Anna-Kari Trondman"
)
PUBLIC_SOURCE_TERMS = (
    "Public pollen metadata declares CC BY 4.0; see the retained Bokesjon public "
    "core source packet for Neotoma policy and additional notices."
)


def _verify_unrounded_reveals(
    counts: list[list[int]], factors: list[float], ppe: list[float]
) -> list[list[float]]:
    """Compare both model axes to exact ratios of the supplied binary64 values."""
    rows = [[sum(row[i] for row in counts) for i in range(2)], *counts]
    checked = []
    for row in rows:
        weights = [
            Fraction(row[i])
            / Fraction.from_float(ppe[i])
            / Fraction.from_float(factors[i])
            for i in range(2)
        ]
        total = sum(weights, Fraction())
        reference = [100 * weight / total for weight in weights]
        actual = reveals_cover(row, ppe, factors, round_digits=None)
        if len(actual) != 2 or any(
            not isfinite(float(value))
            or abs(Fraction.from_float(float(value)) - expected) > Fraction(1, 10**10)
            for value, expected in zip(actual, reference, strict=True)
        ):
            raise ValueError("Unrounded REVEALS differs from exact rational reference")
        checked.append([float(value) for value in actual])
    return checked


def _verify_reported_axes(
    reported_axes: list[list[float]], unrounded_axes: list[list[float]]
) -> None:
    """Bind the rounded reader product to both checked model axes."""
    for reported, unrounded in zip(reported_axes, unrounded_axes, strict=True):
        if any(
            not isfinite(observed) or abs(observed - expected) > 0.0005 + 1e-10
            for observed, expected in zip(reported, unrounded, strict=True)
        ):
            raise ValueError("Host axes differ from checked unrounded REVEALS")


def summarize(
    counts: list[list[int]], factors: list[float], ppe: list[float]
) -> dict[str, Any]:
    """Close each two-taxon panel before averaging, and compare pooled counts."""
    if not counts or any(
        len(row) != 2 or any(type(x) is not int or x < 0 for x in row) or sum(row) == 0
        for row in counts
    ):
        raise ValueError("Nonempty complete literal count pairs required")
    if (
        len(factors) != 2
        or len(ppe) != 2
        or any(not isfinite(x) or x <= 0 for x in factors + ppe)
    ):
        raise ValueError("Positive paired deposition factors and PPE required")
    with localcontext() as context:
        context.prec = 50
        weights = [Decimal(str(factors[i])) * Decimal(str(ppe[i])) for i in range(2)]

        def cover(row: list[int]) -> Decimal:
            first, second = (Decimal(row[i]) / weights[i] for i in range(2))
            return 100 * first / (first + second)

        individual = [cover(row) for row in counts]
        pooled = cover([sum(row[i] for row in counts) for i in range(2)])
        equal = sum(individual) / Decimal(len(individual))
        return {
            "individual_betula_percent": [float(value) for value in individual],
            "pooled_betula_percent": float(pooled),
            "equal_sample_betula_percent": float(equal),
            "difference_pp": float(equal - pooled),
        }


def _check_owner_resampling(
    counts: list[list[int]],
    factors: list[float],
    ppe: list[float],
    owners: list[int],
    outcomes: list[dict[str, Any]],
    expected: Fraction,
    population_variance: Fraction,
    weighted_checker: Path,
    resampling_checker: Path,
) -> None:
    """Check the emitted multiset rows, source counts and exact expectation."""
    from bijux_pollenomics.analysis.lra.outputs.normalization import _weighted_payload

    positions = {owner: index for index, owner in enumerate(owners)}
    values = [Fraction(row["betula_percent"]) for row in outcomes]
    common = lcm(*(value.denominator for value in values))
    rows = []
    for row, value in zip(outcomes, values, strict=True):
        indices = [positions[owner] for owner in row["sample_ids"]]
        pooled = [sum(counts[index][taxon] for index in indices) for taxon in range(2)]
        weights = [
            Fraction(pooled[i])
            / (Fraction.from_float(ppe[i]) * Fraction.from_float(factors[i]))
            for i in range(2)
        ]
        denominator = lcm(*(weight.denominator for weight in weights))
        first, second = [int(weight * denominator) for weight in weights]
        total = first + second
        witness = {
            "counts": pooled,
            "ppe_binary64": [value.hex() for value in ppe],
            "deposition_binary64": [value.hex() for value in factors],
            "check": {"first": first, "second": second, "total": total},
        }
        checked = subprocess.run(
            [str(weighted_checker)],
            input=json.dumps(_weighted_payload(witness)).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        if checked.returncode != 0 or checked.stdout != b"weighted-accepted\n":
            raise ValueError("Resampling weight checker refused an outcome")
        probability = Fraction(row["probability"])
        rows.append(
            {
                "owners": row["sample_ids"],
                "multiplicity": row["multiplicity"],
                "probability_num": probability.numerator,
                "probability_den": probability.denominator,
                "count_first": pooled[0],
                "count_second": pooled[1],
                "weight_first": first,
                "weight_second": second,
                "weight_total": total,
                "percent_num": value.numerator,
                "percent_den": value.denominator,
                "common_factor": common // value.denominator,
            }
        )
    payload = {
        "owners": [
            {"id": owner, "first": count[0], "second": count[1]}
            for owner, count in zip(owners, counts, strict=True)
        ],
        "rows": rows,
        "common": common,
        "expected_num": expected.numerator,
        "expected_den": expected.denominator,
        "variance_num": population_variance.numerator,
        "variance_den": population_variance.denominator,
    }
    checked = subprocess.run(
        [str(resampling_checker)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if checked.returncode != 0 or checked.stdout != b"resampling-variance-accepted\n":
        raise ValueError("Resampling account checker refused the emitted comparison")


def _owner_resampling(
    counts: list[list[int]],
    factors: list[float],
    ppe: list[float],
    owners: list[int],
    *,
    weighted_checker: Path | None = None,
    resampling_checker: Path | None = None,
) -> dict[str, Any]:
    """Enumerate a declared three-owner resampling sensitivity exactly."""
    if len(counts) != 3 or len(owners) != 3 or len(set(owners)) != 3:
        raise ValueError("Exactly three distinct sample owners are required")
    summarize(counts, factors, ppe)
    multipliers = Counter(tuple(sorted(draw)) for draw in product(range(3), repeat=3))
    q1, q2 = map(Fraction.from_float, ppe)
    k1, k2 = map(Fraction.from_float, factors)
    values: dict[tuple[int, ...], Fraction] = {}
    outcomes = []
    for draw, multiplicity in sorted(multipliers.items()):
        pooled = [sum(counts[index][taxon] for index in draw) for taxon in range(2)]
        first = Fraction(pooled[0]) / (q1 * k1)
        second = Fraction(pooled[1]) / (q2 * k2)
        exact = 100 * first / (first + second)
        actual = reveals_cover(pooled, ppe, factors, round_digits=None)
        if len(actual) != 2 or any(
            not isfinite(float(value))
            or abs(Fraction.from_float(float(value)) - reference) > Fraction(1, 10**10)
            for value, reference in zip(actual, (exact, 100 - exact), strict=True)
        ):
            raise ValueError("Owner resampling differs from exact rational reference")
        values[draw] = exact
        outcomes.append(
            {
                "sample_ids": [owners[index] for index in draw],
                "multiplicity": multiplicity,
                "probability": str(Fraction(multiplicity, 27)),
                "betula_percent": str(exact),
            }
        )
    expected = (
        sum((values[draw] * weight for draw, weight in multipliers.items()), Fraction())
        / 27
    )
    population_variance = (
        sum(
            (
                (values[draw] - expected) ** 2 * weight
                for draw, weight in multipliers.items()
            ),
            Fraction(),
        )
        / 27
    )
    if resampling_checker is not None:
        if weighted_checker is None:
            raise ValueError("Resampling account requires the weighted checker")
        _check_owner_resampling(
            counts,
            factors,
            ppe,
            owners,
            outcomes,
            expected,
            population_variance,
            weighted_checker,
            resampling_checker,
        )
    generator = np.random.default_rng(19)
    sampled = generator.integers(0, 3, size=(256, 3))
    sampled_values = [values[tuple(sorted(map(int, row)))] for row in sampled]
    sampled_mean = sum(sampled_values, Fraction()) / len(sampled)
    sampled_variance = sum(
        ((value - sampled_mean) ** 2 for value in sampled_values), Fraction()
    ) / (len(sampled_values) - 1)
    return {
        "ordered_draws": 27,
        "outcomes": outcomes,
        "expected_betula_percent": str(expected),
        "population_variance_betula_percent_squared": str(population_variance),
        "seeded_sample": {
            "seed": 19,
            "draws": len(sampled),
            "generator": type(generator.bit_generator).__name__,
            "numpy_version": np.__version__,
            "mean_betula_percent": str(sampled_mean),
            "sample_variance_betula_percent_squared": str(sampled_variance),
        },
        "scope": "Declared uniform resampling of three same-core sample owners with replacement, with fixed parameters and point-age selection. Not independent sites, pollen-grain multinomial resampling, a multisite bootstrap, chronology uncertainty, or empirical validation.",
    }


def run(
    repository: Path,
    output: Path,
    *,
    owner_resampling: bool = False,
    grain_resampling: bool = False,
    three_taxon_panel: bool = False,
    ppe_box: bool = False,
    ppe_box_checker: Path | None = None,
    three_taxon_checker: Path | None = None,
    normalization_checker: Path | None = None,
    weighted_normalization_checker: Path | None = None,
    resampling_checker: Path | None = None,
    decimal_residual_checker: Path | None = None,
    point_age_checker: Path | None = None,
) -> dict[str, Any]:
    """Reopen four host products using the three retained source owners.

    An optional caller-supplied checker adds a bound witness; its binary and
    execution are not authenticated by this consumer.
    """
    if ppe_box and not three_taxon_panel:
        raise ValueError("PPE sensitivity requires the three-taxon panel")
    if ppe_box_checker is not None and not ppe_box:
        raise ValueError("PPE box checking requires the PPE sensitivity")
    if three_taxon_checker is not None and not three_taxon_panel:
        raise ValueError("Three-taxon checking requires the three-taxon panel")
    if weighted_normalization_checker is not None and normalization_checker is None:
        raise ValueError("Weighted normalization requires the normalization checker")
    if decimal_residual_checker is not None and weighted_normalization_checker is None:
        raise ValueError("Decimal residual checking requires the weighted checker")
    if resampling_checker is not None and (
        not owner_resampling or weighted_normalization_checker is None
    ):
        raise ValueError(
            "Resampling checker requires owner resampling and the weighted checker"
        )
    repository = repository.resolve()
    output = require_absent_artifact_output(repository, output)
    producer_paths = {
        "sample_weighting.py": Path(__file__),
        "sample_contributions.py": Path(inspect.getfile(read_contributions)),
        "taxa/native.py": Path(inspect.getfile(audit_native_window)),
        "lra/inputs/lock_custody.py": Path(inspect.getfile(prepare_current_request)),
    }
    if point_age_checker is not None:
        from . import point_membership

        producer_paths["point_membership.py"] = Path(inspect.getfile(point_membership))
    if grain_resampling:
        from .grain_resampling import grain_resampling as grain_law

        producer_paths["grain_resampling.py"] = Path(inspect.getfile(grain_law))
    if three_taxon_panel:
        from . import ancient_three_taxon

        producer_paths["ancient_three_taxon.py"] = Path(
            inspect.getfile(ancient_three_taxon)
        )
    if ppe_box:
        from . import ppe_box as ppe_sensitivity

        producer_paths["ppe_box.py"] = Path(inspect.getfile(ppe_sensitivity))
    producer = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in producer_paths.items()
    }
    raw = (repository / REQUEST).read_bytes()
    if hashlib.sha256(raw).hexdigest() != REQUEST_SHA256:
        raise ValueError("Bokesjon host request identity differs")
    historical_request = json.loads(raw)
    custody = prepare_current_request(
        historical_request, input_root=repository, archived_lock=ARCHIVED_LOCK
    )
    base = custody.current_request()
    full_base = deepcopy(base) if three_taxon_panel else None
    before = read_contributions(
        repository, sites=("BOKE",), point_age_checker=point_age_checker
    )
    if point_age_checker is not None and (
        (repository / REQUEST).read_bytes() != raw
        or producer
        != {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in producer_paths.items()
        }
    ):
        raise ValueError("Source support or request changed during point check")
    site = before["sites"]["BOKE"]
    samples = site["samples"]
    if [sample["sample_id"] for sample in samples] != OWNERS:
        raise ValueError("Selected source owners differ")
    if site["full_pollen_N"] != 2553 or site["panel_N"] != 675:
        raise ValueError("Selected source denominators differ")
    counts = [
        [sample["panel_counts"][name] for name in ("Betula", "Ulmus")]
        for sample in samples
    ]
    if any(any(type(value) is not int for value in row) for row in counts):
        raise ValueError("A reported panel count is missing")
    base["taxa"] = ["Betula", "Ulmus"]
    base["parameters"] = [
        row for row in base["parameters"] if row["taxon"] in base["taxa"]
    ]
    ppe = [
        float(next(row["ppe"] for row in base["parameters"] if row["taxon"] == taxon))
        for taxon in base["taxa"]
    ]
    request_rows = [("pooled", samples)] + [
        (str(row["sample_id"]), [row]) for row in samples
    ]
    output.mkdir(parents=True)
    products = []
    reported_axes = []
    factors = None
    for label, members in request_rows:
        request = deepcopy(base)
        sample = request["regional"]["samples"][0]
        age = members[0]["age_cal_bp"]
        younger, older = (2700, 3200) if label == "pooled" else (age, age + 1)
        sample.update(
            {
                "age_points_bp": [row["age_cal_bp"] for row in members],
                "bin_id": label,
                "coordinate": younger,
                "counts": [
                    sum(row["panel_counts"][name] for row in members)
                    for name in request["taxa"]
                ],
                "sample_id": f"boke-54001-{label}",
            }
        )
        sample["native_source"].update(
            {
                "sample_ids": [row["sample_id"] for row in members],
                "full_pollen_nisp": sum(row["pollen_N"] for row in members),
                "taxon_ids": [29, 310],
            }
        )
        request["temporal_matching"]["bins"] = [
            {"bin_id": label, "younger_bp": younger, "older_bp": older}
        ]
        product = run_lra_request(
            request, input_root=repository, destination=output / label
        )
        read_lra_product(
            product.directory, expected_manifest_sha256=product.manifest_sha256
        )
        with (product.directory / "numerical/reconstruction.csv").open(
            newline=""
        ) as stream:
            reconstruction = list(csv.DictReader(stream))
        with (product.directory / "numerical/deposition_factors.csv").open(
            newline=""
        ) as stream:
            deposition = list(csv.DictReader(stream))
        if (
            len(reconstruction) != 1
            or [row["index"] for row in deposition] != request["taxa"]
        ):
            raise ValueError("Host result taxon axis differs")
        current = [float(row["K"]) for row in deposition]
        if factors is None:
            factors = current
        elif current != factors:
            raise ValueError("Host deposition factors differ between sample owners")
        products.append(
            {
                "label": label,
                "manifest_sha256": product.manifest_sha256,
                "host_betula_percent": float(reconstruction[0]["Betula.mean"]),
            }
        )
        reported_axes.append(
            [float(reconstruction[0][f"{taxon}.mean"]) for taxon in request["taxa"]]
        )
    assert factors is not None
    result = summarize(counts, factors, ppe)
    unrounded_axes = _verify_unrounded_reveals(counts, factors, ppe)
    _verify_reported_axes(reported_axes, unrounded_axes)
    for row, expected in zip(
        products,
        [result["pooled_betula_percent"], *result["individual_betula_percent"]],
        strict=True,
    ):
        if (
            not isfinite(row["host_betula_percent"])
            or abs(row["host_betula_percent"] - expected) > 0.0005
        ):
            raise ValueError("Host REVEALS differs from independent decimal closure")
    witness_hashes: dict[str, str] = {}
    if normalization_checker is not None:
        from bijux_pollenomics.analysis.lra.outputs.normalization import (
            prepare_two_taxon_witness,
        )

        checked_shares: list[Fraction] = []
        for product_row in products:
            label = product_row["label"]
            directory = output / label
            manifest_sha256 = product_row["manifest_sha256"]
            witness = prepare_two_taxon_witness(
                directory,
                expected_manifest_sha256=manifest_sha256,
                input_root=repository,
            )
            witness_path = output / (
                "normalization-witness.json"
                if label == "pooled"
                else f"normalization-witness-{label}.json"
            )
            witness_bytes = (
                json.dumps(witness, sort_keys=True, allow_nan=False) + "\n"
            ).encode()
            witness_path.write_bytes(witness_bytes)
            read_lra_product(
                directory,
                expected_manifest_sha256=manifest_sha256,
                normalization_certificate=witness_path,
                normalization_source_root=repository,
                normalization_checker=normalization_checker,
                weighted_normalization_checker=weighted_normalization_checker,
                decimal_residual_checker=decimal_residual_checker,
            )
            if witness_path.read_bytes() != witness_bytes:
                raise ValueError("Normalization witness changed during comparison")
            check = witness["check"]
            checked_shares.append(100 * Fraction(check["first"], check["total"]))
            witness_hashes[label] = hashlib.sha256(witness_bytes).hexdigest()
        equal = sum(checked_shares[1:], Fraction()) / len(samples)
        checked_result = {
            "individual_betula_percent": list(map(float, checked_shares[1:])),
            "pooled_betula_percent": float(checked_shares[0]),
            "equal_sample_betula_percent": float(equal),
            "difference_pp": float(equal - checked_shares[0]),
        }
        result.update(checked_result)
    resampling = (
        _owner_resampling(
            counts,
            factors,
            ppe,
            OWNERS,
            weighted_checker=weighted_normalization_checker,
            resampling_checker=resampling_checker,
        )
        if owner_resampling
        else None
    )
    if (
        (repository / REQUEST).read_bytes() != raw
        or read_contributions(repository, sites=("BOKE",)) != before
        or producer
        != {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in producer_paths.items()
        }
    ):
        raise ValueError("Source support or request changed during comparison")
    if witness_hashes:
        for product_row in products:
            label = product_row["label"]
            witness_path = output / (
                "normalization-witness.json"
                if label == "pooled"
                else f"normalization-witness-{label}.json"
            )
            if (
                hashlib.sha256(witness_path.read_bytes()).hexdigest()
                != witness_hashes[label]
            ):
                raise ValueError("Normalization witness changed during comparison")
            read_lra_product(
                output / label, expected_manifest_sha256=product_row["manifest_sha256"]
            )
    result.update(
        {
            "source_sample_ids": OWNERS,
            "source_panel_counts": counts,
            "full_reported_pollen_nisp": site["full_pollen_N"],
            "two_taxon_panel_nisp": site["panel_N"],
            "producer_sha256": producer,
            "source_sha256": site["sha256"],
            "source_attribution": PUBLIC_SOURCE_ATTRIBUTION,
            "source_terms": PUBLIC_SOURCE_TERMS,
            "request_sha256": REQUEST_SHA256,
            "dependency_lock_custody": {
                "historical_request_canonical_sha256": custody.historical_request_sha256,
                "historical_lock_sha256": custody.historical_lock_sha256,
                "current_lock_sha256": custody.current_lock_sha256,
                "qualification": "The current lock is declared, not proof of the installed environment; each product records observed runtime and code identity separately.",
            },
            "deposition_factors": factors,
            "products": products,
            "scope": "Conditional Bokesjon regional REVEALS two-taxon point-age panel; sample bounds are unreported. Not a full vegetation estimate, historical membership, chronology validation, or scientific admission.",
        }
    )
    if witness_hashes:
        result["normalization_witness_sha256"] = witness_hashes["pooled"]
        result["normalization_witnesses_sha256"] = witness_hashes
    if resampling is not None:
        result["owner_resampling"] = resampling
    if three_taxon_panel:
        assert full_base is not None
        panel_before = ancient_three_taxon.native_panel(repository)
        panel_kwargs = (
            {} if three_taxon_checker is None else {"checker": three_taxon_checker}
        )
        panel = ancient_three_taxon.compute(
            repository,
            output / "three-taxon",
            full_base,
            samples,
            panel_before,
            **panel_kwargs,
        )
        if (
            abs(
                float(Fraction(panel["betula_percent_within_betula_ulmus"]))
                - unrounded_axes[0][0]
            )
            > 1e-10
        ):
            raise ValueError("Ancient panel differs from the two-taxon comparison")
        if (
            ancient_three_taxon.native_panel(repository) != panel_before
            or (repository / REQUEST).read_bytes() != raw
            or read_contributions(repository, sites=("BOKE",)) != before
            or producer
            != {
                name: hashlib.sha256(path.read_bytes()).hexdigest()
                for name, path in producer_paths.items()
            }
        ):
            raise ValueError("Source support or request changed during ancient panel")
        read_lra_product(
            output / "three-taxon", expected_manifest_sha256=panel["manifest_sha256"]
        )
        result["ancient_three_taxon_panel"] = panel
        if ppe_box:
            result["ppe_box"] = ppe_sensitivity.compute(
                repository,
                output,
                full_base,
                samples,
                panel_before,
                panel,
                checker=three_taxon_checker,
                bound_checker=ppe_box_checker,
            )
            if (
                ancient_three_taxon.native_panel(repository) != panel_before
                or (repository / REQUEST).read_bytes() != raw
                or read_contributions(repository, sites=("BOKE",)) != before
                or producer
                != {
                    name: hashlib.sha256(path.read_bytes()).hexdigest()
                    for name, path in producer_paths.items()
                }
            ):
                raise ValueError(
                    "Source support or request changed during PPE sensitivity"
                )
            for product_row in products:
                label = product_row["label"]
                read_lra_product(
                    output / label,
                    expected_manifest_sha256=product_row["manifest_sha256"],
                )
                if witness_hashes:
                    witness_path = output / (
                        "normalization-witness.json"
                        if label == "pooled"
                        else f"normalization-witness-{label}.json"
                    )
                    if (
                        hashlib.sha256(witness_path.read_bytes()).hexdigest()
                        != witness_hashes[label]
                    ):
                        raise ValueError(
                            "Normalization witness changed during PPE sensitivity"
                        )
    if grain_resampling:
        result["grain_resampling"] = grain_law(
            [sum(row[i] for row in counts) for i in range(2)], factors, ppe
        )
        if (
            (repository / REQUEST).read_bytes() != raw
            or read_contributions(repository, sites=("BOKE",)) != before
            or producer
            != {
                name: hashlib.sha256(path.read_bytes()).hexdigest()
                for name, path in producer_paths.items()
            }
        ):
            raise ValueError(
                "Source support or request changed during grain resampling"
            )
    if (
        prepare_current_request(
            historical_request, input_root=repository, archived_lock=ARCHIVED_LOCK
        )
        != custody
    ):
        raise ValueError("Historical or current lock custody changed during comparison")
    (output / "result.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    return result


def main() -> None:
    """Run the authenticated sample-weighting comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--owner-resampling", action="store_true")
    parser.add_argument("--grain-resampling", action="store_true")
    parser.add_argument("--three-taxon-panel", action="store_true")
    parser.add_argument("--ppe-box", action="store_true")
    parser.add_argument("--ppe-box-checker", type=Path)
    parser.add_argument("--three-taxon-checker", type=Path)
    parser.add_argument("--normalization-checker", type=Path)
    parser.add_argument("--weighted-normalization-checker", type=Path)
    parser.add_argument("--decimal-residual-checker", type=Path)
    parser.add_argument("--resampling-checker", type=Path)
    parser.add_argument("--point-age-checker", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.repository,
                args.output,
                owner_resampling=args.owner_resampling,
                grain_resampling=args.grain_resampling,
                three_taxon_panel=args.three_taxon_panel,
                ppe_box=args.ppe_box,
                ppe_box_checker=args.ppe_box_checker,
                three_taxon_checker=args.three_taxon_checker,
                normalization_checker=args.normalization_checker,
                weighted_normalization_checker=args.weighted_normalization_checker,
                decimal_residual_checker=args.decimal_residual_checker,
                resampling_checker=args.resampling_checker,
                point_age_checker=args.point_age_checker,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
