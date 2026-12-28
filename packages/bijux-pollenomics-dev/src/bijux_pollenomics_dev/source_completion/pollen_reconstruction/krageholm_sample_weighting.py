"""Compare source-bound pooled and equal-sample Krageholm REVEALS estimates."""

from __future__ import annotations

import argparse
from copy import deepcopy
import csv
from decimal import Decimal, localcontext
import hashlib
import json
from math import isfinite
from pathlib import Path
from typing import Any, TypedDict, cast

from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.inputs.lock_custody import prepare_current_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
    CHRONOLOGY,
    IDENTITY,
    sample_account,
)

from .bokesjon_pilot.count_dispositions import validate_window_counts
from .bokesjon_pilot.sample_contributions import WINDOW
from .bokesjon_pilot.taxa.native import audit_native_window

REQUEST = Path(
    "reports/science/pollen-reconstruction/krageholm-regional-source-support/geometry-sensitivity/declared-radius/request.json"
)
SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json")
SOURCE_SHA = "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
REQUEST_SHA = "7244c33735377e8bf13e57fe2b2bbaf6bb1a5a908ce421f2ab58bdad8ee2c309"
OWNERS = (233252, 233253, 233254, 233255)


class _HostProductRow(TypedDict):
    label: str
    manifest_sha256: str
    host_betula_percent: float


def sample_request(base: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    """Construct a one-point technical bin; retain native IDs and reported bounds."""
    payload = deepcopy(base)
    sample = payload["regional"]["samples"][0]
    native = sample["native_source"]
    age = row["selected_age"]
    point = age["age"]
    identity = row["sample_id"]
    sample["bin_id"] = f"sample-{identity}"
    sample["sample_id"] = f"krag-23013-sample-{identity}"
    sample["counts"] = row["panel_counts"]
    sample["age_points_bp"] = [point]
    sample["reported_age_bounds_bp"] = [[age["ageyounger"], age["ageolder"]]]
    native["sample_ids"] = [identity]
    native["full_pollen_nisp"] = row["pollen_N"]
    payload["temporal_matching"]["bins"] = [
        {"bin_id": sample["bin_id"], "younger_bp": point, "older_bp": point + 1}
    ]
    return payload


def summarize(
    counts: list[list[int]], factors: list[float], ppe: list[float]
) -> dict[str, Any]:
    """Independently close each conditional panel before equal-weight averaging."""
    if len(counts) != 4 or any(
        len(row) != 2 or any(type(x) is not int or x < 0 for x in row) or sum(row) == 0
        for row in counts
    ):
        raise ValueError("Four nonempty literal count pairs required")
    if (
        len(factors) != 2
        or len(ppe) != 2
        or any(not isfinite(x) or x <= 0 for x in factors + ppe)
    ):
        raise ValueError("Positive paired factors and PPE required")
    with localcontext() as context:
        context.prec = 50
        weights = [Decimal(str(factors[i])) * Decimal(str(ppe[i])) for i in range(2)]

        def cover(row: list[int]) -> Decimal:
            a, b = (Decimal(row[i]) / weights[i] for i in range(2))
            return 100 * a / (a + b)

        individual = [cover(row) for row in counts]
        pooled = cover([sum(row[i] for row in counts) for i in range(2)])
        equal = sum(individual) / Decimal(len(individual))
        return {
            "individual_betula_percent": [float(x) for x in individual],
            "pooled_betula_percent": float(pooled),
            "equal_sample_betula_percent": float(equal),
            "difference_pp": float(equal - pooled),
        }


def run(repository: Path, output: Path) -> dict[str, Any]:
    """Run and reopen five source-bound host products in a new output directory."""
    repository = repository.resolve()
    output = output.resolve()
    artifact_root = (repository / "artifacts").resolve()
    if not output.is_relative_to(artifact_root) or output == artifact_root:
        raise ValueError("Output must be under repository artifacts")
    if output.exists():
        raise ValueError("Output already exists")
    request_raw = (repository / REQUEST).read_bytes()
    if hashlib.sha256(request_raw).hexdigest() != REQUEST_SHA:
        raise ValueError("Pooled request identity differs")
    historical_request = json.loads(request_raw)
    archived_lock = Path(
        "data/provenance/dependency-locks/"
        "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
    )
    custody = prepare_current_request(
        historical_request, input_root=repository, archived_lock=archived_lock
    )
    request = custody.current_request()
    with (repository / SOURCE).open("rb") as stream:
        raw = stream.read(23953556)
    if len(raw) != 23953555 or hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError("Native source identity differs")
    document = json.loads(raw)
    sites = [
        r["site"]
        for r in document["rows"]
        if r["site"]["dataset"]["datasetid"] == 23013
    ]
    if (
        len(sites) != 1
        or sites[0]["siteid"] != 3204
        or sites[0]["collectionunit"]["collectionunitid"] != 16622
    ):
        raise ValueError("Native source identity differs")
    owners = sites[0]["collectionunit"]["dataset"]["samples"]
    accounts = [
        sample_account(s, index)
        for index, s in enumerate(owners)
        if s["sampleid"] in OWNERS
    ]
    if tuple(r["sample_id"] for r in accounts) != OWNERS or any(
        not r["panel_complete"] or r["pollen_denominator_status"] != "complete"
        for r in accounts
    ):
        raise ValueError("Native selected owner support differs")
    if any(not 2700 <= r["selected_age"]["age"] < 3200 for r in accounts):
        raise ValueError("Native point age differs")
    audit = audit_native_window(
        document,
        dataset_id=cast(int, IDENTITY["dataset_id"]),
        collection_unit_id=cast(int, IDENTITY["collection_unit_id"]),
        chronology_id=CHRONOLOGY["selected_id"],
        window=WINDOW,
    )
    partition = validate_window_counts(raw, audit)
    (pool,) = request["regional"]["samples"]
    names = request["taxa"]
    if (
        names != ["Betula", "Ulmus"]
        or audit["selected_sample_ids"] != list(OWNERS)
        or pool["native_source"]["sample_ids"] != list(OWNERS)
        or pool["native_source"]["full_pollen_nisp"] != audit["window_native_pollen_N"]
        or any(
            row["panel_counts"]
            != [
                partition.counts_by_sample[row["sample_id"]].get(name) for name in names
            ]
            for row in accounts
        )
        or pool["counts"]
        != [
            sum(row[name] for row in partition.counts_by_sample.values())
            for name in names
        ]
    ):
        raise ValueError(
            "Pooled Krageholm request differs from the native observation roster"
        )
    output.mkdir(parents=True)
    rows: list[_HostProductRow] = []
    products = [("pooled", request)] + [
        (str(r["sample_id"]), sample_request(request, r)) for r in accounts
    ]
    factors = None
    for label, payload in products:
        product = run_lra_request(
            payload, input_root=repository, destination=output / label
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
        if len(reconstruction) != 1 or [r["index"] for r in deposition] != [
            "Betula",
            "Ulmus",
        ]:
            raise ValueError("Host product axis differs")
        current = [float(r["K"]) for r in deposition]
        if factors is None:
            factors = current
        elif factors != current:
            raise ValueError("Host product deposition factors differ")
        rows.append(
            {
                "label": label,
                "manifest_sha256": product.manifest_sha256,
                "host_betula_percent": float(reconstruction[0]["Betula.mean"]),
            }
        )
    assert factors is not None
    counts = [r["panel_counts"] for r in accounts]
    if [sum(row[i] for row in counts) for i in range(2)] != [506, 36] or sum(
        r["pollen_N"] for r in accounts
    ) != 3973:
        raise ValueError("Pooled source totals differ")
    result = summarize(counts, factors, [5.106, 1.27])
    for row, expected in zip(
        rows,
        [result["pooled_betula_percent"], *result["individual_betula_percent"]],
        strict=True,
    ):
        if (
            not isfinite(row["host_betula_percent"])
            or abs(row["host_betula_percent"] - expected) > 0.0005
        ):
            raise ValueError("Host product differs from independent closure")
    result.update(
        {
            "request_sha256": REQUEST_SHA,
            "dependency_lock_custody": {
                "historical_request_canonical_sha256": custody.historical_request_sha256,
                "historical_lock_sha256": custody.historical_lock_sha256,
                "current_lock_sha256": custody.current_lock_sha256,
                "qualification": "The current lock is declared, not proof of the installed environment; each product records observed runtime and code identity separately.",
            },
            "source_sha256": SOURCE_SHA,
            "source_sample_ids": list(OWNERS),
            "source_panel_counts": counts,
            "full_pollen_N": 3973,
            "panel_N": 542,
            "deposition_factors": factors,
            "products": rows,
            "scope": "Point-age technical singleton bins; equal-sample mean is a distinct conditional weighting, not a one-year ecological estimate or historical reconstruction.",
        }
    )
    if (repository / REQUEST).read_bytes() != request_raw or prepare_current_request(
        historical_request, input_root=repository, archived_lock=archived_lock
    ) != custody:
        raise ValueError("Historical or current lock custody changed during comparison")
    (output / "result.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    return result


def main() -> None:
    """Run the source-bound Krageholm sample-weighting comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.repository, args.output), indent=2))


if __name__ == "__main__":
    main()
