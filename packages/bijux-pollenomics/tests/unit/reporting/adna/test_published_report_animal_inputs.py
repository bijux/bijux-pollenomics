"""Held animal inputs reach every published map without changing defaults."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics.adna.governance.atlas_candidates.point_inputs import (
    AnimalPointInputs,
    capture_animal_point_inputs,
)
from bijux_pollenomics.adna.species.definitions import build_species_support_matrix
from bijux_pollenomics.reporting import service
from bijux_pollenomics.reporting.adna.sample_chronology_context.captured_inputs import (
    AnimalChronologyInputs,
    capture_animal_chronology_inputs,
)
from bijux_pollenomics.reporting.bundles.report_partitions.planning import (
    build_report_partition_plan,
)
from bijux_pollenomics.reporting.models import MultiCountryMapReport


class _ReachedBoundary(Exception):
    pass


def _captures(root: Path) -> tuple[AnimalPointInputs, AnimalChronologyInputs]:
    (root / "adna/species").mkdir(parents=True)
    pins = {
        species.slug: None
        for species in build_species_support_matrix()
        if species.latin_name != "Homo sapiens"
    }
    return (
        capture_animal_point_inputs(root, pins),
        capture_animal_chronology_inputs(root, None),
    )


def test_top_level_forwards_one_capture_to_every_map_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "context"
    points, chronology = _captures(root)
    countries = ("Denmark", "Finland", "Norway", "Sweden")
    plan = build_report_partition_plan(
        countries, title="Map", slug="atlas", slugify_fn=service.slugify
    ).geography
    expected = {scope.key for scope in (plan.world_scope, *plan.regional_scopes)}
    observed = {}

    def map_report(**kwargs: Any) -> MultiCountryMapReport:
        scope = kwargs["geography_scope"]
        observed[scope.key] = (
            kwargs.get("animal_point_inputs"),
            kwargs.get("animal_chronology_inputs"),
        )
        if len(observed) == len(expected):
            raise _ReachedBoundary()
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
    with pytest.raises(_ReachedBoundary):
        service.generate_published_reports(
            tmp_path / "v66",
            countries,
            tmp_path / "output",
            title="Map",
            slug="atlas",
            context_root=root,
            animal_point_inputs=points,
            animal_chronology_inputs=chronology,
        )
    assert set(observed) == expected
    assert all(p is points and c is chronology for p, c in observed.values())


def test_default_route_does_not_add_capture_options(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def map_report(**kwargs: Any) -> MultiCountryMapReport:
        assert "animal_point_inputs" not in kwargs
        assert "animal_chronology_inputs" not in kwargs
        raise _ReachedBoundary()

    monkeypatch.setattr(service, "generate_multi_country_map", map_report)
    with pytest.raises(_ReachedBoundary):
        service.generate_published_reports(
            tmp_path / "v66", ("Sweden",), tmp_path / "output"
        )


@pytest.mark.parametrize("kind", ("point", "chronology"))
def test_wrong_context_refused_before_touching_existing_reports(
    tmp_path: Path, kind: str
) -> None:
    points, chronology = _captures(tmp_path / "captured")
    output = tmp_path / "output"
    output.mkdir()
    sentinel = output / "existing"
    sentinel.write_bytes(b"preserved")
    options = (
        {"animal_point_inputs": points}
        if kind == "point"
        else {"animal_chronology_inputs": chronology}
    )
    with pytest.raises(ValueError, match="requires its bound context"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=tmp_path / "other",
            **options,
        )
    assert list(output.iterdir()) == [sentinel]
    assert sentinel.read_bytes() == b"preserved"


@pytest.mark.parametrize("output_kind", ("same", "child", "ancestor", "alias"))
def test_report_destination_cannot_overlap_held_context(
    tmp_path: Path, output_kind: str
) -> None:
    root = tmp_path / "context"
    points, chronology = _captures(root)
    marker = root / "existing"
    marker.write_bytes(b"preserved")
    alias = tmp_path / "context-alias"
    alias.symlink_to(root, target_is_directory=True)
    output = {
        "same": root,
        "child": root / "reports",
        "ancestor": tmp_path,
        "alias": alias / "reports",
    }[output_kind]
    with pytest.raises(ValueError, match="output overlaps"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            animal_point_inputs=points,
            animal_chronology_inputs=chronology,
        )
    assert marker.read_bytes() == b"preserved"


def test_top_level_reaches_real_map_with_held_input_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.bundles import atlas_bundle

    root = tmp_path / "context"
    points, chronology = _captures(root)
    monkeypatch.setattr(
        service, "build_homo_sapiens_runtime_manifest_for_version_dir", lambda _: None
    )
    monkeypatch.setattr(
        service,
        "load_multi_country_map_inputs",
        lambda **_: SimpleNamespace(
            country_sample_counts={"Sweden": 0}, all_samples=()
        ),
    )
    monkeypatch.setattr(service, "build_context_layers", lambda **_: ([], [], []))
    monkeypatch.setattr(atlas_bundle, "build_sweden_lake_atlas_layers", lambda **_: [])
    actual_map = service.generate_multi_country_map
    observed = []

    def generate(**kwargs: Any) -> MultiCountryMapReport:
        actual_map(**kwargs)
        contracts = list(
            Path(kwargs["output_dir"]).glob("*map_publication_contract.json")
        )
        assert len(contracts) == 1
        observed.append(json.loads(contracts[0].read_text(encoding="utf-8")))
        raise _ReachedBoundary()

    monkeypatch.setattr(service, "generate_multi_country_map", generate)
    with pytest.raises(_ReachedBoundary):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            tmp_path / "output",
            context_root=root,
            animal_point_inputs=points,
            animal_chronology_inputs=chronology,
        )
    assert observed[0]["animal_selected_point_inputs"] == points.identity()
    assert observed[0]["animal_chronology_inputs"] == chronology.identity()


def test_changed_live_chronology_is_refused_before_report_replacement(
    tmp_path: Path,
) -> None:
    root = tmp_path / "context"
    points, chronology = _captures(root)
    registry = root / "adna/governance/source_library/project_registry.json"
    registry.parent.mkdir(parents=True)
    registry.write_bytes(b"registry appeared after the held absence")
    output = tmp_path / "output"
    output.mkdir()
    marker = output / "existing"
    marker.write_bytes(b"preserved")
    with pytest.raises(ValueError, match="registry presence differs"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            animal_point_inputs=points,
            animal_chronology_inputs=chronology,
        )
    assert list(output.iterdir()) == [marker]
    assert marker.read_bytes() == b"preserved"


def test_chronology_change_during_report_tree_preserves_prior_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.bundles import published_reports

    root = tmp_path / "context"
    points, chronology = _captures(root)
    output = tmp_path / "output"
    output.mkdir()
    marker = output / "existing"
    marker.write_bytes(b"preserved")
    registry = root / "adna/governance/source_library/project_registry.json"

    def map_report(**kwargs: Any) -> MultiCountryMapReport:
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_bytes(b"changed during report generation")
        scope = kwargs["geography_scope"]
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

    def foundation(stage: Path, **_: Any) -> dict[str, object]:
        (stage / "animal_publication_release_gate.json").write_text(
            '{"overall_ok": true}'
        )
        return {}

    def sustainability(stage: Path, **_: Any) -> None:
        (stage / "repository_claim_audit.json").write_text('{"overall_ok": true}')

    monkeypatch.setattr(service, "generate_multi_country_map", map_report)
    monkeypatch.setattr(service, "generate_country_report", lambda **_: object())
    monkeypatch.setattr(service, "build_published_reports_summary", lambda *_, **__: {})
    monkeypatch.setattr(
        published_reports,
        "publish_public_animal_reporting_outputs",
        lambda *_, **__: {},
    )
    monkeypatch.setattr(
        published_reports, "publish_animal_foundation_outputs", foundation
    )
    monkeypatch.setattr(
        published_reports, "build_public_animal_output_audit", lambda *_, **__: {}
    )
    monkeypatch.setattr(
        published_reports, "render_public_animal_output_audit_markdown", lambda _: ""
    )
    monkeypatch.setattr(
        published_reports, "_write_geography_packets", lambda *_, **__: None
    )
    monkeypatch.setattr(
        published_reports, "publish_repository_truth_outputs", lambda *_, **__: {}
    )
    monkeypatch.setattr(published_reports, "publish_report_portal", lambda *_, **__: {})
    monkeypatch.setattr(
        published_reports,
        "publish_repository_output_sustainability_review",
        sustainability,
    )
    with pytest.raises(ValueError, match="registry presence differs"):
        service.generate_published_reports(
            tmp_path / "v66",
            ("Sweden",),
            output,
            context_root=root,
            animal_point_inputs=points,
            animal_chronology_inputs=chronology,
        )
    assert list(output.iterdir()) == [marker]
    assert marker.read_bytes() == b"preserved"
