from __future__ import annotations

from dataclasses import dataclass, replace
import math

LANDCLIM_DATASET_ID = "937075"
CONTEXT_RADIUS_KM = 20
HOJEA_REPORT_URL = (
    "https://hojea.se/rapporter/"
    "2003_Arkeologisk_foerundersoekning_Gullaakra_Vesums_mossar.pdf"
)


@dataclass(frozen=True)
class _Target:
    requested_name: str
    registry_name: str
    latitude: float
    longitude: float
    target_class: str
    lake_decision: str
    decision_reason: str
    coordinate_source: str


@dataclass(frozen=True)
class _RegistryTarget(_Target):
    """A target with an explicit source identity or unresolved ranked origin."""

    registry_id: str = ""
    target_origin: str = "governed"


def _with_registry_identity(
    target: _Target, identity: str, origin: str
) -> _RegistryTarget:
    return _RegistryTarget(
        requested_name=target.requested_name,
        registry_name=target.registry_name,
        latitude=target.latitude,
        longitude=target.longitude,
        target_class=target.target_class,
        lake_decision=target.lake_decision,
        decision_reason=target.decision_reason,
        coordinate_source=target.coordinate_source,
        registry_id=identity,
        target_origin=origin,
    )


def resolve_target_identities(
    targets: tuple[_Target, ...], named_registry: dict[str, dict[str, object]] | None
) -> tuple[_Target, ...]:
    """Bind explicit reviewed names and coalesce ranked records only by native ID."""
    if any(
        getattr(target, "target_origin", "governed") not in {"governed", "ranked"}
        for target in targets
    ):
        raise ValueError("Unknown SVAR target origin")
    named = named_registry or {}
    resolved: list[_Target] = []
    governed_ids: dict[str, int] = {}
    for target in targets:
        if getattr(target, "target_origin", "governed") != "governed":
            continue
        match = named.get(target.requested_name)
        if match is not None and target.target_class == "registered_lake":
            identity = match.get("registry_id")
            if (
                not isinstance(identity, str)
                or not identity
                or identity != identity.strip()
                or match.get("registry_name") != target.registry_name
            ):
                raise ValueError("Named SVAR authority has an invalid identity")
            if identity in governed_ids:
                raise ValueError("Named SVAR identity is duplicated")
            latitude, longitude = match.get("latitude"), match.get("longitude")
            if (
                isinstance(latitude, bool)
                or not isinstance(latitude, (int, float))
                or isinstance(longitude, bool)
                or not isinstance(longitude, (int, float))
                or not math.isfinite(latitude)
                or not math.isfinite(longitude)
                or not (-90 <= latitude <= 90 and -180 <= longitude <= 180)
            ):
                raise ValueError("Named SVAR authority has invalid coordinates")
            governed_ids[identity] = len(resolved)
            target = replace(
                _with_registry_identity(target, identity, "governed"),
                latitude=latitude,
                longitude=longitude,
                coordinate_source="official SVAR lake representative point",
            )
        resolved.append(target)
    ranked_ids: set[str] = set()
    for target in targets:
        if getattr(target, "target_origin", "governed") != "ranked":
            continue
        identity = getattr(target, "registry_id", "")
        if not isinstance(identity, str) or identity != identity.strip():
            raise ValueError("Ranked SVAR identity is malformed")
        if identity:
            if identity in ranked_ids:
                raise ValueError("Ranked SVAR identity is duplicated")
            ranked_ids.add(identity)
            if identity in governed_ids:
                governed = resolved[governed_ids[identity]]
                if (
                    target.registry_name != governed.registry_name
                    or not math.isfinite(target.latitude)
                    or not math.isfinite(target.longitude)
                    or abs(target.latitude - governed.latitude) > 0.000001
                    or abs(target.longitude - governed.longitude) > 0.000001
                ):
                    raise ValueError(
                        "Ranked SVAR record differs from reviewed source identity or point"
                    )
                continue
        resolved.append(target)
    unresolved: set[str] = set()
    for target in resolved:
        if target.target_class == "registered_lake" and not getattr(
            target, "registry_id", ""
        ):
            if target.requested_name in unresolved:
                raise ValueError("Name-only lake targets are ambiguous")
            unresolved.add(target.requested_name)
    return tuple(resolved)


GOVERNED_NAMED_TARGETS = (
    _Target(
        requested_name="Finjasjön",
        registry_name="Finjasjön",
        latitude=56.133926,
        longitude=13.703841,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="Named project lake resolved to one official SVAR lake.",
        coordinate_source="project brief coordinate; official registry identity published separately",
    ),
    _Target(
        requested_name="Östra Ringsjön",
        registry_name="Östra Ringsjön",
        latitude=55.872216,
        longitude=13.536269,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="Named project lake resolved to one official SVAR lake.",
        coordinate_source="project brief coordinate; official registry identity published separately",
    ),
    _Target(
        requested_name="Havgårdssjön",
        registry_name="Havgårdssjön",
        latitude=55.485801,
        longitude=13.354724,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason="Named project lake resolved to one official SVAR lake.",
        coordinate_source="project brief coordinate; official registry identity published separately",
    ),
    _Target(
        requested_name="Bjäresjösjön",
        registry_name="Bjäresjö",
        latitude=55.45927,
        longitude=13.751909,
        target_class="registered_lake",
        lake_decision="include_lake_review",
        decision_reason=(
            "Project name Bjäresjösjön resolved to the official SVAR water-surface "
            "name Bjäresjö."
        ),
        coordinate_source="project brief coordinate; official registry identity published separately",
    ),
    _Target(
        requested_name="Gullåkra",
        registry_name="",
        latitude=55.656945,
        longitude=13.210916,
        target_class="archaeological_wetland_context",
        lake_decision="exclude_lake_ranking_include_context",
        decision_reason=(
            "The named place is Gullåkra mosse in the archaeological report and has "
            "no unique SMHI SVAR lake match. It belongs in wetland and archaeology "
            "context, not the lake-sampling ranking."
        ),
        coordinate_source=(
            "Höje å report project coordinate converted from RT90 2.5 gon V; "
            "project-area precision"
        ),
    ),
    _Target(
        requested_name="Vesums mossar",
        registry_name="",
        latitude=55.659062,
        longitude=13.213319,
        target_class="archaeological_wetland_context",
        lake_decision="exclude_lake_ranking_include_context",
        decision_reason=(
            "The named place is Vesums mosse in the archaeological report and has "
            "no unique SMHI SVAR lake match. It belongs in wetland and archaeology "
            "context, not the lake-sampling ranking."
        ),
        coordinate_source=(
            "Höje å report project coordinate converted from RT90 2.5 gon V; "
            "project-area precision"
        ),
    ),
)
