"""Check exact source-point encoding and the governed coincidence protocol."""

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    landclim_point_coincidence as bridge,
)

ROOT = Path(__file__).resolve().parents[5]


def checker(value: str | None) -> Path:
    if not value:
        pytest.skip("Compiled point-coincidence checker was not selected")
    result = Path(value)
    assert result.is_file()
    return result


def run(binary: Path, claims: object) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [str(binary)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )


def test_integer_encoding_rejects_nonfinite_and_excess_precision() -> None:
    assert bridge.integer(Decimal("-12.9")) == -12900000000000000
    assert bridge.integer(Decimal("0.000000000000001")) == 1
    with pytest.raises(ValueError, match="scale"):
        bridge.integer(Decimal("0.0000000000000001"))
    with pytest.raises(ValueError, match="finite"):
        bridge.integer(Decimal("NaN"))


def test_changed_source_hash_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "source").write_text("changed")
    monkeypatch.setattr(bridge, "SOURCES", {"source": "0" * 64})
    with pytest.raises(ValueError, match="source differs"):
        bridge.prepare(tmp_path)


def test_source_roster_keeps_missing_points_unevaluated() -> None:
    claims, outcomes = bridge.prepare(ROOT)
    assert len(claims) == 68 and len(outcomes) == 77
    assert (
        sum(
            row["status"] == "not_evaluated" and row["coincident_sequences"] is None
            for row in outcomes
        )
        == 9
    )
    matches = [row for row in outcomes if row["coincident_sequences"]]
    assert matches == [
        {
            "site_id": "neotoma:site:28857",
            "status": "evaluated",
            "coincident_sequences": ["HOLK", "KALV", "TRAL"],
        }
    ]


def test_coincidence_checker_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POINT_COINCIDENCE_CHECKER"))
    claims, _ = bridge.prepare(ROOT)
    accepted = run(binary, claims)
    assert (accepted.returncode, accepted.stdout) == (
        0,
        b"coincident-points-accepted\n",
    )
    reversed_claims = deepcopy(claims)
    for claim in reversed_claims:
        claim["records"].reverse()
    assert run(binary, reversed_claims).returncode == 0
    target = next(claim for claim in claims if claim["expected"])
    changed = deepcopy(target)
    changed["expected"].remove("KALV")
    assert run(binary, [changed]).returncode != 0
    changed = deepcopy(target)
    assert abs(changed["target"]["longitude"]) > 2**53
    changed["target"]["longitude"] += 1
    assert run(binary, [changed]).returncode != 0
    changed = deepcopy(target)
    changed["records"].append(deepcopy(changed["records"][0]))
    assert run(binary, [changed]).returncode != 0
    assert run(binary, []).returncode != 0


def test_source_coincidence_consumer() -> None:
    result = bridge.checked_result(
        ROOT, checker(os.environ.get("BIJUX_LRA_POINT_COINCIDENCE_CHECKER"))
    )
    assert len(result["subjects"]) == 77
    assert sum(row["status"] == "not_evaluated" for row in result["subjects"]) == 9
    target = next(
        row for row in result["subjects"] if row["site_id"] == "neotoma:site:28857"
    )
    assert target["coincident_sequences"] == ["HOLK", "KALV", "TRAL"]
    assert "physical location" in result["scope"]


@pytest.mark.parametrize(
    "returncode,stdout", [(1, b"coincident-points-accepted\n"), (0, b"wrong\n")]
)
def test_failed_checker_or_wrong_output_cannot_publish(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, returncode: int, stdout: bytes
) -> None:
    monkeypatch.setattr(bridge, "prepare", lambda _root: ([{"claim": 1}], []))
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, returncode, stdout, b""
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        bridge.checked_result(tmp_path, tmp_path / "checker")
