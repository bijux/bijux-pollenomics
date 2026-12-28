"""Separate retained response and historical period owners."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

from ...depositional_context.publication import publication_roles
from ...depositional_context.roles import ContextRole
from ...depositional_context.sources import read_bridge
from ..parameter_reference.sources import Transfer, checked_bytes, read_transfer

_BRIDGE_SHA256 = "8013d0e23233db709e1cb81157fd2289b37cf1c2d10d6c74f502a15080ba4622"
_BRIDGE_REVISION = "709ecd310da53739a260dd4afb924eefbc88f427"
_KERNEL_ARCHIVE = Path("packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz")
_KERNEL_SHA256 = "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c"
_WORKBOOKS = {
    "landclim:897303:landclim_i_land_cover_types.xlsx": "SiteData",
    "landclim:897303:landclim_i_plant_functional_types.xlsx": "Site Data",
}


@dataclass(frozen=True)
class ReceptorEvidence:
    """The retained diagnostic case and independent historical source decisions."""

    transfer: Transfer
    regimes: list[dict[str, Any]]
    provenance: dict[str, Any]


def mixed_periods(roles: tuple[ContextRole, ...]) -> list[dict[str, Any]]:
    """Keep the source period claims without authenticating a physical transition."""
    series: dict[tuple[str, str], list[ContextRole]] = defaultdict(list)
    for role in roles:
        if role.source_partition in _WORKBOOKS:
            series[role.source_partition, role.source_context_owner_id].append(role)
    correspondence: dict[str, dict[int, tuple[tuple[str, str | None], ...]]] = {
        workbook: {} for workbook in _WORKBOOKS
    }
    rows = []
    for (workbook, owner), claims in sorted(series.items()):
        if not {"lake", "bog"}.issubset({claim.context_class for claim in claims}):
            continue
        sheet = _WORKBOOKS[workbook]
        native_row = re.fullmatch(
            rf"{re.escape(workbook.removeprefix('landclim:'))}#{sheet}!(\d+)", owner
        )
        if native_row is None or len(claims) != 5:
            raise ValueError("Mixed period source roster is ambiguous")
        row_number = int(native_row[1])
        if row_number in correspondence[workbook]:
            raise ValueError("Mixed period source row repeats")
        periods = []
        for claim in claims:
            label = claim.source_period
            period = re.fullmatch(r"(\d+)-(\d+) cal BP", label or "")
            if (
                period is None
                or int(period[1]) >= int(period[2])
                or claim.dated_regime_status != "source_window_label_only"
                or claim.physical_identity_status != "not_established"
                or claim.model_admission != "not_evaluated"
            ):
                raise ValueError("Mixed period source authority differs")
            periods.append((period[0], claim.literal_context))
            rows.append(
                {
                    "source_workbook": workbook,
                    "source_owner_id": owner,
                    "source_cell": claim.source_locator,
                    "source_window": label,
                    "source_younger_cal_bp": int(period[1]),
                    "source_older_cal_bp": int(period[2]),
                    "source_literal": claim.literal_context,
                    "source_context_class": claim.context_class,
                    "receptor_decision": "withheld",
                    "reason": (
                        "source_period_context_unreported"
                        if claim.context_class == "unknown"
                        else "physical_receptor_and_validity_not_established"
                    ),
                }
            )
        if len({period for period, _ in periods}) != len(periods):
            raise ValueError("Mixed period window repeats")
        correspondence[workbook][row_number] = tuple(sorted(periods))
    first, second = correspondence.values()
    if len(first) != 7 or first != second:
        raise ValueError(
            "Mixed source period claims no longer match their reviewed pair"
        )
    return rows


def read_evidence(repository: Path, bridge: Path) -> ReceptorEvidence:
    """Read exact retained inputs through the existing source and capture owners."""
    bridge_rows, bridge_metadata = read_bridge(bridge, _BRIDGE_SHA256)
    if bridge_metadata["source_revision"] != _BRIDGE_REVISION:
        raise ValueError("Mixed period source revision differs")
    checked_bytes(repository / _KERNEL_ARCHIVE, _KERNEL_SHA256)
    transfer = read_transfer(repository)
    return ReceptorEvidence(
        transfer=transfer,
        regimes=mixed_periods(publication_roles(bridge_rows)),
        provenance={
            "bussjosjon_transfer": transfer.input_identity,
            "mixed_period_source": {
                "bridge_manifest_sha256": _BRIDGE_SHA256,
                "bridge_revision": _BRIDGE_REVISION,
                "bridge_csv_sha256": bridge_metadata["product_sha256"][
                    "sequence-grid-bridge.csv"
                ],
            },
            "disqover_source_archive": {
                "path": str(_KERNEL_ARCHIVE),
                "sha256": _KERNEL_SHA256,
            },
        },
    )
