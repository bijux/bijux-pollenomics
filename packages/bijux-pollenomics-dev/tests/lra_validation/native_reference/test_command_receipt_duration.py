"""Native receipt readers reject nonnumeric command durations."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.native_reference import (
    count_domain_capture,
    finite_covariance_capture,
)
from bijux_pollenomics_dev.lra_validation.native_reference.command_receipt import (
    valid_command_duration,
)

REPOSITORY = Path(__file__).resolve().parents[5]
MISSING = object()


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        (True, False),
        (False, False),
        (-1, False),
        (-0.5, False),
        (float("nan"), False),
        (float("inf"), False),
        (-float("inf"), False),
        (None, False),
        ("0", False),
        (0, True),
        (0.0, True),
        (1, True),
        (1.5, True),
        (10**1000, True),
    ],
)
def test_duration_domain(value: object, valid: bool) -> None:
    assert valid_command_duration(value) is valid


@pytest.mark.parametrize("reader", ["count", "finite"])
@pytest.mark.parametrize(
    ("field", "value", "valid"),
    [
        ("duration_seconds", True, False),
        ("duration_seconds", False, False),
        ("duration_seconds", -1, False),
        ("duration_seconds", -0.5, False),
        ("duration_seconds", float("nan"), False),
        ("duration_seconds", float("inf"), False),
        ("duration_seconds", -float("inf"), False),
        ("duration_seconds", MISSING, False),
        ("duration_seconds", "0", False),
        ("duration_seconds", 0, True),
        ("duration_seconds", 0.0, True),
        ("duration_seconds", 1, True),
        ("duration_seconds", 1.5, True),
        ("duration_seconds", 10**1000, True),
        ("name", "different-command", False),
        ("exit_code", 1, False),
        ("exit_code", True, False),
        ("timed_out", True, False),
    ],
)
def test_complete_native_reader_checks_each_command_receipt(
    monkeypatch: pytest.MonkeyPatch,
    reader: str,
    field: str,
    value: object,
    valid: bool,
) -> None:
    """Exercise receipt checks without treating source-custody refusal as acceptance."""
    module = count_domain_capture if reader == "count" else finite_covariance_capture
    execute = (
        count_domain_capture.validated_count_domain_capture
        if reader == "count"
        else finite_covariance_capture.validated_finite_covariance_capture
    )
    seen = False

    def controlled_loads(payload: Any, *args: Any, **kwargs: Any) -> Any:
        nonlocal seen
        result = json.loads(payload, *args, **kwargs)
        if (
            isinstance(result, dict)
            and result.get("schema_version") == "native-r-oracle-execution.1"
        ):
            assert not seen
            seen = True
            command = result["commands"][-1]
            if value is MISSING:
                del command[field]
            else:
                command[field] = value
        return result

    monkeypatch.setattr(
        module, "json", SimpleNamespace(loads=controlled_loads, dumps=json.dumps)
    )
    if valid:
        try:
            execute(REPOSITORY)
        except ValueError as error:
            # A valid receipt can reach a separate current-source custody refusal.
            # The authenticated historical full-reader replay is qualified separately.
            boundary = (
                "Current protected source differs from count-domain capture"
                if reader == "count"
                else "Current protected source differs from finite covariance capture"
            )
            assert str(error) == boundary
    else:
        with pytest.raises(ValueError, match="Actual native command receipt differs"):
            execute(REPOSITORY)
    assert seen
