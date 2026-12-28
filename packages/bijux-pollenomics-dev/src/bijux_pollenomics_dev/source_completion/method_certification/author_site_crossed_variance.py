"""Verify crossed REVEALS variance on the retained author grid and paired draws."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
import csv
from fractions import Fraction
from hashlib import sha256
import io
from itertools import combinations_with_replacement
import json
from math import factorial, prod
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
from bijux_pollenomics.core.filesystem.regular_inputs import read_regular_file
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)
from bijux_pollenomics_lra.reconstruction.uncertainty.joint_site_draws import (
    _closed_joint_draws,
)

from .author_site_ppe_qualification import ACCOUNT, REPORT_SHA256, _pinned, qualify
from .crossed_variance import certify_variance, variance_request

AUDITED_TAXA = ("Cyperaceae", "Cerealia.t")
PAIRED_COUNT = 1024


def _encoded(value: object) -> bytes:
    return (json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _roster_law(site_count: int) -> dict[tuple[int, ...], int]:
    """Enumerate the unordered rosters with exact ordered-slot multiplicities."""
    if not 1 <= site_count <= 6:
        raise ValueError("Crossed source roster requires one to six admitted sites")
    permutations = factorial(site_count)
    weights = {
        roster: permutations // prod(factorial(n) for n in Counter(roster).values())
        for roster in combinations_with_replacement(range(site_count), site_count)
    }
    if sum(weights.values()) != site_count**site_count:
        raise ValueError("Crossed site bootstrap weights do not conserve ordered slots")
    return weights


def _paired_inputs(
    retained: dict[str, Any], frozen: bytes, qualified: dict[str, Any]
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any], np.ndarray[Any, Any], list[str]]:
    if sha256(frozen).hexdigest() != qualified["draws_sha256"]:
        raise ValueError(
            "Crossed input replaced or rearranged the frozen count/PPE pairs"
        )
    draws = json.loads(frozen)
    site_rows = np.asarray(draws["site_indices"])
    counts = np.asarray(draws["count_draws_by_original_site"])
    ppe = np.asarray(draws["shared_ppe_draws"], dtype=np.float64)
    sites = retained["site_ids"]
    taxa = retained["prepared_targets"]
    if (
        len(sites) != 6
        or len(set(sites)) != 6
        or len(taxa) != 10
        or len(set(taxa)) != 10
        or site_rows.shape != (PAIRED_COUNT, 6)
        or site_rows.dtype.kind not in "iu"
        or np.any((site_rows < 0) | (site_rows >= 6))
        or counts.shape != (PAIRED_COUNT, 6, 10)
        or counts.dtype.kind not in "iu"
        or np.any(counts < 0)
        or not np.all(counts.sum(axis=2) == retained["selected_counts_by_site"])
        or ppe.shape != (PAIRED_COUNT, 10)
        or not np.isfinite(ppe).all()
        or np.any(ppe <= 0)
    ):
        raise ValueError("Crossed author-site geometry, count or PPE axes differ")
    # Keep one identifier for each occurrence, even if a pair value repeats.
    # The identifier includes the labelled axes as well as both payloads.
    pair_ids = [
        sha256(_encoded([ordinal, sites, taxa, count, factor])).hexdigest()
        for ordinal, (count, factor) in enumerate(
            zip(
                draws["count_draws_by_original_site"],
                draws["shared_ppe_draws"],
                strict=True,
            )
        )
    ]
    return site_rows, counts, ppe, pair_ids


def _crossed_covers(
    rosters: Sequence[tuple[int, ...]],
    counts: np.ndarray[Any, Any],
    deposition: np.ndarray[Any, Any],
    ppe: np.ndarray[Any, Any],
    focal: list[int],
) -> np.ndarray[Any, Any]:
    result = np.empty((len(rosters), len(ppe), len(focal)), dtype=np.float64)
    for ordinal, roster in enumerate(rosters):
        indexes = list(roster)
        result[ordinal] = _closed_joint_draws(
            counts[:, indexes], deposition[indexes], ppe
        )[:, focal]
    return result


def _checked_components(
    response: np.ndarray[Any, Any], site_weights: list[int], checker: Path
) -> dict[str, object]:
    request = variance_request(response, site_weights, [1] * response.shape[1])
    summary = certify_variance(request, checker)
    moments = request["moments"]
    total = moments["total"]
    summary["percent_display"] = {
        name: f"{float(Fraction(value * 100, total)):.2f}" if total else None
        for name, value in moments.items()
        if name != "total"
    }
    return summary


def _consumer_sources(repository: Path) -> dict[str, str]:
    sources = (
        Path(__file__).resolve(),
        Path(variance_request.__code__.co_filename).resolve(),
        Path(_closed_joint_draws.__code__.co_filename).resolve(),
    )
    return {
        path.relative_to(repository).as_posix(): sha256(
            read_regular_file(path, max_bytes=128 * 1024)
        ).hexdigest()
        for path in sources
    }


def crossed_variance(
    source_root: Path, repository: Path, checker: Path
) -> dict[str, object]:
    """Verify the qualified author inputs and certify each crossed variance."""
    checker = checker.resolve(strict=True)
    checker_hash = sha256(
        read_regular_file(checker, max_bytes=64 * 1024 * 1024)
    ).hexdigest()
    consumer_sources = _consumer_sources(repository)
    qualified = qualify(source_root, repository)
    root = repository / ACCOUNT
    retained = json.loads(_pinned(root / "report.json", 128 * 1024, REPORT_SHA256))
    site_rows, counts, ppe, pair_ids = _paired_inputs(
        retained,
        _pinned(root / "draws.json", 2 * 1024 * 1024, retained["draws_sha256"]),
        qualified,
    )
    deposition = np.asarray(retained["deposition"], dtype=np.float64)
    if (
        deposition.shape != (6, 10)
        or not np.isfinite(deposition).all()
        or np.any(deposition <= 0)
    ):
        raise ValueError("Crossed author-site deposition differs")
    archived = _pinned(
        root / "cover-draws.csv", 2 * 1024 * 1024, retained["cover_draws_sha256"]
    )
    header, *rows = csv.reader(io.StringIO(archived.decode()))
    if header != retained["prepared_targets"]:
        raise ValueError("Crossed author-site cover labels differ")
    diagonal = _closed_joint_draws(
        counts[np.arange(PAIRED_COUNT)[:, None], site_rows], deposition[site_rows], ppe
    )
    if not np.array_equal(diagonal, np.asarray(rows, dtype=np.float64)):
        raise ValueError("Original paired author-site cover rows differ")

    sites = retained["site_ids"]
    law = _roster_law(len(sites))
    rosters = list(law)
    archived_weights = Counter(tuple(sorted(row)) for row in site_rows.tolist())
    archived_indexes = [
        i for i, roster in enumerate(rosters) if roster in archived_weights
    ]
    focal = [header.index(name) for name in AUDITED_TAXA]
    covers = _crossed_covers(rosters, counts, deposition, ppe, focal)
    result = {
        name: {
            "declared_bootstrap_product": _checked_components(
                covers[:, :, i], list(law.values()), checker
            ),
            "stored_roster_product_sensitivity": _checked_components(
                covers[archived_indexes, :, i],
                [archived_weights[rosters[index]] for index in archived_indexes],
                checker,
            ),
        }
        for i, name in enumerate(AUDITED_TAXA)
    }
    if (
        sha256(read_regular_file(checker, max_bytes=64 * 1024 * 1024)).hexdigest()
        != checker_hash
    ):
        raise ValueError("Crossed variance checker binary changed during verification")
    if _consumer_sources(repository) != consumer_sources:
        raise ValueError("Crossed variance consumer source changed during verification")
    return {
        "schema_version": "landclim-author-site-crossed-variance.v1",
        "grid_id": retained["grid_id"],
        "window_midpoint_bp": retained["window_midpoint_bp"],
        "site_ids": sites,
        "source_members": retained["private_source_inputs"],
        "prepared_taxon_axis": header,
        "retained_report_sha256": REPORT_SHA256,
        "retained_pair_matrix_sha256": retained["draws_sha256"],
        "retained_diagonal_sha256": retained["cover_draws_sha256"],
        "retained_diagonal_rows_equal": PAIRED_COUNT,
        "qualified_replay_sha256": qualified["replay_sha256"],
        "consumer_source_sha256": consumer_sources,
        "count_ppe_pair_sha256_ordered": pair_ids,
        "rosters": [
            {
                "site_ids": [sites[i] for i in roster],
                "ordered_bootstrap_weight": weight,
                "stored_site_roster_weight": archived_weights[roster],
            }
            for roster, weight in law.items()
        ],
        "aggregation": "Correct each selected site's count draw for deposition, pool the corrected counts, apply the one shared PPE vector, then close on the fixed ten-taxon axis.",
        "declared_site_law": "Six equal-probability site slots with replacement over the six retained author owners.",
        "declared_draw_law": "Equal mass on each of 1024 saved paired count and PPE events, crossed with the separate site roster law.",
        "representation": "Exact weighted variance of binary64 covers from the maintained pooled kernel; canonical roster ordering fixes host reduction.",
        "checker_sha256": checker_hash,
        "taxa": result,
        "scientific_admission": False,
    }


def main() -> None:
    """Publish a private source-bound crossed variance account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    repository = args.repository.resolve(strict=True)
    target = require_absent_artifact_output(repository, args.output)
    result = crossed_variance(
        args.source_root.resolve(strict=True), repository, args.checker
    )
    with OwnedTreeWriter(target, max_files=1, max_bytes=1024 * 1024) as writer:
        writer.write_bytes("variance.json", _encoded(result))
        writer.validate_attachment()


if __name__ == "__main__":
    main()
