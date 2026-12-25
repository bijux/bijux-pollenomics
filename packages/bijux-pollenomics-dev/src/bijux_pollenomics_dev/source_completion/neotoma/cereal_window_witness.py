"""Bind one finite native cereal witness roster to its retained source bytes."""

from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json")
SOURCE_SHA256 = "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134"


def source_roster(repository: Path) -> dict[str, Any]:
    """Read every native sample in the declared profile and retain omissions.

    The admitted cereal policy is the literal native taxon 3926 only; this does
    not resolve a wider cereal mapping or missing age uncertainty.
    """
    path = repository / SOURCE
    if path.is_symlink() or not path.is_file():
        raise ValueError("The retained pollen source is unavailable")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != SOURCE_SHA256:
        raise ValueError("The retained pollen source identity differs")
    source = json.loads(content, parse_float=Decimal)
    sites = [
        row["site"] for row in source["rows"] if row["site"].get("siteid") == 28872
    ]
    if len(sites) != 1:
        raise ValueError("The source site owner is missing or ambiguous")
    unit = sites[0]["collectionunit"]
    dataset = unit["dataset"]
    if unit.get("collectionunitid") != 39241 or dataset.get("datasetid") != 54001:
        raise ValueError("The collection or dataset owner differs")
    rows: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    seen: set[int] = set()
    for sample in dataset["samples"]:
        sample_id = sample.get("sampleid")
        if type(sample_id) is not int or sample_id <= 0 or sample_id in seen:
            raise ValueError("Native physical sample identity is ambiguous")
        seen.add(sample_id)
        ages = [a for a in sample.get("ages", []) if a.get("chronologyid") == 38422]
        if len(ages) != 1:
            raise ValueError("The selected sample chronology is missing or ambiguous")
        age = ages[0]
        value = age.get("age")
        if (
            type(value) not in (int, Decimal)
            or age.get("agetype") != "Calibrated radiocarbon years BP"
            or age.get("ageolder") is not None
            or age.get("ageyounger") is not None
            or age.get("chronologyname") != "LANDCLIM"
        ):
            raise ValueError("The native point age or its uncertainty differs")
        scaled = Decimal(value) * 10
        if not scaled.is_finite() or scaled != scaled.to_integral_value():
            raise ValueError("The native point age is not representable in tenths")
        cells = [
            cell for cell in sample.get("datum", []) if cell.get("taxonid") == 3926
        ]
        if len(cells) > 1:
            raise ValueError("Native sample/taxon occurrence is duplicated")
        count = None
        if cells:
            cell = cells[0]
            count = cell.get("value")
            if (
                type(count) is not int
                or count < 0
                or (
                    cell.get("variablename"),
                    cell.get("element"),
                    cell.get("elementtype"),
                    cell.get("units"),
                )
                != ("Secale cereale", "pollen", "pollen", "NISP")
            ):
                raise ValueError("The native pollen occurrence differs")
        row = {
            "sample": sample_id,
            "chronology": 38422,
            "age_tenths_bp": int(scaled),
            "point_window": "younger"
            if 0 <= scaled < 1000
            else "older"
            if 1000 <= scaled < 3500
            else "outside",
            "age_bounds": "not_reported",
            "taxon": 3926,
            "count": count,
            "status": "unreported"
            if count is None
            else "positive"
            if count > 0
            else "reported_zero",
        }
        rows.append(row)
        if count is not None and count > 0:
            observations.append(
                {
                    "source": 1,
                    "site": 28872,
                    "collection": 39241,
                    "dataset": 54001,
                    "sample": sample_id,
                    "occurrenceSample": sample_id,
                    "chronology": 38422,
                    "taxonPolicy": 1,
                    "taxon": 3926,
                    "ageTenthsBp": int(scaled),
                    "count": count,
                }
            )
    if path.read_bytes() != content:
        raise ValueError("The retained pollen source changed during reading")
    rows.sort(key=lambda row: row["sample"])
    observations.sort(key=lambda row: row["sample"])
    by_id = {row["sample"]: row for row in observations}
    if 552391 not in by_id or 552394 not in by_id:
        raise ValueError("The source-bound endpoint witnesses are unavailable")
    return {
        "source": SOURCE.as_posix(),
        "source_sha256": SOURCE_SHA256,
        "profile": {"site": 28872, "collection": 39241, "dataset": 54001},
        "chronology": 38422,
        "policy": {
            "source_code": 1,
            "taxon_policy_code": 1,
            "native_taxon": 3926,
            "name": "Secale cereale",
            "unit": "NISP",
        },
        "rows": rows,
        "request": {
            "observations": observations,
            "younger": by_id[552391],
            "older": by_id[552394],
            "youngerLower": 0,
            "youngerUpper": 1000,
            "olderLower": 1000,
            "olderUpper": 3500,
        },
    }


def _encoded_identity(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check_source_request(
    repository: Path,
    request: dict[str, Any],
    checker: Path,
    *,
    expected_checker_sha256: str,
) -> None:
    """Admit any source-owned pair on the exact roster and fixed boundaries."""
    expected = source_roster(repository)["request"]
    try:
        allowed = {_encoded_identity(row) for row in expected["observations"]}
        matched = {
            **expected,
            "younger": request.get("younger"),
            "older": request.get("older"),
        }
        authentic = (
            _encoded_identity(request) == _encoded_identity(matched)
            and _encoded_identity(request.get("younger")) in allowed
            and _encoded_identity(request.get("older")) in allowed
        )
    except (TypeError, ValueError):
        authentic = False
    if not authentic:
        raise ValueError("The supplied witness request differs from its native source")
    younger, older = request["younger"], request["older"]
    if (
        younger["sample"] == older["sample"]
        or not 0 <= younger["ageTenthsBp"] < 1000
        or not 1000 <= older["ageTenthsBp"] < 3500
    ):
        raise ValueError("The source pair does not meet the declared point windows")
    if (
        len(expected_checker_sha256) != 64
        or any(char not in "0123456789abcdef" for char in expected_checker_sha256)
        or checker.is_symlink()
        or not checker.is_file()
        or hashlib.sha256(checker.read_bytes()).hexdigest() != expected_checker_sha256
    ):
        raise ValueError("The supplied checker differs from its expected identity")
    challenge = deepcopy(request)
    challenge["youngerUpper"] = 1001
    refused = subprocess.run(
        [str(checker)],
        input=json.dumps(challenge).encode(),
        capture_output=True,
        check=False,
    )
    if (refused.returncode, refused.stdout) != (1, b"rejected\n"):
        raise ValueError("The supplied checker failed its boundary refusal control")
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(request).encode(),
        capture_output=True,
        check=False,
    )
    if (result.returncode, result.stdout) != (0, b"cereal-window-witness-accepted\n"):
        raise ValueError("The formal cereal witness checker refused")
    if (
        checker.is_symlink()
        or hashlib.sha256(checker.read_bytes()).hexdigest() != expected_checker_sha256
    ):
        raise ValueError("The supplied checker changed during verification")


def publish(
    repository: Path, checker: Path, output: Path, *, expected_checker_sha256: str
) -> None:
    """Write the finite source roster only after its selected pair is checked."""
    root, destination = repository.resolve(), output.resolve()
    if not destination.is_relative_to(root) or destination.exists():
        raise ValueError("Output must be a new path within the repository")
    result = source_roster(root)
    check_source_request(
        root,
        result["request"],
        checker,
        expected_checker_sha256=expected_checker_sha256,
    )
    proof = root / "formal/Pollenomics/Data/CerealWindowWitness.lean"
    command = root / "formal/Pollenomics/Commands/Data/CerealWindowWitness.lean"
    owner = Path(__file__).resolve()
    expected_owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/cereal_window_witness.py"
    )
    if owner != expected_owner or any(
        path.is_symlink() for path in (owner, proof, command)
    ):
        raise ValueError("The source bridge or formal owner differs")
    result["windows_tenths_bp"] = {"younger": [0, 1000], "older": [1000, 3500]}
    result["interval_convention"] = (
        "lower inclusive, upper exclusive; calibrated point ages"
    )
    result["formal_sources_sha256"] = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (proof, command, owner)
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def main() -> None:
    """Publish the source roster using a selected formal checker."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--checker-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(
        args.repository,
        args.checker,
        args.output,
        expected_checker_sha256=args.checker_sha256,
    )


if __name__ == "__main__":
    main()
