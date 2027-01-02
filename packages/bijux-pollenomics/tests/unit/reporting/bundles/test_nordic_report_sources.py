"""Full report selection preserves the owner-bound Nordic map inputs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.reporting import service
from bijux_pollenomics.reporting.context.nordic_point_inputs import (
    _POINTS,
    capture_nordic_point_inputs,
)
from bijux_pollenomics.reporting.map_document.evidence_projection import (
    HistoricalChronologyRequest,
)
from bijux_pollenomics.reporting.models import MultiCountryMapReport


class ReachedBoundary(Exception):
    pass


def capture(root: Path):
    body = b'{"type":"FeatureCollection","features":[]}'
    pins = {}
    for role, contract in _POINTS.items():
        path = contract.path_under(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        pins[role] = hashlib.sha256(body).hexdigest()
    return capture_nordic_point_inputs(root, pins)


def chronology_request(root: Path, authority: Path) -> HistoricalChronologyRequest:
    site = _POINTS["sead-sites"].path_under(root)
    lineage = json.dumps(
        {
            "normalized_surface_sha256": {
                "normalized/nordic_environmental_sites.geojson": hashlib.sha256(
                    site.read_bytes()
                ).hexdigest()
            }
        }
    ).encode()
    (site.parent / "source_lineage.json").write_bytes(lineage)
    authority.mkdir()
    return HistoricalChronologyRequest(
        authority.absolute(), hashlib.sha256(lineage).hexdigest()
    )


def test_selected_inputs_reach_world_and_regional_maps(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "data"
    held = capture(root)
    request = chronology_request(root, tmp_path / "authority")
    from bijux_pollenomics.collection.sources.sead.evidence import chronology_overlay
    from tests.unit.reporting.map_document.evidence_projection.test_neotoma_site_binding import (
        fixture,
    )

    _, pin, _ = fixture(root / "neotoma")
    monkeypatch.setattr(
        chronology_overlay,
        "build_historical_chronology_overlay",
        lambda *args, **kwargs: {},
    )
    calls: list[tuple[Any, Any, Any]] = []

    def map_report(**kwargs: Any) -> MultiCountryMapReport:
        scope = kwargs["geography_scope"]
        calls.append(
            (
                kwargs.get("nordic_point_inputs"),
                kwargs.get("neotoma_manifest_sha256"),
                kwargs.get("historical_chronology"),
            )
        )
        if len(calls) == 2:
            raise ReachedBoundary()
        return MultiCountryMapReport(
            title=kwargs["title"],
            slug=kwargs["slug"],
            version="v66",
            generated_on="2026-01-01",
            countries=scope.countries,
            country_sample_counts=dict.fromkeys(scope.countries, 0),
            total_unique_samples=0,
            output_dir=kwargs["published_output_dir"],
            scope_key=scope.key,
            scope_label=scope.label,
            scope_kind=scope.kind,
            parent_scope_key=scope.parent_key,
        )

    monkeypatch.setattr(service, "generate_multi_country_map", map_report)
    with pytest.raises(ReachedBoundary):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Denmark", "Sweden"),
            tmp_path / "report",
            context_root=root,
            nordic_point_inputs=held,
            neotoma_manifest_sha256=pin,
            historical_chronology=request,
        )
    assert calls == [(held, pin, request)] * 2


def test_missing_capture_or_wrong_context_refuses_before_output(tmp_path: Path) -> None:
    root = tmp_path / "data"
    held = capture(root)
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep"
    sentinel.write_bytes(b"keep")
    with pytest.raises(ValueError, match="bound context"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=tmp_path / "other",
            nordic_point_inputs=held,
        )
    with pytest.raises(ValueError, match="captured points"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            neotoma_manifest_sha256="1" * 64,
        )
    assert sentinel.read_bytes() == b"keep"


def test_point_or_lineage_drift_refuses_before_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "data"
    held = capture(root)
    request = chronology_request(root, tmp_path / "authority")
    (_POINTS["neotoma-pollen"].path_under(root)).write_bytes(b"changed")
    with pytest.raises(ValueError, match="digest differs"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            tmp_path / "report",
            context_root=root,
            nordic_point_inputs=held,
            historical_chronology=request,
        )
    assert not (tmp_path / "report").exists()


def test_output_cannot_replace_selected_authority(tmp_path: Path) -> None:
    root = tmp_path / "data"
    capture(root)
    authority = tmp_path / "authority"
    request = chronology_request(root, authority)
    with pytest.raises(ValueError, match="overlaps"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            authority,
            context_root=root,
            historical_chronology=request,
        )
    assert authority.exists()


def test_change_during_publication_preserves_existing_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "data"
    held = capture(root)
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep"
    sentinel.write_bytes(b"keep")

    def publish(_staging: Path, **_kwargs: Any) -> object:
        _POINTS["neotoma-pollen"].path_under(root).write_bytes(b"changed")
        return object()

    monkeypatch.setattr(service, "publish_published_reports_tree", publish)
    with pytest.raises(ValueError, match="digest differs"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            nordic_point_inputs=held,
        )
    assert sentinel.read_bytes() == b"keep"


def test_changed_relational_member_refuses_report_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.unit.reporting.map_document.evidence_projection.test_neotoma_site_binding import (
        fixture,
    )

    root = tmp_path / "data"
    held = capture(root)
    relational, pin, _ = fixture(root / "neotoma")
    member = next((relational / "surfaces").rglob("*.json"))
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep"
    sentinel.write_bytes(b"keep")

    def publish(_staging: Path, **_kwargs: Any) -> object:
        member.write_bytes(member.read_bytes() + b" ")
        return object()

    monkeypatch.setattr(service, "publish_published_reports_tree", publish)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            nordic_point_inputs=held,
            neotoma_manifest_sha256=pin,
        )
    assert sentinel.read_bytes() == b"keep"


def test_changed_authority_refuses_report_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.sead.evidence import chronology_overlay

    root = tmp_path / "data"
    held = capture(root)
    request = chronology_request(root, tmp_path / "authority")
    marker = request.country_authority_root / "authority"
    marker.write_bytes(b"selected")
    output = tmp_path / "report"
    output.mkdir()
    sentinel = output / "keep"
    sentinel.write_bytes(b"keep")

    def owner(data: Path, authority: Path, **kwargs: Any) -> dict[str, Any]:
        assert data == root and authority == request.country_authority_root
        assert kwargs["lineage_sha256"] == request.lineage_sha256
        if marker.read_bytes() != b"selected":
            raise ValueError("historical authority changed")
        return {}

    def publish(_staging: Path, **_kwargs: Any) -> object:
        marker.write_bytes(b"changed")
        return object()

    monkeypatch.setattr(
        chronology_overlay, "build_historical_chronology_overlay", owner
    )
    monkeypatch.setattr(service, "publish_published_reports_tree", publish)
    with pytest.raises(ValueError, match="historical authority changed"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            nordic_point_inputs=held,
            historical_chronology=request,
        )
    assert sentinel.read_bytes() == b"keep"
