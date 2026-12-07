"""Capture the exact historical LandClim receipt against its current successor."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

from bijux_pollenomics.core.filesystem import BoundedInputTree, read_regular_file

_PREDECESSOR = "eb4350724c176d0dbcb7e441f2d21489bdae1cfff7ebe3088eab27093f315677"
_SUCCESSOR = "c2a34ecfc5fc83a811b9a7d84eb3ff4d44edce403f1c06d3de9cc43048ddf80e"
_RECEIPT = "landclim_sources.json"
_CONTRIBUTOR = "landclim_ii_contributors.xlsx"


@dataclass(frozen=True)
class LandClimReceiptView:
    """One exact receipt epoch and the immutable assets admitted by it."""

    receipt_sha256: str
    assets: Mapping[str, bytes]

    def __post_init__(self) -> None:
        """Keep the asset membership independent of mutable caller dictionaries."""
        if any(
            type(name) is not str or type(value) is not bytes
            for name, value in self.assets.items()
        ):
            raise ValueError("LandClim view requires immutable byte assets")
        object.__setattr__(self, "assets", MappingProxyType(dict(self.assets)))

    def asset(self, name: str) -> bytes:
        """Return only a member recorded by this receipt epoch."""
        try:
            return self.assets[name]
        except KeyError as error:
            raise ValueError(f"LandClim asset not in this receipt: {name}") from error


@dataclass(frozen=True)
class LandClimReceiptViews:
    """Two receipt-specific views sharing one verified asset capture."""

    predecessor: LandClimReceiptView
    successor: LandClimReceiptView


def capture_receipt_views(
    raw_dir: Path, predecessor_receipt: Path
) -> LandClimReceiptViews:
    """Capture exact predecessor and successor views without duplicating assets.

    This establishes correspondence for the two named receipt epochs only;
    it does not establish rights or scientific admission.
    """
    predecessor = read_regular_file(predecessor_receipt, max_bytes=65536)
    if hashlib.sha256(predecessor).hexdigest() != _PREDECESSOR:
        raise ValueError("LandClim predecessor receipt digest differs")
    old = json.loads(predecessor)
    with BoundedInputTree(raw_dir, max_bytes=16_000_000, max_files=9) as tree:
        receipt = tree.read(tree.root / _RECEIPT, max_bytes=65536)
        if hashlib.sha256(receipt).hexdigest() != _SUCCESSOR:
            raise ValueError("LandClim current receipt digest differs")
        current = json.loads(receipt)
        old_assets = {row["filename"]: row for row in old["assets"]}
        current_assets = {row["filename"]: row for row in current["assets"]}
        if (
            len(old_assets) != 7
            or len(current_assets) != 8
            or set(current_assets) != set(old_assets) | {_CONTRIBUTOR}
            or any(current_assets[name] != row for name, row in old_assets.items())
            or set(tree.files) != set(current_assets) | {_RECEIPT}
        ):
            raise ValueError(
                "LandClim predecessor and current asset inventories differ"
            )
        captured = {}
        for name, row in current_assets.items():
            raw = tree.read(tree.root / name, max_bytes=row["size_bytes"])
            if (
                len(raw) != row["size_bytes"]
                or hashlib.sha256(raw).hexdigest() != row["sha256"]
            ):
                raise ValueError(f"LandClim current asset digest differs: {name}")
            captured[name] = raw
        tree.check()
    return LandClimReceiptViews(
        predecessor=LandClimReceiptView(
            _PREDECESSOR,
            MappingProxyType({name: captured[name] for name in old_assets}),
        ),
        successor=LandClimReceiptView(_SUCCESSOR, MappingProxyType(captured)),
    )


def capture_predecessor_assets(
    raw_dir: Path, predecessor_receipt: Path
) -> dict[str, bytes]:
    """Preserve the legacy eight-asset return contract for existing callers."""
    return dict(capture_receipt_views(raw_dir, predecessor_receipt).successor.assets)
