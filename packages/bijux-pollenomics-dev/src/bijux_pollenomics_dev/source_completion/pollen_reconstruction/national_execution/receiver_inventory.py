"""Read the retained pre-fit Swedish lake protocol as geometry candidate evidence."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from ....ci.report_rebuild.source_paths import safe_source_file
from ...swedish_source_use.neotoma_json import decode_neotoma_source
from .receiver_geometry import GeometryEvidence, ReceiverOwner

SOURCE_DESCRIPTOR = (
    "configs/ci/qualified-report-sources/swedish-observed-lake-panels.json"
)
SOURCE_ID = "neotoma/swedish-observed-lake-panel-results"

# These named conflicts are part of the reviewed comparison. Other spelling
# differences alone establish neither a foreign owner nor a physical match.
_DISTINCT_BASINS = {
    ("Bjärsjöholmssjön", "Bjäresjösjön"),
    ("Lake Vuolep Njakajaure", "Lake Badsjön"),
}


@dataclass(frozen=True, slots=True)
class StaticProfile:
    """One retained literal-panel sensitivity scenario with its native axes."""

    profile_id: str
    owner: ReceiverOwner
    chronology_id: int
    radius_m: Decimal


@dataclass(frozen=True, slots=True)
class WorkbookAssociation:
    """A workbook row linked to a modelled target, without accepting that link."""

    owner: ReceiverOwner
    source_site: str
    row_number: int
    workbook_code: str
    workbook_site: str
    source_radius_literal: str
    restriction: str | None
    reported_top_bp: str | None
    reported_bottom_bp: str | None
    geometry: GeometryEvidence
    profile_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReceiverInventory:
    """Static scenario identities and workbook alternatives from one source revision."""

    descriptor_sha256: str
    snapshot_sha256: str
    protocol_sha256: str
    profiles: tuple[StaticProfile, ...]
    associations: tuple[WorkbookAssociation, ...]

    def candidates(self) -> dict[ReceiverOwner, tuple[GeometryEvidence, ...]]:
        """Index retained alternatives by target without resolving physical identity."""
        index: dict[ReceiverOwner, list[GeometryEvidence]] = defaultdict(list)
        for row in self.associations:
            index[row.owner].append(row.geometry)
        return {owner: tuple(evidence) for owner, evidence in index.items()}


def _scoped_member(root: Path, pin: dict[str, Any]) -> tuple[bytes, str]:
    digest, size = pin["sha256"], pin["size"]
    if (
        not isinstance(digest, str)
        or re.fullmatch(r"[a-f0-9]{64}", digest) is None
        or type(size) is not int
        or not 1 <= size <= 1024 * 1024
    ):
        raise ValueError("Receiver protocol member has an invalid source pin")
    member = safe_source_file(root, f"objects/{digest[:2]}/{digest}", "receiver source")
    raw = read_regular_file(member, max_bytes=size)
    if len(raw) != size or sha256(raw).hexdigest() != digest:
        raise ValueError("Receiver protocol member differs from its registered bytes")
    return raw, digest


def _positive_id(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("Receiver source row requires a positive native identifier")
    return value


def _required_text(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Receiver source row requires a text identifier")
    return value


def _optional_text(value: object) -> str | None:
    return None if value is None else _required_text(value)


def _radius(value: object) -> Decimal:
    if type(value) is not int and not isinstance(value, Decimal):
        raise ValueError("Receiver source radius requires a JSON number in metres")
    result = Decimal(value)
    if not result.is_finite() or result <= 0:
        raise ValueError("Receiver source radius must be positive and finite")
    return result


def _profile(row: dict[str, Any]) -> StaticProfile:
    if row["historical_identity_admitted"] is not False:
        raise ValueError("Retained static profiles cannot assert historical identity")
    return StaticProfile(
        _required_text(row["source_profile_key"]),
        ReceiverOwner(
            row["native_site_id"],
            row["native_collection_unit_id"],
            row["native_dataset_id"],
        ),
        _positive_id(row["native_chronology_id"]),
        _radius(row["static_radius_m"]),
    )


def _association(
    profile: StaticProfile, site: str, member: dict[str, Any], digest: str
) -> WorkbookAssociation:
    if (
        member["historical_identity_authenticated"] is not False
        or member["positive_static_radius_available"] is not True
        or member["metadata_site_type"] != "lake"
    ):
        raise ValueError(
            "Receiver source is outside the static lake candidate protocol"
        )
    row = _positive_id(member["publication_row"])
    source = _required_text(member["metadata_site_name"])
    radius = _radius(member["metadata_radius_m"])
    literal = _required_text(member["metadata_radius_source_literal"])
    if Decimal(literal) != radius:
        raise ValueError(
            "Receiver source radius literal differs from the metre scenario"
        )
    return WorkbookAssociation(
        profile.owner,
        site,
        row,
        _required_text(member["metadata_code"]),
        source,
        literal,
        _optional_text(member["metadata_restriction_flag"]),
        _optional_text(member["metadata_top_BP"]),
        _optional_text(member["metadata_bottom_BP"]),
        GeometryEvidence(
            f"workbook-row:{row}",
            digest,
            None,
            (site, source) in _DISTINCT_BASINS,
            radius,
            "m",
            "unknown",
        ),
        (),
    )


def _inventory(
    protocol: bytes, descriptor_sha256: str, snapshot_sha256: str
) -> ReceiverInventory:
    """Project one immutable source buffer without consuming fitted results."""
    document = decode_neotoma_source(protocol)
    rows = document["profiles_by_dataset_chronology_radius"]
    if (
        document.get("kind") != "source-observed-literal-panel-physical-extension"
        or not isinstance(rows, list)
        or not rows
    ):
        raise ValueError(
            "Receiver geometry requires the retained Swedish lake protocol"
        )
    digest = sha256(protocol).hexdigest()
    profiles: dict[str, StaticProfile] = {}
    links: dict[tuple[ReceiverOwner, int], WorkbookAssociation] = {}
    used_profiles: dict[tuple[ReceiverOwner, int], set[str]] = defaultdict(set)
    for row in rows:
        profile = _profile(row)
        if profile.profile_id in profiles:
            raise ValueError("Receiver source repeats a static profile identity")
        profiles[profile.profile_id] = profile
        site = _required_text(row["source_site_name"])
        members = [
            _association(profile, site, x, digest)
            for x in row["all_original_geometry_protocol_candidates"]
        ]
        if len({member.row_number for member in members}) != len(members) or not any(
            member.geometry.magnitude == profile.radius_m for member in members
        ):
            raise ValueError(
                "Receiver profile lacks a unique roster of source radius rows"
            )
        for member in members:
            key = member.owner, member.row_number
            if links.setdefault(key, member) != member:
                raise ValueError(
                    "Receiver workbook association conflicts across profiles"
                )
            if member.geometry.magnitude == profile.radius_m:
                used_profiles[key].add(profile.profile_id)
    return ReceiverInventory(
        descriptor_sha256,
        snapshot_sha256,
        digest,
        tuple(profiles[key] for key in sorted(profiles)),
        tuple(
            replace(row, profile_ids=tuple(sorted(used_profiles[key])))
            for key, row in sorted(links.items())
        ),
    )


def load_receiver_inventory(repository: Path, archive: Path) -> ReceiverInventory:
    """Read only the registered source manifest and protocol from an external object store."""
    repository = repository.resolve(strict=True)
    archive = archive.absolute()
    if archive.resolve().is_relative_to(repository) or repository.is_relative_to(
        archive.resolve()
    ):
        raise ValueError("Receiver source archive must be separate from the checkout")
    path = safe_source_file(repository, SOURCE_DESCRIPTOR, "receiver source descriptor")
    descriptor = read_regular_file(path, max_bytes=1024 * 1024)
    pins = decode_neotoma_source(descriptor)
    if (
        pins.get("schema_version") != "qualified-author-snapshot.v1"
        or pins.get("source_id") != SOURCE_ID
    ):
        raise ValueError("Receiver geometry source descriptor has a foreign identity")
    manifest_bytes, manifest_sha = _scoped_member(archive, pins["manifest"])
    manifest = decode_neotoma_source(manifest_bytes)
    files = {member["path"]: member for member in pins["files"]}
    if (
        len(files) != len(pins["files"])
        or pins["file_count"] != len(files)
        or manifest["file_count"] != len(files)
        or manifest["schema_version"] != pins["snapshot_schema_version"]
        or manifest["files"] != {name: pin["sha256"] for name, pin in files.items()}
    ):
        raise ValueError(
            "Receiver source manifest differs from the registered snapshot"
        )
    protocol, _digest = _scoped_member(archive, files["protocol.json"])
    return _inventory(protocol, sha256(descriptor).hexdigest(), manifest_sha)
