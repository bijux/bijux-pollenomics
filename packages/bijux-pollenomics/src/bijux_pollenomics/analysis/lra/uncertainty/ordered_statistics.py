"""Read ordered-ring finite-law child values with their admitted geometry."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
from math import isfinite
from pathlib import Path
from typing import Any

from .statistics import (
    ChildStructureError,
    MissingChildCover,
    NonfiniteChildCover,
    SourceSupportLoss,
    finite_source_value,
)


def _cover_value(token: str, *, percent: bool = False) -> float:
    """Keep finite values outside binary64 distinct from nonfinite tokens."""
    if token == "":
        raise MissingChildCover("Child cover value is missing")
    if len(token) > 256:
        raise ChildStructureError("Child numeric token exceeds support limit")
    try:
        source = Decimal(token)
    except InvalidOperation as error:
        raise ChildStructureError("Invalid source numeric support") from error
    if not source.is_finite():
        raise NonfiniteChildCover("Nonfinite source numeric support")
    try:
        converted = float(source)
    except OverflowError as error:
        raise SourceSupportLoss("Finite source support exceeds binary64") from error
    if not isfinite(converted):
        raise SourceSupportLoss("Finite source support exceeds binary64")
    return finite_source_value(token, percent=percent)


def _table(path: Path, header: list[str]) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != header or len(set(header)) != len(header):
                raise ChildStructureError(f"Child table columns differ: {path.name}")
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as error:
        raise ChildStructureError(f"Child table is unavailable: {path.name}") from error
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ChildStructureError(f"Child table row width differs: {path.name}")
    return rows


def child_values(
    directory: Path, request: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[float]]:
    """Retain ordered IDs and geometry without identifying rings by mean radius."""
    try:
        love = request["configuration"]["love"]
        if love.get("ring_identity_profile") != "ordered-ring-id-v1":
            raise ChildStructureError("Ordered ring profile is required")
        taxa = request["taxa"]
        rings = request["rings"]
        maximum = love["max_ring"]
        if (
            not isinstance(taxa, list)
            or not taxa
            or any(not isinstance(taxon, str) or not taxon for taxon in taxa)
            or len(set(taxa)) != len(taxa)
            or not isinstance(rings, list)
            or type(maximum) is not int
            or not 0 < maximum <= len(rings)
        ):
            raise ChildStructureError("Ordered child request axes are invalid")
    except (KeyError, TypeError, AttributeError) as error:
        raise ChildStructureError("Ordered child request axes are missing") from error
    root = directory / "numerical"
    regional = _table(
        root / "regional_reveals/reconstruction.csv",
        [
            "Distance.weighting",
            "Basin.type",
            "coordinate",
            *[
                taxon + "." + stat
                for stat in ("mean", "median", "q90", "q10", "sd")
                for taxon in taxa
            ],
        ],
    )
    if len(regional) != 1:
        raise ChildStructureError("Expected one regional output row")
    local_root = root / "local_love"
    geometry = _table(
        local_root / "aux_ring_geometry.csv",
        ["ring_id", "inner_m", "outer_m", "mean_m", "within_max_ring"],
    )
    cover = _table(local_root / "cover_mean.csv", ["ring_id", *taxa])
    all_ids = [f"ring_{index + 1}" for index in range(len(rings))]
    selected_ids = all_ids[:maximum]
    if [row["ring_id"] for row in geometry] != all_ids or [
        row["ring_id"] for row in cover
    ] != selected_ids:
        raise ChildStructureError("Child ordered ring IDs differ from request")
    for index, (row, ring) in enumerate(zip(geometry, rings, strict=True)):
        try:
            coordinates = [
                finite_source_value(row[field])
                for field in ("inner_m", "outer_m", "mean_m")
            ]
            expected = [ring[field] for field in ("inner_m", "outer_m", "mean_m")]
        except (KeyError, TypeError, ValueError) as error:
            raise ChildStructureError("Child ring geometry is malformed") from error
        if coordinates != expected or row["within_max_ring"] != str(index < maximum):
            raise ChildStructureError("Child ring geometry differs from request")
    coordinates_out: list[dict[str, Any]] = []
    values: list[float] = []
    for taxon in taxa:
        coordinates_out.append(
            {
                "role": "regional",
                "taxon": taxon,
                "ring_mean_m": None,
                "unit": "fraction",
                "source_unit": "percent",
                "conversion": "divide_by_100",
            }
        )
        values.append(_cover_value(regional[0][taxon + ".mean"], percent=True))
    for index, item in enumerate(cover):
        ring = rings[index]
        for taxon in taxa:
            coordinates_out.append(
                {
                    "role": "local",
                    "taxon": taxon,
                    "ring_id": selected_ids[index],
                    "ring_inner_m": ring["inner_m"],
                    "ring_outer_m": ring["outer_m"],
                    "ring_mean_m": ring["mean_m"],
                    "unit": "fraction",
                    "source_unit": "fraction",
                    "conversion": "identity",
                }
            )
            values.append(_cover_value(item[taxon]))
    if not values:
        raise ChildStructureError("Child output has no cover values")
    return coordinates_out, values
