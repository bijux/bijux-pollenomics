"""Validate the optional Nordic sources selected for a full report tree."""

from __future__ import annotations

from pathlib import Path
import re

from ..context.nordic_point_inputs import NordicPointInputs, capture_nordic_point_inputs
from ..map_document.evidence_projection import HistoricalChronologyRequest
from ..map_document.evidence_projection.sead.site_custody import (
    validate_staged_site_copy,
)


def validate_nordic_selection(
    context_root: Path | None,
    output_root: Path,
    points: NordicPointInputs | None,
    neotoma_manifest_sha256: str | None,
    chronology: HistoricalChronologyRequest | None,
) -> None:
    """Check input ownership and prevent report replacement from deleting sources."""
    if points is not None and (
        type(points) is not NordicPointInputs
        or context_root is None
        or Path(context_root).absolute() != points.context_root
    ):
        raise ValueError("Nordic point capture requires its bound context")
    if neotoma_manifest_sha256 is not None and (
        type(points) is not NordicPointInputs
        or not isinstance(neotoma_manifest_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", neotoma_manifest_sha256) is None
    ):
        raise ValueError("Neotoma binding requires captured points and a manifest pin")
    if chronology is not None and (
        type(chronology) is not HistoricalChronologyRequest or context_root is None
    ):
        raise ValueError(
            "SEAD historical chronology requires context and an exact request"
        )
    if points is None and chronology is None:
        return
    assert context_root is not None
    roots = [Path(context_root)]
    if chronology is not None:
        roots.append(chronology.country_authority_root)
    output = Path(output_root).resolve()
    for root in roots:
        source = root.resolve()
        if (
            output == source
            or output.is_relative_to(source)
            or source.is_relative_to(output)
        ):
            raise ValueError("Nordic report output overlaps a selected source")


def verify_nordic_selection(
    context_root: Path | None,
    points: NordicPointInputs | None,
    chronology: HistoricalChronologyRequest | None,
    neotoma_manifest_sha256: str | None,
) -> None:
    """Revalidate selected sources; sequential checks do not form an atomic snapshot."""
    if points is not None:
        assert context_root is not None
        current = capture_nordic_point_inputs(context_root, points.expected_sha256)
        if (
            current.buffers != points.buffers
            or current.temporal_evidence_present != points.temporal_evidence_present
        ):
            raise ValueError("Nordic point source changed")
    if neotoma_manifest_sha256 is not None:
        assert context_root is not None
        from ..map_document.evidence_projection.neotoma_site_binding import (
            read_bound_neotoma_manifest,
        )

        read_bound_neotoma_manifest(
            (Path(context_root) / "neotoma/relational").absolute(),
            neotoma_manifest_sha256,
        )
    if chronology is not None:
        assert context_root is not None
        from bijux_pollenomics.collection.sources.sead.evidence.chronology_overlay import (
            build_historical_chronology_overlay,
        )

        build_historical_chronology_overlay(
            context_root,
            chronology.country_authority_root,
            lineage_sha256=chronology.lineage_sha256,
            allow_marked_relative_source=chronology.allow_marked_relative_source,
            allow_source_bound_relative=chronology.allow_source_bound_relative,
        )
        validate_staged_site_copy(
            context_root,
            Path(context_root) / "sead/normalized",
            chronology.lineage_sha256,
        )
