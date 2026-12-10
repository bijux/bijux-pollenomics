"""Recalculate a retained synthetic draw fixture using current installed owners."""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import inspect
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

from bijux_pollenomics_lra.api import joint_site_cover_draws
from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.reconstruction.covariance import (
    exact_binary64_sample_covariance,
)
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)

DRAW_SHA256 = "75acab9c92bc36f94209ffba8e0bd1b69716f78b45a2e43c25673ecea88beca6"
DRAW_PATH = Path("docs/report/method-certification/joint-site-draws/draws.json")
FIXED_REPLAY = Path("docs/report/method-certification/fixed-site-covariance/replay.py")


def _identity(path: Path, root: Path) -> dict[str, str]:
    resolved = path.resolve()
    return {
        "path": resolved.relative_to(root.resolve()).as_posix(),
        "sha256": sha256(resolved.read_bytes()).hexdigest(),
    }


def calculate(repository: Path, draw_bytes: bytes) -> dict[str, Any]:
    """Use the retained explicit arrays, recomputing fixed-site inputs today."""
    if sha256(draw_bytes).hexdigest() != DRAW_SHA256:
        raise ValueError("Retained draw identity differs")
    owner_paths = [
        Path(inspect.getfile(owner))
        for owner in (
            joint_site_cover_draws,
            exact_binary64_sample_covariance,
            fixed_site_cover_covariance,
            publication_deposition,
        )
    ]
    sources = [_identity(path, repository) for path in owner_paths]
    fixed_path = repository / FIXED_REPLAY
    fixed_identity = _identity(fixed_path, repository)
    spec = spec_from_file_location("fixed_site_current_owner", fixed_path)
    if spec is None or spec.loader is None:
        raise ValueError("Fixed-site replay unavailable")
    fixed = module_from_spec(spec)
    spec.loader.exec_module(fixed)
    source = fixed.replay(repository)
    draws = json.loads(draw_bytes)
    if (
        draws["site_ids"] != source["site_ids"]
        or draws["taxon_ids"] != source["taxon_ids"]
        or draws["taxon_measured"] != source["taxon_measured"]
    ):
        raise ValueError("Retained draw and current input axes differ")
    counts = np.asarray(source["counts"], dtype=int)
    measured = np.asarray(source["taxon_measured"], dtype=bool)
    deposition = np.asarray(source["deposition"], dtype=float)
    ppe = np.asarray(source["ppe"], dtype=float)
    indices = np.asarray(draws["site_indices"])
    sampled = np.asarray(draws["count_draws_by_original_site"])
    ppe_draws = np.asarray(draws["shared_ppe_draws"])
    fixed_indices = np.broadcast_to(np.arange(counts.shape[0]), indices.shape).copy()
    fixed_counts = np.broadcast_to(counts, sampled.shape).copy()
    fixed_ppe = np.broadcast_to(ppe, ppe_draws.shape).copy()
    cases = {
        "joint": (indices, sampled, ppe_draws),
        "fixed_sites_count_and_ppe": (fixed_indices, sampled, ppe_draws),
        "site_only": (indices, fixed_counts, fixed_ppe),
        "count_only": (fixed_indices, sampled, fixed_ppe),
        "ppe_only": (fixed_indices, fixed_counts, ppe_draws),
    }
    results = {
        name: joint_site_cover_draws(
            counts, deposition, *arrays, taxon_measured=measured
        )
        for name, arrays in cases.items()
    }
    if sources != [
        _identity(path, repository) for path in owner_paths
    ] or fixed_identity != _identity(fixed_path, repository):
        raise ValueError("Selected source changed during replay")
    return {
        "scope": "Synthetic fixture; current calculation on retained draws, not historical implementation equivalence or ecological validation.",
        "historical_implementation_equivalence_claimed": False,
        "retained_draw_sha256": DRAW_SHA256,
        "runtime": {"python": sys.version, "numpy": np.__version__},
        "fixed_input": source,
        "fixed_replay": fixed_identity,
        "selected_current_owners": sources,
        "source_identity_scope": "Selected owner files only; not a complete runtime dependency closure.",
        "site_ids": source["site_ids"],
        "taxon_ids": source["taxon_ids"],
        "draw_count": len(indices),
        "scenarios": {
            name: {
                "mean_cover": result.mean_cover.tolist(),
                "standard_error": result.standard_error.tolist(),
                "covariance": result.covariance.tolist(),
                "covariance_status": result.covariance_status,
            }
            for name, result in results.items()
        },
    }


def main() -> None:
    """Print the current-owner replay with its selected source identities."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    args = parser.parse_args()
    root = args.repository.resolve()
    print(
        json.dumps(
            calculate(root, (root / DRAW_PATH).read_bytes()), indent=2, allow_nan=False
        )
    )


if __name__ == "__main__":
    main()
