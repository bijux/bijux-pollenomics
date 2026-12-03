"""Verify one retained PPE nominal-map correspondence without replaying science.

Run explicitly with the repository and preserved-store paths::

    python -m bijux_pollenomics_dev.essd_reproduction.nordic_coupled.nominal_publication_correspondence --repository REPOSITORY --archive PRESERVED_STORE

This check does not authenticate the source lock, loaded runtime, reader content,
historical execution, scientific acceptance, or redistribution rights. Reads are
not atomic. It does not modify the receipt, archive or report outputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from .regional_counting_uncertainty import asset

NOMINAL_PATH = (
    "reports/science/pollen-reconstruction/nordic-coupled-workflow/publication.json"
)
PPE_MAP_PATH = "reports/science/pollen-reconstruction/nordic-coupled-workflow/ppe-sensitivity-publication.json"
CURRENT_SHA256 = "638c34bee23cdcb7992483f8537969e06b221eb6dade3f10cb37de59ff86c37d"
RECEIPT_SHA256 = "55d34ebea28938b4380cd45e3c395f907335e385404455d2b20789f9f053e065"
HISTORICAL_SHA256 = "1f093b18c86f832ebfd9b9282e71428bbd6d2be007a402b7e51b5343117afca8"
HISTORICAL_SIZE = 27951
OLD_READER_BLOCK = (
    b'  "public_reader": {\n'
    b'    "path": "reports/science/pollen-reconstruction/nordic-coupled-workflow/README.md",\n'
    b'    "sha256": "851f5fbe96286dc13912f8ab007b934ead67128bd43100c3ba685ad398a53cb3",\n'
    b'    "bytes": 24294\n'
    b"  }"
)
CURRENT_READER_BLOCK = (
    b'  "public_reader": {\n'
    b'    "path": "reports/science/pollen-reconstruction/nordic-coupled-workflow/README.md",\n'
    b'    "sha256": "9aa368ac855de06d8d9a2c64bb07ee2a5794e30d9fdbf016dd0e594e8a71d34a",\n'
    b'    "bytes": 63788\n'
    b"  }"
)


def _locked_file(repository: Path, relative: str, expected: str) -> bytes:
    path = repository / relative
    if (
        path.is_symlink()
        or not path.is_file()
        or not path.resolve().is_relative_to(repository.resolve())
        or path.stat().st_size > 1024**2
    ):
        raise ValueError("Missing or unsafe retained publication input")
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != expected:
        raise ValueError("Retained publication input identity differs")
    return body


def verify_nominal_publication_correspondence(
    repository: Path, archive: Path
) -> dict[str, Any]:
    """Verify exact bytes only; no reader, execution, rights or science conclusion."""
    lock = json.loads((repository / "reports/source-lock.json").read_bytes())
    if (
        lock.get("schema_version") != "research-report-source-lock.v2"
        or lock.get("sources", {}).get(NOMINAL_PATH) != CURRENT_SHA256
        or lock.get("sources", {}).get(PPE_MAP_PATH) != RECEIPT_SHA256
    ):
        raise ValueError("Nominal publication source-lock identities differ")
    current = _locked_file(repository, NOMINAL_PATH, CURRENT_SHA256)
    receipt = json.loads(_locked_file(repository, PPE_MAP_PATH, RECEIPT_SHA256))
    pin = receipt["input_evidence"]["nominal_publication"]
    if (
        not isinstance(pin.get("path"), str)
        or not pin["path"].endswith("/" + NOMINAL_PATH)
        or pin.get("sha256") != HISTORICAL_SHA256
        or type(pin.get("bytes")) is not int
        or pin["bytes"] != HISTORICAL_SIZE
    ):
        raise ValueError("PPE nominal publication receipt differs")
    historical = asset(archive, HISTORICAL_SHA256, HISTORICAL_SIZE)
    if (
        historical.count(OLD_READER_BLOCK) != 1
        or current.count(CURRENT_READER_BLOCK) != 1
        or historical.replace(OLD_READER_BLOCK, CURRENT_READER_BLOCK, 1) != current
    ):
        raise ValueError("Nominal publication reader metadata correspondence differs")
    return {
        "historical_publication_sha256": HISTORICAL_SHA256,
        "current_publication_sha256": CURRENT_SHA256,
        "changed_fields": ("public_reader.sha256", "public_reader.bytes"),
        "reader_content_verified": False,
        "historical_execution_verified": False,
        "scientific_acceptance_verified": False,
        "redistribution_rights_verified": False,
    }


def main(argv: list[str] | None = None) -> None:
    """Run the optional read-only byte correspondence check."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args(argv)
    result = verify_nominal_publication_correspondence(args.repository, args.archive)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
