"""Reconcile the source roster and the compiled finite-window verdict."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from .requests import Request, canonical
from .source import Profile

_SHA256 = re.compile(r"[0-9a-f]{64}")
_VERDICTS = {
    "accepted": (0, b"cereal-window-pair-accepted\n"),
    "no_pair_in_roster": (2, b"no-pair-in-roster\n"),
    "empty_positive_roster": (3, b"empty-roster\n"),
}


@dataclass(frozen=True)
class Checker:
    """An independently supplied executable and its pinned byte identity."""

    executable: Path
    expected_sha256: str

    def check_identity(self) -> None:
        """Refuse an unpinned, replaced or nonordinary checker."""
        if (
            not isinstance(self.expected_sha256, str)
            or _SHA256.fullmatch(self.expected_sha256) is None
            or sha256(
                read_regular_file(self.executable, max_bytes=256 * 1024 * 1024)
            ).hexdigest()
            != self.expected_sha256
        ):
            raise ValueError(
                "The scoped cereal checker differs from its independent build pin"
            )

    def run(self, body: bytes, verdict: str) -> None:
        """Compare actual exit code and reply with the independent expected branch."""
        self.check_identity()
        result = subprocess.run(
            [str(self.executable.absolute())],
            input=body,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.check_identity()
        if result.stderr or (result.returncode, result.stdout) != _VERDICTS[verdict]:
            raise ValueError(
                "Compiled cereal checker differs from the independent roster verdict"
            )


def _reported_count(observations: list[dict[str, Any]], request: Request) -> int | None:
    cells = [cell for cell in observations if cell.get("taxonid") == request.taxon]
    if not cells:
        return None
    if len(cells) != 1:
        raise ValueError(
            "A native cereal sample/taxon occurrence is duplicated or ambiguous"
        )
    (cell,) = cells
    count = cell.get("value")
    if (
        type(cell.get("taxonid")) is not int
        or (
            cell.get("variablename"),
            cell.get("element"),
            cell.get("elementtype"),
            cell.get("units"),
        )
        != (request.label, "pollen", "pollen", "NISP")
        or type(count) is not int
        or count < 0
    ):
        raise ValueError(
            "A native cereal occurrence has a foreign taxon label, source channel or count"
        )
    return count


def _confirmed(
    profile: Profile, request: Request
) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    scope = request.profile(profile.snapshot, profile.response)
    sample_rows = []
    positive = []
    younger = older = None
    for sample, native in sorted(profile.samples.items()):
        count = _reported_count(native.observations, request)
        point = native.point.tenths_bp
        window = None
        if native.point.status == "eligible_point" and point is not None:
            if request.younger[0] <= point < request.younger[1]:
                window = "younger"
            elif request.older[0] <= point < request.older[1]:
                window = "older"
            else:
                window = "outside"
        sample_rows.append(
            {
                "sample": sample,
                "analysis_unit": native.analysis_unit,
                "age_tenths_bp": point,
                "point_status": native.point.status,
                "window": window,
                "count": count,
                "reporting": "unreported"
                if count is None
                else "reported_positive"
                if count > 0
                else "reported_zero",
            }
        )
        if window is None or count is None or count == 0:
            continue
        occurrence = {
            "profile": scope,
            "sample": sample,
            "occurrenceSample": sample,
            "ageTenthsBp": point,
            "count": count,
        }
        positive.append(occurrence)
        if window == "younger" and younger is None:
            younger = occurrence
        if window == "older" and older is None:
            older = occurrence
    pair = younger is not None and older is not None
    payload = {
        "schemaVersion": 1,
        "profile": scope,
        "observations": positive,
        "younger": younger if pair else None,
        "older": older if pair else None,
        "youngerLower": request.younger[0],
        "youngerUpper": request.younger[1],
        "olderLower": request.older[0],
        "olderUpper": request.older[1],
    }
    verdict = (
        "accepted"
        if pair
        else "no_pair_in_roster"
        if positive
        else "empty_positive_roster"
    )
    return payload, sample_rows, verdict


def check_source_request(
    checker: Checker,
    request: Request,
    source: Profile,
    supplied: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check one independent source request without inheriting fields from the caller."""
    payload, rows, verdict = _confirmed(source, request)
    request_bytes = canonical(payload)
    if supplied is not None and canonical(supplied) != request_bytes:
        raise ValueError(
            "The supplied cereal request differs from its authorized native roster"
        )
    checker.run(request_bytes, verdict)
    return {
        "id": request.name,
        "status": verdict,
        "request_sha256": sha256(request_bytes).hexdigest(),
        "profile": payload["profile"],
        "windows_tenths_bp": {
            "younger": list(request.younger),
            "older": list(request.older),
        },
        "samples": rows,
        "roster": {
            "registered_samples": len(rows),
            "admitted_positive_occurrences": len(payload["observations"]),
            "reporting": dict(Counter(row["reporting"] for row in rows)),
            "point_status": dict(Counter(row["point_status"] for row in rows)),
            "positive_window_counts": dict(
                Counter(
                    row["window"]
                    for row in rows
                    if row["window"] is not None
                    and row["reporting"] == "reported_positive"
                )
            ),
        },
        "witnesses": (
            [payload["younger"]["sample"], payload["older"]["sample"]]
            if verdict == "accepted"
            else []
        ),
    }
