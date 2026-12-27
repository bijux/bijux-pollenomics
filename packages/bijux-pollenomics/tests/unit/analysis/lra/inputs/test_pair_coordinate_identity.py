"""Preserve declared decimal coordinates through actual admission paths."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra.batches.execution import _calculate_item
from bijux_pollenomics.analysis.lra.batches.models import (
    LRABatchItem,
    LRABatchLimits,
    canonical_json,
)
from bijux_pollenomics.analysis.lra.batches.receipts import begin_attempt
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.coordinate_identity import DeclaredFloat
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.uncertainty.admission import admit
from bijux_pollenomics.analysis.lra.uncertainty.contracts import JointLRAPlan
from bijux_pollenomics.cli import main
from bijux_pollenomics.core.filesystem import DirectoryAnchor
from tests.unit.analysis.lra.support import request_fixture
from tests.unit.analysis.lra.uncertainty.test_contracts import fixture as joint_fixture


def _encoded_pair(request: dict[str, Any], regional: str, local: str) -> str:
    source = json.dumps(request)
    needle = '"coordinate": 1'
    parts = source.split(needle)
    assert len(parts) == 3
    return (
        parts[0]
        + '"coordinate": '
        + regional
        + parts[1]
        + '"coordinate": '
        + local
        + parts[2]
    )


def test_actual_cli_refuses_distinct_decimal_coordinates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    request = request_fixture(tmp_path, "lra")
    path = tmp_path / "request.json"
    path.write_text(_encoded_pair(request, "1.0", "1.0000000000000001"))
    assert main(["validate-lra-input", str(path), "--input-root", str(tmp_path)]) == 2
    assert (
        json.loads(capsys.readouterr().out)["reason_code"]
        == "inexact_pairing_coordinate"
    )


def test_actual_cli_refuses_nonzero_coordinate_underflow(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    request = request_fixture(tmp_path, "lra")
    path = tmp_path / "request.json"
    path.write_text(_encoded_pair(request, "1e-400", "1e-400"))
    assert main(["validate-lra-input", str(path), "--input-root", str(tmp_path)]) == 2
    assert (
        json.loads(capsys.readouterr().out)["reason_code"]
        == "inexact_pairing_coordinate"
    )


def test_actual_cli_preserves_equal_decimal_identity(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    request = request_fixture(tmp_path, "lra")
    path = tmp_path / "request.json"
    path.write_text(_encoded_pair(request, "1.0", "1.00"))
    assert main(["validate-lra-input", str(path), "--input-root", str(tmp_path)]) == 0
    assert (
        json.loads(capsys.readouterr().out)["status"] == "validated_exploratory_input"
    )


def test_binary64_api_coordinates_remain_supported(tmp_path: Path) -> None:
    request = request_fixture(tmp_path, "lra")
    request["regional"]["samples"][0]["coordinate"] = 0.1
    request["local"]["samples"][0]["coordinate"] = 0.1
    assert validate_request(request, input_root=tmp_path).payload() == request


def test_batch_keeps_decimal_identity_until_item_refusal(tmp_path: Path) -> None:
    source = tmp_path / "input"
    source.mkdir()
    request = request_fixture(source, "lra")
    parsed = json.loads(
        _encoded_pair(request, "1.0", "1.0000000000000001"), parse_float=DeclaredFloat
    )
    item = LRABatchItem("different-decimals", parsed)
    assert "1.0000000000000001" in item.canonical_request
    with DirectoryAnchor(source) as anchor:
        begin_attempt(
            tmp_path / "attempt",
            (item,),
            "0" * 64,
            LRABatchLimits(),
            source,
            tmp_path / "cache",
            anchor,
        )
    receipt = json.loads(
        (tmp_path / "attempt/receipt.json").read_bytes(), parse_float=DeclaredFloat
    )
    saved = canonical_json(receipt["items"][0]["request"])
    assert hashlib.sha256(saved.encode()).hexdigest() == item.request_sha256
    result = _calculate_item(0, item, source, tmp_path / "cache")
    assert result.item_status == "refused"
    error = result.as_dict()["error"]
    assert isinstance(error, dict)
    assert error["reason_code"] == "inexact_pairing_coordinate"


def test_joint_referenced_base_refuses_collapsed_decimal_pair(tmp_path: Path) -> None:
    _, plan = joint_fixture(tmp_path)
    path = tmp_path / "base.json"
    text = path.read_text()
    needle = '"coordinate":1'
    assert text.count(needle) == 2
    index = text.rfind(needle)
    text = (
        text[:index] + '"coordinate":1.0000000000000001' + text[index + len(needle) :]
    )
    path.write_text(text)
    plan["base_request_ref"]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(LRARefusal, match="Distinct declared decimal"):
        admit(JointLRAPlan.from_dict(plan), tmp_path)


@pytest.mark.parametrize("path", ["direct", "batch"])
@pytest.mark.parametrize(
    "tuple_roles", [("regional",), ("local",), ("regional", "local")]
)
def test_tuple_samples_preserve_distinct_decimal_identity(
    tmp_path: Path, path: str, tuple_roles: tuple[str, ...]
) -> None:
    source = tmp_path / "input"
    source.mkdir()
    request = json.loads(
        _encoded_pair(request_fixture(source, "lra"), "1.0", "1.0000000000000001"),
        parse_float=DeclaredFloat,
    )
    for role in tuple_roles:
        request[role]["samples"] = tuple(request[role]["samples"])
    if path == "direct":
        with pytest.raises(LRARefusal, match="Distinct declared decimal"):
            validate_request(request, input_root=source)
        return
    item = LRABatchItem("tuple-decimals", request)
    assert "1.0000000000000001" in item.canonical_request
    result = _calculate_item(0, item, source, tmp_path / "cache")
    assert result.item_status == "refused"
    error = result.as_dict()["error"]
    assert isinstance(error, dict)
    assert error["reason_code"] == "inexact_pairing_coordinate"


@pytest.mark.parametrize(
    "coordinates", [("1.0000000000000001", "1.0000000000000001"), (0.1, 0.1)]
)
def test_tuple_samples_allow_matching_coordinates(
    tmp_path: Path, coordinates: tuple[object, object]
) -> None:
    request = request_fixture(tmp_path, "lra")
    for role, value in zip(("regional", "local"), coordinates, strict=True):
        sample = request[role]["samples"][0]
        sample["coordinate"] = DeclaredFloat(value) if isinstance(value, str) else value
        request[role]["samples"] = (sample,)
    assert validate_request(request, input_root=tmp_path)
    item = LRABatchItem("tuple-matched", request)
    assert validate_request(item.payload(), input_root=tmp_path)
    if isinstance(coordinates[0], str):
        assert item.canonical_request.count(coordinates[0]) == 2
