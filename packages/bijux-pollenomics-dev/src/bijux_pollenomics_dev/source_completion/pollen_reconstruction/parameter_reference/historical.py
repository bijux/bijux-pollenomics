"""Compare a documented historical rescaling with its attributed printed table."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from io import BytesIO
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows_bytes

from .sources import checked_bytes

TABLE_A1_SHA256 = "7601a248be84d364a72b54ab4b4c66d2f7941b132bc22cdb4b7d06105ae0bc06"
TABLE_A2_SHA256 = "c53845bc94153433c4487f655428fa786018ea8d0e4e6b2ba19356e4c991cd2b"
HELLMAN_SHA256 = "4abeff940d5871015d972d1b676a84f8bcbbdca4c0892aa99334b29f644f4203"
DISPLAY_TOLERANCE = Fraction(1, 200)


def _printed_parameter(page: str, label: str) -> Decimal:
    found = re.findall(
        rf"^{re.escape(label)} +[0-9.]+ +([0-9.]+) +x(?: +x)* *$", page, re.MULTILINE
    )
    if len(found) != 1:
        raise ValueError(
            f"Hellman printed parameter row is absent or ambiguous: {label}"
        )
    return Decimal(found[0])


def compare_historical(table_a1: Path, table_a2: Path, hellman: Path) -> dict[str, Any]:
    """Read both editions and compare the attributed conversion at display precision."""
    import pypdf  # type: ignore[import-not-found,unused-ignore]

    study = read_xlsx_sheet_rows_bytes(
        checked_bytes(table_a1, TABLE_A1_SHA256), "Table A1 Compilation"
    )
    # Preserve the publisher’s literal worksheet name.
    population = read_xlsx_sheet_rows_bytes(
        checked_bytes(table_a2, TABLE_A2_SHA256),
        "Tablle A2 studies",  # codespell:ignore tablle
    )
    page = (
        pypdf.PdfReader(BytesIO(checked_bytes(hellman, HELLMAN_SHA256)))
        .pages[7]
        .extract_text()
    )
    position = 105  # Excel DB, source study 37.
    if (
        study[8][position] != "ERV-3"
        or study[10][position] != "NA"
        or study[11][position] != "Juniperus"
        or study[109][:2] != ["Graminae", "Poaceae"]
        or study[110][position] != ""
        or population[37][:6]
        != ["Sweden", "Southern Sweden", "Moss", "Sugita et al., 1999", "37", "No"]
        or _printed_parameter(page, "Poaceae") != 1
    ):
        raise ValueError("Historical study, reference or use boundary differs")
    bridge = Decimal(study[109][position])
    if not bridge.is_finite() or bridge <= 0:
        raise ValueError("Historical bridge does not supply a positive ratio")
    rows = []
    for ordinal, original, printed in (
        (87, "Juniperus", "Juniperus communis"),
        (55, "Secale", "Secale cereale"),
    ):
        if study[ordinal - 1][0] != original:
            raise ValueError("Historical estimate taxon axis differs")
        estimate = Fraction(Decimal(study[ordinal - 1][position]))
        transformed = estimate / Fraction(bridge)
        reported = _printed_parameter(page, printed)
        if abs(transformed - Fraction(reported)) > DISPLAY_TOLERANCE:
            raise ValueError(
                "Published reference conversion is outside display tolerance"
            )
        rows.append(
            {
                "native_taxon": original,
                "printed_taxon": printed,
                "source_cell": f"DB{ordinal}",
                "native_estimate": str(estimate),
                "conditional_ratio": str(transformed),
                "printed_estimate": str(reported),
            }
        )
    return {
        "scope": "Documentary correspondence of the attributed Sugita estimates and Hellman printed PPEs. No taxon interchange, independent estimate or calibrated uncertainty is admitted.",
        "source_identity": {
            "PANGAEA.922661 Table A1": TABLE_A1_SHA256,
            "PANGAEA.922661 Table A2": TABLE_A2_SHA256,
            "10.1007/s00334-008-0149-7 printed p.452 Table 3": HELLMAN_SHA256,
        },
        "source_reference": "Juniperus",
        "conditional_bridge": {
            "native_taxon": "Graminae",
            "worksheet_group": "Poaceae",
            "source_cell": "DB110",
            "estimate": str(bridge),
        },
        "target_printed_reference": "Poaceae",
        "study_compiled_RPP_eligible": False,
        "absolute_display_tolerance": str(Decimal("0.005")),
        "historical_joint_uncertainty": {
            "status": "unavailable",
            "reason": "DB11 has no uncertainty type and no joint covariance is supplied.",
        },
        "raw_source_redistribution_authorized": False,
        "rows": rows,
    }
