"""Bind exported sequence counts to their retained workbook window declarations."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json

from .contracts import (
    LandClimStudyInventoryRefusal,
    LandClimStudyMetadataInventory,
    StudyMetadataRecord,
)

_WINDOWS = (
    "0-100",
    "100-350",
    "350-700",
    "700-1200",
    "1200-1700",
    "1700-2200",
    "2200-2700",
    "2700-3200",
    "3200-3700",
    "3700-4200",
    "4200-4700",
    "4700-5200",
    "5200-5700",
    "5700-6200",
    "6200-6700",
    "6700-7200",
    "7200-7700",
    "7700-8200",
    "8200-8700",
    "8700-9200",
    "9200-9700",
    "9700-10200",
    "10200-10700",
    "10700-11200",
    "11200-11700",
)
_PREFIX = "937075:"


@dataclass(frozen=True)
class SequenceWindowEvidence:
    """Recorded fields for one uniquely matched exported sequence.

    Window flags describe the workbook, not independently authenticated sample
    membership. A missing total or flag remains None. The exported count has
    its own legacy meaning and is not substituted for either source field.
    """

    record_id: str
    source_locator: str
    exported_record_count: int
    reported_total: str | None
    window_flags: tuple[tuple[str, str | None], ...]
    reported_youngest_bp: str | None = None
    reported_oldest_bp: str | None = None
    reported_sample_count: str | None = None

    @property
    def marked_window_count(self) -> int:
        """Count only explicit source L/B marks; unknowns remain in flags."""
        return sum(flag in {"L", "B"} for _, flag in self.window_flags)


@dataclass(frozen=True)
class WindowEvidence:
    """Identity-bearing join; export bytes are identified, not authenticated."""

    workbook_sha256: str
    inventory_sha256: str
    export_sha256: str
    sequences: tuple[SequenceWindowEvidence, ...]


def bind_exported_window_evidence(
    inventory: LandClimStudyMetadataInventory, export_bytes: bytes
) -> WindowEvidence:
    """Join LandClim II export IDs to unique retained rows without resolving gaps."""
    if (
        not isinstance(inventory, LandClimStudyMetadataInventory)
        or type(export_bytes) is not bytes
    ):
        raise LandClimStudyInventoryRefusal(
            "window evidence requires inventory and export bytes"
        )
    try:
        export = json.loads(export_bytes)
    except (ValueError, UnicodeDecodeError) as error:
        raise LandClimStudyInventoryRefusal("invalid sequence export") from error
    if (
        not isinstance(export, dict)
        or export.get("type") != "FeatureCollection"
        or not isinstance(export.get("features"), list)
    ):
        raise LandClimStudyInventoryRefusal("invalid sequence feature collection")
    source: dict[str, list[StudyMetadataRecord]] = {}
    for row in inventory.records:
        values = {cell.column: cell.raw for cell in row.values}
        name = values.get("csvfilename")
        if name:
            source.setdefault(name, []).append(row)
    matched: list[SequenceWindowEvidence] = []
    seen: set[str] = set()
    for feature in export["features"]:
        if not isinstance(feature, dict) or not isinstance(
            feature.get("properties"), dict
        ):
            raise LandClimStudyInventoryRefusal("invalid exported feature")
        properties = feature["properties"]
        record_id = properties.get("record_id")
        if not isinstance(record_id, str):
            raise LandClimStudyInventoryRefusal("exported record lacks identity")
        if not record_id.startswith(_PREFIX):
            continue
        if record_id in seen:
            raise LandClimStudyInventoryRefusal("duplicate exported sequence identity")
        seen.add(record_id)
        candidates = source.get(record_id[len(_PREFIX) :], [])
        if len(candidates) != 1:
            raise LandClimStudyInventoryRefusal(
                "exported sequence lacks unique workbook row"
            )
        row = candidates[0]
        values = {cell.column: cell.raw for cell in row.values}
        count = properties.get("record_count")
        if type(count) is not int or count < 0:
            raise LandClimStudyInventoryRefusal("invalid exported record count")
        flags = tuple((window, values.get(window)) for window in _WINDOWS)
        if any(flag not in {"L", "B", "-", None} for _, flag in flags):
            raise LandClimStudyInventoryRefusal("unrecognized workbook window flag")
        matched.append(
            SequenceWindowEvidence(
                record_id,
                row.source_locator,
                count,
                values.get("nTWs"),
                flags,
                values.get("TopBP"),
                values.get("BotBP"),
                values.get("nPollenSamples"),
            )
        )
    return WindowEvidence(
        inventory.workbook_sha256,
        inventory.sha256,
        hashlib.sha256(export_bytes).hexdigest(),
        tuple(matched),
    )
