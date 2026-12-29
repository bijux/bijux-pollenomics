"""Keep the Sweden merge extension confined to detached old payload source."""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.country_reports.sweden.metadata import (
    validate_recorded_source_contracts,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.presentation_source_roles import (
    PAYLOAD,
)

OLD = b"""from __future__ import annotations

def build_map_document_payload(native_lra=None, static_assets=None, asset_base_path="own", escape_html_fn=str):
    return {
        "own": 7,
        "__NATIVE_LRA_CONTROLLER__": NATIVE_LRA_CONTROLLER
        if native_lra is not None
        else "",
    }
"""
NEW = b"""from __future__ import annotations

def build_map_document_payload(native_lra=None, static_assets=None, asset_base_path="own", escape_html_fn=str):
    return {
        "own": 7,
        "__NATIVE_LRA_SCRIPT_TAG__": (
            f'<script src="{escape_html_fn(asset_base_path)}/native-lra.js"></script>'
            if native_lra is not None and static_assets is not None
            else ""
        ),
        "__NATIVE_LRA_CONTROLLER__": NATIVE_LRA_CONTROLLER
        if native_lra is not None and static_assets is None
        else "",
    }
"""


def _world(root: Path) -> tuple[list[dict[str, Any]], Any]:
    rows: list[dict[str, Any]] = []
    members: dict[str, dict[str, Any]] = {}
    bodies: dict[str, bytes] = {}
    resolved: list[tuple[str, str]] = []
    for index in range(51):
        name = PAYLOAD if index == 0 else f"packages/own/contract_{index}.py"
        body = OLD if index == 0 else f"VALUE = {index}\n".encode()
        digest = hashlib.sha256(body).hexdigest()
        logical = "members/" + digest
        identity = {"sha256": digest, "bytes": len(body)}
        rows.append({"path": name, **identity})
        members[logical] = identity
        resolved.append((logical, name))
        bodies[logical] = body
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(NEW if index == 0 else body)
    resolver = SimpleNamespace(
        repository=root,
        descriptor=SimpleNamespace(
            members=members, groups=[{"resolved_paths": resolved}]
        ),
        detached=frozenset(members),
        read_source=bodies.__getitem__,
        fresh=lambda: None,
        owned_bodies=bodies,
    )
    return rows, resolver


def test_only_named_detached_payload_extension_is_reported(tmp_path: Path) -> None:
    rows, resolver = _world(tmp_path)
    facts = validate_recorded_source_contracts(
        tmp_path, rows, cast(SourceCapsule, resolver)
    )
    assert facts["original_source_contracts_authenticated"] == 51
    assert facts["current_default_exact_sources"] == 50
    assert facts["finite_atlas_asset_extension_sources"] == [PAYLOAD]
    assert facts["historical_renderer_sources"] == []
    assert facts["current_browser_or_native_equivalence_claimed"] is False


@pytest.mark.parametrize(
    "damage", ["attached", "old_bytes", "wrong_binding", "math", "guard", "unknown"]
)
def test_extension_never_waives_original_custody_or_other_math(
    tmp_path: Path, damage: str
) -> None:
    rows, resolver = _world(tmp_path)
    baseline = validate_recorded_source_contracts(
        tmp_path, rows, cast(SourceCapsule, resolver)
    )
    assert baseline["finite_atlas_asset_extension_sources"] == [PAYLOAD]
    assert baseline["current_default_exact_sources"] == 50
    logical = "members/" + rows[0]["sha256"]
    target = tmp_path / PAYLOAD
    if damage == "attached":
        resolver.detached = frozenset()
    elif damage == "old_bytes":
        resolver.owned_bodies[logical] = b"OTHER_SOURCE = 1\n"
    elif damage == "wrong_binding":
        resolver.descriptor.groups[0]["resolved_paths"][0] = (
            logical,
            "packages/other.py",
        )
    elif damage == "math":
        target.write_bytes(NEW.replace(b'"own": 7', b'"own": 9'))
    elif damage == "guard":
        target.write_bytes(
            NEW.replace(b"and static_assets is None", b"or static_assets is None")
        )
    else:
        (tmp_path / rows[1]["path"]).write_bytes(b"VALUE = 9\n")
    with pytest.raises((ValueError, OSError)):
        validate_recorded_source_contracts(
            tmp_path, rows, cast(SourceCapsule, resolver)
        )


def test_historical_sead_reader_requires_exact_detached_custody(tmp_path: Path) -> None:
    """Admit only the historical reader keyword under the named source member."""
    rows, resolver = _world(tmp_path)
    name = (
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/"
        "materialization/sead/reading.py"
    )
    source_root = Path(__file__).resolve().parents[8]
    current = (source_root / name).read_bytes()
    old = current.replace(
        b"        raw, expected_identity=expected_identity, historical_calendar_replay=True\n",
        b"        raw, expected_identity=expected_identity\n",
    )
    digest = hashlib.sha256(old).hexdigest()
    assert digest == "a123991c4e4486a0a30f1de713ea4830152dcca659f91ae1424a8c3f38c68b3d"
    former = "members/" + rows[0]["sha256"]
    resolver.descriptor.members.pop(former)
    resolver.owned_bodies.pop(former)
    logical = "members/" + digest
    identity = {"sha256": digest, "bytes": len(old)}
    rows[0] = {"path": name, **identity}
    resolver.descriptor.members[logical] = identity
    resolver.owned_bodies[logical] = old
    resolver.descriptor.groups[0]["resolved_paths"][0] = (logical, name)
    resolver.detached = frozenset(resolver.descriptor.members)
    target = tmp_path / name
    target.parent.mkdir(parents=True)
    target.write_bytes(current)
    facts = validate_recorded_source_contracts(
        tmp_path, rows, cast(SourceCapsule, resolver)
    )
    assert facts["historical_sead_calendar_reader_sources"] == [name]
    assert facts["current_browser_or_native_equivalence_claimed"] is False
    target.write_bytes(current + b"\n")
    with pytest.raises(ValueError):
        validate_recorded_source_contracts(
            tmp_path, rows, cast(SourceCapsule, resolver)
        )
    target.write_bytes(current)
    resolver.detached = frozenset()
    with pytest.raises(ValueError):
        validate_recorded_source_contracts(
            tmp_path, rows, cast(SourceCapsule, resolver)
        )
