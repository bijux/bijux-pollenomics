"""Compare source-bound local affine inverses on a frozen conditional case."""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from bijux_pollenomics_lra.reconstruction import analytical, composition

from . import consumer, contract, reference

OWNERS = {
    "contract": (
        contract,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/contract.py",
    ),
    "reference": (
        reference,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/reference.py",
    ),
    "consumer": (
        consumer,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/consumer.py",
    ),
    "analytical": (
        analytical,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py",
    ),
    "conditioning": (
        composition,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/composition.py",
    ),
}


def _owner_pins(root: Path) -> dict[str, str]:
    own = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/local_operator_comparison/comparison.py"
    )
    if own.is_symlink() or Path(__file__).resolve() != own.resolve():
        raise ValueError("Loaded comparison owner differs from the requested checkout")
    pins = {"comparison": hashlib.sha256(own.read_bytes()).hexdigest()}
    for name, (module, relative) in OWNERS.items():
        expected = root / relative
        origin = module.__file__
        if (
            origin is None
            or expected.is_symlink()
            or not expected.is_file()
            or Path(origin).resolve() != expected.resolve()
        ):
            raise ValueError(
                "Loaded comparison owner differs from the requested checkout"
            )
        pins[name] = hashlib.sha256(expected.read_bytes()).hexdigest()
    return pins


def compare_case(data: dict[str, Any], ratio: str) -> dict[str, object]:
    """Compare signed, conditioned and residual vectors on one declared input."""
    counts = data["target"]["raw_local_panel_counts"]
    local = data["response"]["local_response"]
    background = data["response"]["unit_background"]
    contract.validate_axes(data["target"]["taxa"], counts, local, background)
    # Neither output is sent to the other implementation; both see only inputs.
    actual = consumer.execute(data, ratio)
    independent = reference.solve(counts, local, background, ratio)
    if actual["feasible"] != independent["feasible"]:
        raise ValueError("Independent feasibility decisions differ")
    errors = {}
    reference_vectors = {}
    for name in ("signed", "projected", "residual"):
        actual_values = actual[name]
        exact_values = independent[name]
        if (
            not isinstance(actual_values, list)
            or not isinstance(exact_values, list)
            or len(actual_values) != 2
            or len(exact_values) != 2
        ):
            raise ValueError("Comparison output axis differs")
        differences = []
        for value, exact in zip(actual_values, exact_values, strict=True):
            if (
                not isinstance(exact, Fraction)
                or type(value) not in (int, float)
                or not math.isfinite(value)
            ):
                raise ValueError("Comparison output is not a finite scalar")
            difference = abs(value - float(exact))
            if difference > 1e-12 + 1e-12 * abs(float(exact)):
                raise ValueError(
                    "Local operator output differs from rational reference"
                )
            differences.append(difference)
        errors[name] = max(differences)
        reference_vectors[name] = [str(value) for value in exact_values]
    return {
        "ratio": ratio,
        "maintained": actual,
        "reference_exact": reference_vectors,
        "maximum_absolute_error": errors,
    }


def build(repository: Path) -> dict[str, Any]:
    """Build one deterministic result under exact source and code identities."""
    root = repository.resolve()
    before = _owner_pins(root)
    data = contract.read_contract(root)
    cases = {row["name"]: compare_case(data, row["ratio"]) for row in data["cases"]}
    if _owner_pins(root) != before or contract.read_contract(root) != data:
        raise ValueError("Comparison source changed during execution")
    return {
        "schema": "swedish-conditional-local-operator-comparison.v1",
        "protocol_sha256": contract.PROTOCOL_SHA256,
        "source": data["source"],
        "target": data["target"],
        "response": data["response"],
        "comparison_contract": data["comparison"],
        "owner_sha256": before,
        "cases": cases,
        "disqover_assessment": "The source-compatible LOVEoptim and LOVEr wrappers can select GPM or LSM, but their matched ring and input transport for this affine source case is not established; no direct R comparison is claimed.",
        "limitations": [
            "Prior source outcomes were already exposed; no independent human or field blinding is claimed",
            "The exact solver independently implements an affine equation already published in the source account; both paths share response factors and conditioning policy, so this is not independent transport or vegetation evidence",
            "Permission for reuse of historical source-copy material has not been established by the source account",
            "Projected cover is an algorithmic clip-and-renormalize result, not proof of a feasible signed solution",
            "Betula and Poaceae are a conditional incomplete panel, not an open-land or cereal reconstruction",
            "Source chronology bounds, basin geometry, terrestrial mask and regional representativeness remain unqualified",
        ],
    }


def main() -> None:
    """Write a reproducible comparison into a new repository path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.repository.resolve(), args.output.resolve()
    if not output.is_relative_to(root) or output.exists():
        raise ValueError("Output must be a new path within the repository")
    data = build(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
