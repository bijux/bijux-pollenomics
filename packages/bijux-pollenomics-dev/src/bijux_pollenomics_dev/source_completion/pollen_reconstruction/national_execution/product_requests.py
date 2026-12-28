"""Declare product/scenario keys independently of eligibility and executed outputs."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from hashlib import sha256
from typing import Any

from bijux_pollenomics.analysis.lra.completeness.requests import RunKey
from bijux_pollenomics.collection.sources.landclim.published_inventory.reading import (
    _EXPECTED_WINDOWS,
)

from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .planning import RegisteredFrame
from .receiver_geometry import (
    GeometryAssessment,
    ReceiverOwner,
    assess_receiver_geometry,
)
from .receiver_inventory import ReceiverInventory
from .scenarios import METHODS, QUANTITIES
from .source_preparation import PreparedObservations


def _entity_id(owner: ReceiverOwner) -> str:
    return (
        f"neotoma:site:{owner.site_id}/collection-unit:{owner.collection_unit_id}"
        f"/dataset:{owner.dataset_id}"
    )


def receiver_preflight(
    frame: RegisteredFrame, inventory: ReceiverInventory | None = None
) -> dict[str, tuple[GeometryAssessment, ...]]:
    """Assess receiver evidence for protected national requests before scheduling.

    The national register presently carries no approved sample-age supports.
    Source-point window labels cannot supply them. This stage cannot construct a
    regional fit, a local fit or a donor from the retained static alternatives.
    """
    entities = (_entity_id(ReceiverOwner(*owner)) for owner in frame.datasets)
    return _receiver_assessments(entities, inventory)


def _receiver_assessments(
    entities: Iterable[str], inventory: ReceiverInventory | None
) -> dict[str, tuple[GeometryAssessment, ...]]:
    candidates = {} if inventory is None else inventory.candidates()
    known = {
        _entity_id(owner): assess_receiver_geometry(owner, None, alternatives)
        for owner, alternatives in candidates.items()
    }
    missing = (GeometryAssessment("no_geometry_evidence", ()),)
    return {entity: known.get(entity, missing) for entity in entities}


def receiver_preflight_document(
    entities: Iterable[str], inventory: ReceiverInventory | None
) -> dict[str, Any]:
    """Project authenticated candidate links onto the declared native request owners."""
    geometry = _receiver_assessments(sorted(set(entities)), inventory)
    return {
        "source_protocol_sha256": None
        if inventory is None
        else inventory.protocol_sha256,
        "dataset_assessments": {
            entity: [
                {"status": item.status, "evidence_ids": list(item.evidence_ids)}
                for item in values
            ]
            for entity, values in geometry.items()
        },
        "scope": "retained static candidates only; no historically qualified fit radius or donor",
    }


def _depth_key(snapshot: str, site: int, digest: str) -> RunKey:
    return RunKey(
        snapshot,
        "declared_swedish_register",
        "site",
        f"neotoma:site:{site}",
        digest,
        "chronology_not_used",
        "unbinned_native_depth",
        "literal_source_channels",
        "native_depth_observations",
        "separate_native_dataset_panels",
    )


def _scenario_key(
    snapshot: str,
    site: int,
    unit: int,
    dataset: int,
    model: int | None,
    digest: str,
    window: str,
    quantity: str,
    method: str,
    occurrence: str | None = None,
) -> RunKey:
    return RunKey(
        snapshot,
        "declared_swedish_register",
        "native_dataset_profile",
        _entity_id(ReceiverOwner(site, unit, dataset)),
        digest,
        f"source_header_occurrence:{unit}:{occurrence}"
        if occurrence is not None
        else f"neotoma:chronology:{unit}:{model}"
        if model is not None
        else "source_chronology_unavailable",
        window,
        f"requested_{quantity}",
        method,
        "unidentified_source_header_occurrence"
        if occurrence is not None
        else "unselected_source_model_alternative",
    )


def depth_requests(frame: RegisteredFrame) -> tuple[RunKey, ...]:
    """The supported depth product has no invented time-window assignment."""
    return tuple(
        _depth_key(frame.source_snapshot, site, frame.owner_digest(site))
        for site, _country in frame.sites
    )


def scenario_requests(
    frame: RegisteredFrame, scenarios: Mapping[str, Any]
) -> tuple[RunKey, ...]:
    """Plan declared source alternatives, including empty or unadmitted windows."""
    owners = set(frame.datasets)
    digests = {site: frame.owner_digest(site) for site, _country in frame.sites}
    keys = []
    for row in scenarios["profile_windows"]:
        site, unit, dataset = (
            row[key] for key in ("site_id", "collection_unit_id", "dataset_id")
        )
        if (
            any(type(value) is not int for value in (site, unit, dataset))
            or (site, unit, dataset) not in owners
        ):
            raise ValueError("Product scenario has a foreign native owner")
        model = row["native_chronology_id"]
        if model is not None and (type(model) is not int or model < 1):
            raise ValueError("Product scenario has an invalid native model")
        for quantity in QUANTITIES:
            for method in METHODS:
                keys.append(
                    _scenario_key(
                        frame.source_snapshot,
                        site,
                        unit,
                        dataset,
                        model,
                        digests[site],
                        row["window"],
                        quantity,
                        method,
                        row.get("source_header_occurrence_id"),
                    )
                )
    if len(keys) != len(set(keys)):
        raise ValueError("Product scenario request is repeated")
    return tuple(keys)


def native_product_reference(prepared: PreparedObservations) -> tuple[RunKey, ...]:
    """Read native owner/header/claim records, never planner or returned key lists.

    This is independent of the request planner's selection and traversal, not
    an independent scientific investigation or national archive census. The
    captured chronology projection has already passed its source-use boundary.
    """
    native = prepared.native
    source = decode_neotoma_source(prepared.chronology_bytes)
    rosters = source.get("model_rosters", {})
    model_ids: dict[int, set[int]] = {
        dataset: set() for _site, _unit, dataset in native.datasets
    }
    by_name = {f"neotoma:dataset:{identity}": identity for identity in model_ids}
    unidentified: dict[int, list[str]] = {identity: [] for identity in model_ids}
    for _site, _unit, dataset in native.datasets:
        item = rosters.get(f"neotoma:dataset:{dataset}", {})
        field = item.get("chronologies", {})
        headers = field.get("value") if field.get("present") is True else None
        for ordinal, row in enumerate(headers if isinstance(headers, list) else ()):
            model = row.get("chronology") if isinstance(row, dict) else None
            if not isinstance(model, dict):
                raise ValueError(
                    "Native product reference has an invalid chronology wrapper"
                )
            number = model.get("chronologyid") if isinstance(model, dict) else None
            if number is None:
                unidentified[dataset].append(
                    f"{ordinal}:{sha256(native_json_text(row).encode()).hexdigest()}"
                )
                continue
            if type(number) is not int or number < 1:
                raise ValueError("Native product reference has an invalid model header")
            model_ids[dataset].add(number)
    for rows in source["ages"].values():
        for row in rows:
            dataset = row["dataset_id"]
            if dataset not in by_name:
                raise ValueError("Native product reference has a foreign dataset")
            number = row["source_payload"].get("chronologyid")
            if type(number) is int and number > 0:
                model_ids[by_name[dataset]].add(number)
    digests = {site: native.owner_digest(site) for site in native.sites}
    keys = [
        _depth_key(native.source_snapshot, site, digests[site]) for site in native.sites
    ]
    for method in ("observed_window_profile", "regional_reveals", "local_love"):
        for quantity in ("open_vegetation", "cereals"):
            for window in _EXPECTED_WINDOWS:
                for site, unit, dataset in native.datasets:
                    choices: list[tuple[int | None, str | None]] = [
                        (identity, None) for identity in sorted(model_ids[dataset])
                    ]
                    choices.extend(
                        (None, occurrence) for occurrence in unidentified[dataset]
                    )
                    for model, occurrence in choices or [(None, None)]:
                        keys.append(
                            _scenario_key(
                                native.source_snapshot,
                                site,
                                unit,
                                dataset,
                                model,
                                digests[site],
                                window,
                                quantity,
                                method,
                                occurrence,
                            )
                        )
    return tuple(keys)
