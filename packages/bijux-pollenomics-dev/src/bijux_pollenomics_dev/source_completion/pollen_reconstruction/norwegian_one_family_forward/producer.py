"""Publish a compact retained Norwegian forward account through an atomic directory."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)

from .account import products
from .authority import CAPTURE_SHA256, DESCRIPTOR, DESCRIPTOR_SHA256, SOURCE_SHA256
from .sources import load_inputs


def _checked_forward_summary(values: dict[str, Any]) -> dict[str, Any]:
    """Check the frozen homogeneous target calculation, not a new model fit."""
    from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import (
        PROFILE,
        checked_two_taxon_forward,
    )

    protocol = values["protocol.json"]
    model = values["model-report.json"]
    rows = values["prediction-ledger.json"]
    target = [core for core in protocol["cores"] if core["role"] == "target"]
    if (
        len(target) != 1
        or target[0]["dataset_id"] != 20034
        or target[0]["radius_m"] != 160
    ):
        raise ValueError("Norwegian target geometry differs")
    if [row["window_index"] for row in rows] != protocol["expected_training_windows"]:
        raise ValueError("Norwegian checked forward windows differ")
    response = model["responses"]["160"]
    if len(response) != 2 or any(row["radius_m"] != 160 for row in response):
        raise ValueError("Norwegian target response differs")
    factors = [row["factor"] for row in response]
    ppe = [taxon["PPE"] for taxon in protocol["panel"]]
    maximum = 0.0
    for row in rows:
        if row["target_dataset_id"] != 20034:
            raise ValueError("Norwegian target identity differs")
        actual = checked_two_taxon_forward(
            row["physical_training_cover"], [0.0, 0.0], [factors], [1.0], ppe
        ).pollen_fraction.tolist()
        retained = row["predictions"]["physical_inverse_forward"]
        maximum = max(
            maximum, *(abs(a - b) for a, b in zip(actual, retained, strict=True))
        )
    if maximum > 1e-12:
        raise ValueError("Norwegian checked forward differs from frozen predictions")
    return {
        "profile": PROFILE,
        "windows": len(rows),
        "fractions": 2 * len(rows),
        "maximum_absolute_difference": maximum,
        "tolerance": 1e-12,
        "source_descriptor_sha256": DESCRIPTOR_SHA256,
        "source_capture_sha256": CAPTURE_SHA256,
        "source_sha256": {
            name: SOURCE_SHA256[name]
            for name in ("model-report.json", "prediction-ledger.json", "protocol.json")
        },
        "scope": "Retained homogeneous-cover target arithmetic; no new fit or independent validation.",
        "source_rights_admitted": False,
        "untouched_target_claim": False,
    }


def check_forward(repository: Path, source_root: Path) -> dict[str, Any]:
    """Authenticate the snapshot and check its opt-in numerical profile."""
    repository = repository.resolve()
    values = load_inputs(repository, source_root)
    module = importlib.import_module(
        "bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward"
    )
    expected = (
        repository
        / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/checked_two_taxon_forward.py"
    )
    if module.__file__ is None or Path(module.__file__).resolve() != expected:
        raise ValueError("Norwegian checked forward module origin differs")
    engine_hash = hashlib.sha256(expected.read_bytes()).hexdigest()
    result = _checked_forward_summary(values)
    load_inputs(repository, source_root)
    if hashlib.sha256(expected.read_bytes()).hexdigest() != engine_hash:
        raise ValueError("Norwegian checked forward module changed")
    result["engine_sha256"] = engine_hash
    return result


def publish(
    repository: Path, source_root: Path, output: Path
) -> dict[str, dict[str, Any]]:
    """Publish authenticated source products atomically into an absent output directory."""
    repository = repository.absolute()
    source_root = source_root.absolute()
    output = require_absent_artifact_output(repository, output)
    if output.is_relative_to(source_root) or source_root.is_relative_to(output):
        raise ValueError("Norwegian forward output and private source overlap")
    values = load_inputs(repository, source_root)
    rendered = products(values)
    stage = Path(tempfile.mkdtemp(prefix="norwegian-forward-", dir=output.parent))
    promoted = False
    try:
        for name, value in rendered.items():
            (stage / name).write_text(
                json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
            )
        load_inputs(repository, source_root)
        require_absent_artifact_output(repository, output)
        os.rename(stage, output)
        promoted = True
        load_inputs(repository, source_root)
    except BaseException:
        if promoted:
            shutil.rmtree(output)
        raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return rendered


def main(argv: list[str] | None = None) -> int:
    """Parse the source-bound publication command and its output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-descriptor", type=Path, default=DESCRIPTOR)
    parser.add_argument("--check-forward", action="store_true")
    args = parser.parse_args(argv)
    if (
        args.source_descriptor.is_absolute()
        or ".." in args.source_descriptor.parts
        or args.source_descriptor != DESCRIPTOR
    ):
        parser.error(
            "Norwegian forward source descriptor must equal the pinned repository path"
        )
    checked = (
        check_forward(args.repository, args.source_root) if args.check_forward else None
    )
    publish(args.repository, args.source_root, args.output)
    if checked is not None:
        print(json.dumps(checked, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
