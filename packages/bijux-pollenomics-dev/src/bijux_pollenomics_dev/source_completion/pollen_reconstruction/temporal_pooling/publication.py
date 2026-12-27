"""Publish private, source-qualified temporal-pooling review products."""

from __future__ import annotations

import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_lra import api
from bijux_pollenomics_lra.models import configuration
from bijux_pollenomics_lra.resources import examples
from bijux_pollenomics_lra.workflows import local

from ...pollen_count_balance.products import csv_bytes
from ...swedish_recent_ages.delivery import publish_bundle
from ...swedish_source_use.purposes import TEMPORAL_POOLING
from ..observed_profiles import chronology_access
from . import eligibility, products, synthetic

_MAX = 128 * 1024 * 1024
_OWNER_PATHS = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/observed_profiles/chronology_access.py",
    *(
        f"packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/temporal_pooling/{name}.py"
        for name in ("eligibility", "products", "publication", "synthetic")
    ),
    *(
        f"packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/{name}"
        for name in (
            "api.py",
            "models/configuration.py",
            "resources/examples.py",
            "workflows/local.py",
        )
    ),
)


def _json(value: object) -> bytes:
    return (
        json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def build_files(counts: dict[str, Any], ages: dict[str, Any]) -> dict[str, bytes]:
    """Keep unassessed registered windows separate from synthetic inversions."""
    inventory = eligibility.inventory_unassessed_windows(counts, ages)
    files = products.synthetic_products()
    files["registered-windows.csv"] = csv_bytes(inventory.pop("windows"))
    files["source-account.json"] = _json(inventory)
    files["readme.txt"] = (
        b"Registered site-windows describe a supplied request without an approved "
        b"chronology, compatible pooled counts, denominator or regional model. "
        b"They are unassessed, not zero and not proof that all possible requests "
        b"are ineligible. Synthetic Gras excludes Secale by assumption, uses an "
        b"assumed example PPE and is not an admitted source taxonomy. "
        b"The synthetic result is not field validation. Count and duration "
        b"weights differ, so the contrast combines weighting and model response.\n"
    )
    return files


def _validate_owners(root: Path) -> None:
    prefix = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction"
    )
    for module, relative in (
        (chronology_access, "observed_profiles/chronology_access.py"),
        (eligibility, "temporal_pooling/eligibility.py"),
        (products, "temporal_pooling/products.py"),
        (synthetic, "temporal_pooling/synthetic.py"),
    ):
        if Path(str(module.__file__)).resolve() != (prefix / relative).resolve():
            raise ValueError("Imported temporal pooling owner differs from checkout")
    if (
        Path(__file__).resolve()
        != (prefix / "temporal_pooling/publication.py").resolve()
    ):
        raise ValueError("Imported temporal pooling publisher differs from checkout")
    lra = root / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
    for module, relative in (
        (api, "api.py"),
        (configuration, "models/configuration.py"),
        (examples, "resources/examples.py"),
        (local, "workflows/local.py"),
    ):
        if Path(str(module.__file__)).resolve() != (lra / relative).resolve():
            raise ValueError("Imported LOVE owner differs from checkout")
    if not (
        vars(products).get("compare_synthetic") is synthetic.compare_synthetic
        and vars(synthetic).get("run_love") is api.run_love is local.run_love
        and vars(synthetic).get("LoveConfig")
        is api.LoveConfig
        is configuration.LoveConfig
        and vars(synthetic).get("load_love_example") is examples.load_love_example
    ):
        raise ValueError("Imported LOVE callable differs from its owner")


def _owner_hashes(root: Path) -> dict[str, str]:
    return {
        name: sha256(read_regular_file(root / name, max_bytes=_MAX)).hexdigest()
        for name in _OWNER_PATHS
    }


def _require_unchanged_owners(root: Path, expected: dict[str, str]) -> None:
    if _owner_hashes(root) != expected:
        raise ValueError("Temporal pooling source owners changed during review")


def deliver(
    repository: Path,
    output: Path,
    *,
    raw: Path,
    relational: Path,
    register: Path,
    register_sha256: str,
    screen: Path,
    policy: Path,
    capture_receipt: Path,
    capture_sha256: str,
    responses: Path,
    historical_records: Path,
) -> dict[str, Any]:
    """Reassess source uses and write one private, non-overwriting artifact tree."""
    root = repository.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ):
        raise ValueError("Producer checkout has uncommitted tracked changes")
    _validate_owners(root)
    owner_hashes = _owner_hashes(root)
    counts, ages = chronology_access.collect_profile_inputs(
        raw,
        relational,
        register,
        register_sha256,
        screen,
        policy=policy,
        capture_receipt=capture_receipt,
        trusted_capture_sha256=capture_sha256,
        public_responses=responses,
        historical_records=historical_records,
        purpose=TEMPORAL_POOLING,
    )
    files = build_files(counts, ages)
    evidence = read_neotoma_evidence(raw, relational)
    if (
        evidence.input_records() != counts["source_inputs"]
        or evidence.manifest()["source_snapshot_id"] != counts["source_snapshot_id"]
    ):
        raise ValueError("Native source changed during temporal pooling review")
    evidence.assert_unchanged()
    for path, expected in (
        (register, counts["register_sha256"]),
        (screen, counts["retained_screen_sha256"]),
    ):
        if sha256(read_regular_file(path, max_bytes=_MAX)).hexdigest() != expected:
            raise ValueError(
                "Register or screen changed during temporal pooling review"
            )
    for name, expected in counts["source_use"]["authority_input_sha256"].items():
        path = Path(name)
        if (
            path.is_symlink()
            or sha256(read_regular_file(path, max_bytes=_MAX)).hexdigest() != expected
        ):
            raise ValueError("Source authority changed during temporal pooling review")
    _validate_owners(root)
    _require_unchanged_owners(root, owner_hashes)
    manifest = {
        "producer_revision": revision,
        "checked_owner_sha256": owner_hashes,
        "runtime_versions": {
            "python": platform.python_version(),
            **{name: version(name) for name in ("numpy", "pandas", "scipy", "pyarrow")},
        },
        "source_snapshot_id": counts["source_snapshot_id"],
        "register_sha256": counts["register_sha256"],
        "screen_sha256": counts["retained_screen_sha256"],
        "source_inputs": counts["source_inputs"],
        "source_use": counts["source_use"],
        "chronology_authorities": ages["authorities"],
        "chronology_refusals": ages["refusals"],
        "files_sha256": {
            name: sha256(value).hexdigest() for name, value in sorted(files.items())
        },
    }
    files["manifest.json"] = _json(manifest)
    publish_bundle(root, output, files)
    return manifest


def main() -> None:
    """Run the source-qualified private review from explicitly identified inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "repository",
        "output",
        "raw",
        "relational",
        "register",
        "screen",
        "policy",
        "capture-receipt",
        "responses",
        "historical-records",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    args = parser.parse_args()
    deliver(
        args.repository,
        args.output,
        raw=args.raw,
        relational=args.relational,
        register=args.register,
        register_sha256=args.register_sha256,
        screen=args.screen,
        policy=args.policy,
        capture_receipt=args.capture_receipt,
        capture_sha256=args.capture_sha256,
        responses=args.responses,
        historical_records=args.historical_records,
    )


if __name__ == "__main__":
    main()
