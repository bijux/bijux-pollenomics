"""Qualify the maintained author replay without changing its retained products."""

from __future__ import annotations

import argparse
from collections.abc import Callable
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
from typing import Any, cast

import numpy as np

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
from bijux_pollenomics.core.filesystem.regular_inputs import read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_dev.source_completion.method_certification.ppe_law_sensitivity import (
    compare_positive_laws,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.lognormal_moments import (
    qualify_lognormal_moments,
)

ACCOUNT = Path("docs/report/method-certification/author-site-uncertainty")
REPLAY_SHA256 = "2803daf31997eb360de257fdc92d046fbc68e68939b1bec48089a338c1e86e0a"
REPORT_SHA256 = "7da46aa0ca1c17b6915f6ee99e51c4911632472a244aefdc1a62828f1d4c41d4"
MEANS = "author/run.REVEALS.files/av-RPP.all.landclimII.csv"
COVARIANCE = "author/run.REVEALS.files/avar-RPP.all.landclimII.csv"


def _pinned(path: Path, limit: int, expected: str) -> bytes:
    raw = read_regular_file(path, max_bytes=limit)
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Retained PPE input identity differs for {path.name}")
    return raw


def _source_records(root: Path, pins: list[dict[str, Any]]) -> dict[str, bytes]:
    records = {}
    if len(pins) != 13:
        raise ValueError("Author replay requires the exact 13-source roster")
    for pin in pins:
        name = pin["path"]
        member = Path(name)
        if member.is_absolute() or ".." in member.parts or name in records:
            raise ValueError("Invalid author source member identity")
        raw = _pinned(root / member, pin["bytes"], pin["sha256"])
        if len(raw) != pin["bytes"]:
            raise ValueError("Author source byte count differs")
        records[name] = raw
    return records


def _moments(
    source: dict[str, bytes], axis: tuple[str, ...]
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    parameters = list(csv.reader(io.StringIO(source[MEANS].decode("utf-8-sig"))))
    table = list(csv.reader(io.StringIO(source[COVARIANCE].decode("utf-8-sig"))))
    means = {row[0]: row[1] for row in parameters[1:]}
    columns = table[0][1:]
    rows = {row[0]: row[1:] for row in table[1:]}
    if (
        len(means) != len(parameters) - 1
        or len(rows) != len(table) - 1
        or len(set(columns)) != len(columns)
        or set(rows) != set(columns)
        or set(axis) - (means.keys() & rows.keys())
        or any(len(row) != len(columns) for row in rows.values())
    ):
        raise ValueError("Author productivity and covariance source axes differ")
    return (
        np.array([float(means[name]) for name in axis], dtype=np.float64),
        np.array(
            [
                [float(rows[name][columns.index(column)]) for column in axis]
                for name in axis
            ],
            dtype=np.float64,
        ),
    )


def _sensitivity(
    report: dict[str, Any],
    draws: dict[str, object],
    means: np.ndarray[Any, Any],
    covariance: np.ndarray[Any, Any],
) -> dict[str, object]:
    axis = report["prepared_targets"]
    focal = axis.index("Betula")
    # Keep one real count draw and its source site's deposition fixed. This
    # changes the focal reciprocal law within a single declared scenario.
    counts = draws["count_draws_by_original_site"]
    if not isinstance(counts, list):
        raise ValueError("Missing retained site count draws")
    draw = counts[0][0]
    deposition = report["deposition"][0]
    weights = [
        Fraction(count) / Fraction.from_float(factor)
        for count, factor in zip(draw, deposition, strict=True)
    ]
    other = sum(
        (
            weight / Fraction.from_float(float(mean))
            for i, (weight, mean) in enumerate(zip(weights, means, strict=True))
            if i != focal
        ),
        Fraction(0),
    )
    return {
        "site": report["site_ids"][0],
        "grid": report["grid_id"],
        "window_midpoint_bp": report["window_midpoint_bp"],
        "count_draw_index": 0,
        "taxon": "Betula",
        "scope": "Conditional alternatives for one focal taxon with fixed other PPE values",
        **compare_positive_laws(
            Fraction.from_float(float(means[focal])),
            Fraction.from_float(float(covariance[focal, focal])),
            weights[focal],
            other,
        ),
    }


def qualify(source_root: Path, repository: Path) -> dict[str, object]:
    """Qualify the actual moments before rerunning and reconciling the old draw route."""
    root = repository / ACCOUNT
    replay_path = root / "replay.py"
    replay_source = _pinned(replay_path, 10243, REPLAY_SHA256)
    retained = json.loads(_pinned(root / "report.json", 10137, REPORT_SHA256))
    pins = retained["private_source_inputs"]
    source = _source_records(source_root, pins)
    axis = tuple(retained["source_parameter_targets"])
    means, covariance = _moments(source, axis)
    gaussian = qualify_lognormal_moments(axis, means, axis, covariance)
    if (
        means.tolist() != retained["ppe"]
        or covariance.tolist() != retained["ppe_covariance"]
    ):
        raise ValueError("Labelled author PPE moments differ from the retained replay")
    reference = axis.index("Poaceae")
    if means[reference] != 1.0 or np.any(covariance[reference] != 0):
        raise ValueError("Author Poaceae reference must remain deterministic at one")

    namespace: dict[str, Any] = {
        "__name__": "retained_author_site_replay",
        "__file__": str(replay_path),
    }
    # The retained module is an exact Git-backed executable input. Execute the
    # authenticated bytes so ordinary path imports cannot substitute another replay.
    exec(compile(replay_source, str(replay_path), "exec"), namespace)
    replay = cast(
        Callable[
            [Path, Path],
            tuple[dict[str, object], dict[str, object], np.ndarray[Any, Any]],
        ],
        namespace["replay"],
    )
    replayed, draws, covers = replay(source_root, repository)
    for name in (
        "grid_id",
        "window_midpoint_bp",
        "site_ids",
        "prepared_targets",
        "source_parameter_targets",
        "selected_counts_by_site",
        "ppe",
        "ppe_covariance",
        "joint_replicate_count",
        "private_source_inputs",
    ):
        if replayed[name] != retained[name]:
            raise ValueError(f"Current author replay differs at {name}")
    draw_bytes = (json.dumps(draws, separators=(",", ":")) + "\n").encode()
    coverage = io.StringIO(newline="")
    writer = csv.writer(coverage, lineterminator="\n")
    writer.writerow(retained["prepared_targets"])
    writer.writerows(covers.tolist())
    cover_bytes = coverage.getvalue().encode()
    for filename, body, pin in (
        ("draws.json", draw_bytes, "draws_sha256"),
        ("cover-draws.csv", cover_bytes, "cover_draws_sha256"),
    ):
        if body != _pinned(root / filename, len(body), retained[pin]):
            raise ValueError(f"Current author replay differs from retained {filename}")
    if _source_records(source_root, pins) != source:
        raise ValueError("Author productivity inputs changed during replay")
    shared = np.asarray(draws["shared_ppe_draws"])
    if shared.shape != (retained["joint_replicate_count"], len(axis)) or np.any(
        shared[:, reference] != 1.0
    ):
        raise ValueError(
            "Author replay must retain one PPE vector per draw and its fixed reference"
        )

    return {
        "schema_version": "author-site-ppe-moment-qualification.v1",
        "replay_sha256": REPLAY_SHA256,
        "retained_report_sha256": REPORT_SHA256,
        "draws_sha256": sha256(draw_bytes).hexdigest(),
        "cover_draws_sha256": sha256(cover_bytes).hexdigest(),
        "verified_source_member_count": len(source),
        "replicates": retained["joint_replicate_count"],
        "shared_ppe_vectors": shared.shape[0],
        "fixed_reference_taxon": axis[reference],
        "site_ids": retained["site_ids"],
        "prepared_taxon_axis": retained["prepared_targets"],
        "parameter_taxon_axis": list(gaussian.axis),
        "minimum_log_argument": str(gaussian.minimum_log_argument),
        "gaussian_mean": gaussian.mean.tolist(),
        "gaussian_covariance": gaussian.covariance.tolist(),
        "gaussian_covariance_status": gaussian.covariance_status,
        "deterministic_ppe_taxa": [
            name
            for i, name in enumerate(gaussian.axis)
            if gaussian.covariance[i, i] == 0
        ],
        "conditional_sensitivity": _sensitivity(retained, draws, means, covariance),
        "scientific_admission": False,
    }


def publish(source_root: Path, repository: Path, output: Path) -> None:
    """Publish the current qualification into an absent owned artifact tree."""
    repository = repository.resolve(strict=True)
    target = require_absent_artifact_output(repository, output)
    result = qualify(source_root.resolve(strict=True), repository)
    with OwnedTreeWriter(target, max_files=1, max_bytes=128 * 1024) as writer:
        writer.write_bytes(
            "qualification.json",
            (json.dumps(result, indent=2, allow_nan=False) + "\n").encode(),
        )
        writer.validate_attachment()


def main() -> None:
    """Publish the author-site PPE qualification from an authorized source root."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    publish(args.source_root, args.repository, args.output)


if __name__ == "__main__":
    main()
