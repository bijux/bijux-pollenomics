"""Restore the pinned conditional membership receipt from a retained copy."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

MEMBERSHIP = Path("artifacts/swedish-native-reveals/abb-window-native-membership.json")
MEMBERSHIP_SHA256 = "a9bcb935abfc9dbb36b3a8f22a7070ec565e48f14133b3e3a71b060ff054640a"
REQUESTS = (
    Path(
        "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/request.json"
    ),
    Path(
        "reports/science/pollen-reconstruction/abborrtjarnen-panel-support/five-panel-product/request.json"
    ),
)


def recover(input_root: Path, receipt: Path) -> Path:
    """Copy bytes only when both frozen requests identify the same receipt."""
    root = input_root.resolve(strict=True)
    expected = []
    for request in REQUESTS:
        payload = json.loads((root / request).read_bytes())
        members = [
            item for item in payload["evidence"] if item["evidence_id"] == "membership"
        ]
        if len(members) != 1 or members[0]["path"] != MEMBERSHIP.as_posix():
            raise ValueError("The frozen request has an ambiguous membership entry")
        expected.append(members[0]["sha256"])
    if expected[0] != expected[1]:
        raise ValueError("The frozen requests disagree on membership identity")
    if expected[0] != MEMBERSHIP_SHA256:
        raise ValueError("The frozen membership identity differs")
    data = receipt.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected[0]:
        raise ValueError("The retained membership receipt does not match the requests")
    destination = root / MEMBERSHIP
    for directory in (root / "artifacts", destination.parent):
        if directory.is_symlink():
            raise ValueError("The membership destination must not traverse a symlink")
        directory.mkdir(exist_ok=True)
    if destination.is_symlink():
        raise ValueError("The membership destination must not be a symlink")
    if destination.exists():
        if destination.read_bytes() != data:
            raise FileExistsError("A different membership receipt already exists")
        return destination
    with destination.open("xb") as output:
        output.write(data)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    print(recover(args.input_root, args.receipt))


if __name__ == "__main__":
    main()
