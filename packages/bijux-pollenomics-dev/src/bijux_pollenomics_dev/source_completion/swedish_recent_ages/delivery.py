"""Generate a private, source-authorized recent-age evidence bundle."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.owned_tree import publish_new_output_tree

from ..landclim_cereal_screen.source import EDGES
from .capture import capture_signed_frame
from .joint_scenario import source_scenario
from .joint_source import compute_with_joint_source
from .products import endpoint_shifts_svg, recent_extension_csv


def _json(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def public_responses(directory: Path) -> dict[int, bytes]:
    """Read only unambiguous native dataset capture filenames."""
    if not directory.is_dir() or directory.is_symlink():
        raise ValueError("Public response capture directory is invalid")
    result: dict[int, bytes] = {}
    for path in directory.glob("*.json"):
        stem = path.stem
        if not stem.isascii() or not stem.isdecimal():
            continue
        if stem.startswith("0") or len(stem) > 18:
            raise ValueError("Public response capture identity is not canonical")
        identity = int(stem)
        if identity in result:
            raise ValueError("Public response capture identity is duplicated")
        result[identity] = read_regular_file(path, max_bytes=128 * 1024 * 1024)
    return result


def publish_bundle(repository: Path, output: Path, files: dict[str, bytes]) -> None:
    """Atomically publish private files into a new repository artifact tree."""
    root = repository.resolve(strict=True)
    artifacts = root / "artifacts"
    if artifacts.is_symlink() or not artifacts.is_dir():
        raise ValueError("Repository artifacts must be an ordinary directory")
    artifacts = artifacts.resolve(strict=True)
    target = output if output.is_absolute() else root / output
    parent = target.parent.resolve(strict=True)
    if (
        not parent.is_relative_to(artifacts)
        or not target.name
        or target.name in {".", ".."}
    ):
        raise ValueError("Private output must be inside repository artifacts")
    if not files or any(
        Path(name).name != name or name in {".", ".."} or not isinstance(value, bytes)
        for name, value in files.items()
    ):
        raise ValueError("Private output names and bytes are invalid")
    staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.", dir=parent))
    os.chmod(staging, 0o700)
    for name, content in files.items():
        path = staging / name
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    publish_new_output_tree(
        final_output_root=parent / target.name, staging_output_root=staging
    )


def deliver(
    repository: Path,
    output: Path,
    authority: Path,
    *,
    screen_sha256: str,
    protocol_sha256: str,
    capture_sha256: str,
) -> dict[str, Any]:
    """Build the historical signed-age and jointly licensed Ageröds products."""
    root = repository.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    dirty = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    )
    if dirty:
        raise ValueError("The producer checkout has uncommitted tracked changes")
    authority = authority.resolve(strict=True)
    policy = read_regular_file(
        authority / "neotoma-policy.html", max_bytes=8 * 1024 * 1024
    )
    receipt = read_regular_file(
        authority / "current-public-dataset-comparison.json", max_bytes=32 * 1024 * 1024
    )
    public = public_responses(authority / "public-downloads")
    raw = root / "data/neotoma/raw/neotoma_pollen_dataset_downloads"
    relational = root / "data/neotoma/relational"
    screen = root / "docs/report/source-relations/neotoma/pollen-screen/report.json"
    protocol = root / "docs/report/regions/nordic/swedish-lake-transfer/protocol.json"
    capture = capture_signed_frame(
        raw,
        relational,
        screen,
        screen_sha256,
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=capture_sha256,
        public_responses=public,
        historical_records=authority,
        transfer_protocol_path=protocol,
        transfer_protocol_sha256=protocol_sha256,
    )
    evidence = read_neotoma_evidence(raw, relational)
    roster = tuple(
        sorted(
            int(value["sample_id"].rsplit(":", 1)[1])
            for row in evidence.rows("samples")
            if (value := row.payload()).get("dataset_id") == "neotoma:dataset:12"
        )
    )
    if not roster or len(roster) != len(set(roster)):
        raise ValueError("Ageröds source sample roster is unavailable or duplicated")

    def compute(fields: dict[str, Any], counts: dict[int, Any]) -> dict[str, Any]:
        return source_scenario(
            evidence,
            fields,
            counts,
            chronology_id="neotoma:chronology:12:25792",
            shift=Fraction(26),
            edges=EDGES,
        )

    joint = compute_with_joint_source(
        evidence,
        12,
        roster,
        policy_bytes=policy,
        capture_receipt_bytes=receipt,
        trusted_capture_sha256=capture_sha256,
        public_responses=public,
        compute=compute,
    )
    scenario = joint.value
    svg = endpoint_shifts_svg(
        scenario["scenario"],
        tuple(
            f"neotoma:sample:{number}" for number in (355236, 355237, 355238, 355239)
        ),
        cereal_observations=scenario["literal_cereal_observations"],
    )
    if not isinstance(capture.get("transfer"), dict):
        raise ValueError("Transfer source reconciliation is unavailable")
    files = {
        "recent-extension.csv": recent_extension_csv(
            capture["review"], transfer=capture["transfer"]
        ),
        "endpoint-shifts.svg": svg,
        "signed-frame.json": _json(capture),
        "endpoint-scenario.json": _json(scenario),
    }
    manifest = {
        "schema_version": "swedish-recent-age-evidence.v1",
        "repository_revision": revision,
        "source_snapshot_id": capture["source_snapshot_id"],
        "screen_sha256": screen_sha256,
        "transfer_protocol_sha256": protocol_sha256,
        "public_capture_sha256": capture_sha256,
        "policy_sha256": sha256(policy).hexdigest(),
        "products_sha256": {
            name: sha256(value).hexdigest() for name, value in files.items()
        },
        "joint_chronology_authorities": [
            asdict(value) for value in joint.chronology_authorities
        ],
        "joint_observation_authorities": [
            asdict(value) for value in joint.observation_authorities
        ],
        "units": "calibrated years BP; literal source counts in NISP",
        "scope": "private review only; no model selection, scientific admission, public release, or original acquisition claim",
    }
    files["manifest.json"] = _json(manifest)
    publish_bundle(root, output, files)
    return {
        "source_snapshot_id": capture["source_snapshot_id"],
        "products_sha256": manifest["products_sha256"],
        "manifest_sha256": sha256(files["manifest.json"]).hexdigest(),
    }


def main() -> None:
    """Generate a confined source-bound private evidence bundle."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--screen-sha256", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            deliver(
                args.repository,
                args.output,
                args.authority,
                screen_sha256=args.screen_sha256,
                protocol_sha256=args.protocol_sha256,
                capture_sha256=args.capture_sha256,
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
