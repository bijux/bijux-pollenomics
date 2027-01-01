"""Standard JSON writers reject nonfinite numbers before touching destinations."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.core.files import write_json
from bijux_pollenomics.core.filesystem import OwnedTreeWriter


@pytest.mark.parametrize("number", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("owned", [False, True])
def test_nonfinite_nested_values_leave_existing_document_intact(
    tmp_path: Path, number: float, owned: bool
) -> None:
    target = tmp_path / "receipt.json"
    original = b'{"old":true}'
    if owned:
        with OwnedTreeWriter(tmp_path / "owned", max_bytes=4096, max_files=2) as writer:
            target = writer.root / "receipt.json"
            writer.write_bytes("receipt.json", original)
            with pytest.raises(ValueError, match="Out of range"):
                write_json(target, {"values": [1, {"bad": number}]}, writer=writer)
            assert target.read_bytes() == original
    else:
        target.write_bytes(original)
        with pytest.raises(ValueError, match="Out of range"):
            write_json(target, {"values": [1, {"bad": number}]})
        assert target.read_bytes() == original


@pytest.mark.parametrize("owned", [False, True])
def test_finite_and_explicit_missing_values_are_standard_json(
    tmp_path: Path, owned: bool
) -> None:
    payload = {"site": "Å", "values": [1, -2.5, None], "missing_reason": "not observed"}
    if owned:
        with OwnedTreeWriter(tmp_path / "owned", max_bytes=4096, max_files=2) as writer:
            target = writer.root / "receipt.json"
            write_json(target, payload, writer=writer)
            body = target.read_text(encoding="utf-8")
    else:
        target = tmp_path / "receipt.json"
        write_json(target, payload)
        body = target.read_text(encoding="utf-8")
    assert "Å" in body
    assert json.loads(body, parse_constant=lambda value: pytest.fail(value)) == payload


@pytest.mark.parametrize("owned", [False, True])
def test_invalid_utf8_string_leaves_existing_document_intact(
    tmp_path: Path, owned: bool
) -> None:
    original = b'{"old":true}'
    if owned:
        with OwnedTreeWriter(tmp_path / "owned", max_bytes=4096, max_files=2) as writer:
            target = writer.root / "receipt.json"
            writer.write_bytes("receipt.json", original)
            with pytest.raises(UnicodeEncodeError):
                write_json(target, {"value": "\ud800"}, writer=writer)
            assert target.read_bytes() == original
    else:
        target = tmp_path / "receipt.json"
        target.write_bytes(original)
        with pytest.raises(UnicodeEncodeError):
            write_json(target, {"value": "\ud800"})
        assert target.read_bytes() == original


@pytest.mark.parametrize("owned", [False, True])
@pytest.mark.parametrize("bad_key", [1, True, None, 1.5])
def test_nonstring_nested_object_keys_leave_existing_document_intact(
    tmp_path: Path, owned: bool, bad_key: object
) -> None:
    original = b'{"old":true}'
    payload = {"values": [{"nested": {bad_key: "one", str(bad_key): "two"}}]}
    if owned:
        with OwnedTreeWriter(tmp_path / "owned", max_bytes=4096, max_files=2) as writer:
            target = writer.root / "receipt.json"
            writer.write_bytes("receipt.json", original)
            with pytest.raises(TypeError, match="object keys must be strings"):
                write_json(target, payload, writer=writer)
            assert target.read_bytes() == original
    else:
        target = tmp_path / "receipt.json"
        target.write_bytes(original)
        with pytest.raises(TypeError, match="object keys must be strings"):
            write_json(target, payload)
        assert target.read_bytes() == original


def test_json_cycle_refused_but_shared_values_are_allowed(tmp_path: Path) -> None:
    shared = {"value": 1}
    target = tmp_path / "receipt.json"
    write_json(target, [shared, shared])
    assert json.loads(target.read_text()) == [shared, shared]
    cyclic: list[object] = []
    cyclic.append(cyclic)
    before = target.read_bytes()
    with pytest.raises(ValueError, match="Circular reference"):
        write_json(target, cyclic)
    assert target.read_bytes() == before
