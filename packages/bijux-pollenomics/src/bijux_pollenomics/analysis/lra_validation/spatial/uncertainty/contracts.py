"""Immutable supplied joint atoms; their physical law needs separate admission."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import json
from pathlib import Path
import re
from typing import Any

from ....lra.engine.errors import LRARefusal
from ....lra.uncertainty.contracts import NUMERICAL_REASONS
from ....lra.uncertainty.contracts import mass as joint_mass
from ....lra.uncertainty.contracts import parse_json as parse_joint_json
from ...contracts import (
    ValidationRefusal,
    canonical_json,
    manifest_sha256,
    required_identity,
)
from ...prediction import ForwardInputs
from ..configuration import SiteCoordinate

UPSTREAM_SOURCES = frozenset(
    {
        "training_count",
        "ppe",
        "chronology",
        "training_geometry",
        "forward_geometry",
        "regional_reconstruction",
        "local_reconstruction",
    }
)
CONDITIONED_SOURCES = frozenset(
    {
        "target_coordinate",
        "spatial_residual_process",
        "observation_process",
        "hyperparameter_selection",
        "taxon_model",
    }
)


def require(condition: bool, detail: str) -> None:
    if not condition:
        raise ValidationRefusal("invalid_spatial_draw_plan", detail)


def sha256(value: str) -> str:
    require(
        isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        "Exact source SHA-256 required",
    )
    return value


@dataclass(frozen=True)
class JointSpatialDraw:
    """One coupled training/forward projection, never independently shuffled axes.

    Tuples prevent mutation after construction. ``source_evidence_sha256`` is a
    supplied upstream identity, not an assertion that its scientific law passed
    review. A producer must authenticate that evidence before constructing atoms.
    """

    draw_id: str
    mass: Fraction
    source_evidence_sha256: str
    compositions: tuple[tuple[str, tuple[tuple[str, float], ...]], ...]
    coordinates: tuple[tuple[str, SiteCoordinate], ...]
    forward: ForwardInputs
    input_ids: tuple[str, ...]
    input_lineage: tuple[tuple[str, tuple[str, ...]], ...]
    admitted_external_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        required_identity(self.draw_id)
        sha256(self.source_evidence_sha256)
        require(
            type(self.mass) is Fraction and 0 < self.mass <= 1,
            "Exact positive rational mass required",
        )
        require(
            isinstance(self.forward, ForwardInputs), "Typed forward context required"
        )
        try:
            joint_mass(
                {"numerator": self.mass.numerator, "denominator": self.mass.denominator}
            )
        except LRARefusal as exc:
            raise ValidationRefusal("invalid_spatial_draw_plan", str(exc)) from exc
        for entries in (self.compositions, self.coordinates, self.input_lineage):
            require(
                type(entries) is tuple and bool(entries),
                "Immutable nonempty named axis required",
            )
            require(
                all(type(item) is tuple and len(item) == 2 for item in entries),
                "Named axis pairs required",
            )
            keys = tuple(item[0] for item in entries)
            require(
                keys == tuple(sorted(set(keys))), "Named axis must be sorted and unique"
            )
            for key in keys:
                required_identity(key)
        for _, values in self.compositions:
            require(
                type(values) is tuple and bool(values), "Immutable taxon axis required"
            )
            require(
                all(type(row) is tuple and len(row) == 2 for row in values),
                "Taxon/value pairs required",
            )
            require(
                tuple(row[0] for row in values) == self.forward.taxa,
                "Exact forward taxon order required",
            )
        for _, point in self.coordinates:
            require(
                isinstance(point, SiteCoordinate), "Typed training coordinates required"
            )
        for identities in (
            self.input_ids,
            self.admitted_external_ids,
            *(row[1] for row in self.input_lineage),
        ):
            require(
                type(identities) is tuple, "Immutable lineage identity axis required"
            )
            require(
                len(identities) == len(set(identities)), "Duplicate lineage identities"
            )
            for identity_value in identities:
                required_identity(identity_value)
        # Refuse nonfinite/nonserializable payloads before any fit or callback.
        canonical_json(self.as_dict())

    def as_dict(self) -> dict[str, object]:
        return {
            "draw_id": self.draw_id,
            "mass": {
                "numerator": self.mass.numerator,
                "denominator": self.mass.denominator,
            },
            "source_evidence_sha256": self.source_evidence_sha256,
            "training_compositions": dict(self.compositions),
            "training_coordinates": {
                key: value.as_dict() for key, value in self.coordinates
            },
            "forward_inputs": self.forward.as_dict(),
            "input_ids": self.input_ids,
            "input_lineage": dict(self.input_lineage),
            "admitted_external_ids": self.admitted_external_ids,
        }

    @property
    def sha256(self) -> str:
        return manifest_sha256(self.as_dict())


@dataclass(frozen=True)
class UnavailableSpatialDraw:
    """An original upstream refusal/interruption, without invented numerical data.

    The source row is preserved, including its allocation-bin identity and cause.
    Mapping that bin to the declared target support requires upstream scientific
    admission, just as projection of a successful upstream reconstruction does.
    """

    source_row_json: str
    source_evidence_sha256: str
    temporal_support_id: str
    input_ids: tuple[str, ...]
    input_lineage: tuple[tuple[str, tuple[str, ...]], ...]
    admitted_external_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        sha256(self.source_evidence_sha256)
        require(
            type(self.source_row_json) is str, "Exact serialized upstream row required"
        )
        required_identity(self.temporal_support_id)
        try:
            encoded_row = self.source_row_json.encode("utf-8")
            row = parse_joint_json(encoded_row)
            required_identity(row["draw_id"])
            required_identity(row["bin_id"])
            joint_mass(row["mass"])
            status, reason = row["status"], row["reason_code"]
            require(
                (
                    status == "refused"
                    and (
                        UnavailableSpatialDraw._allows_reason(self, reason)
                        or (
                            type(self) is ProductUnavailableSpatialDraw
                            and ProductUnavailableSpatialDraw._allows_reason(
                                self, reason
                            )
                        )
                    )
                )
                or (status == "not_run" and reason == "interrupted"),
                "Require an original known upstream refusal or interruption",
            )
            if reason == "numerical_refusal":
                error = row["error"]
                require(
                    type(error) is dict
                    and error["status"] == "refused"
                    and error["reason_code"] in NUMERICAL_REASONS
                    and type(error["detail"]) is str,
                    "Preserve the original typed numerical refusal envelope",
                )
            canonical_json(row)
        except (KeyError, TypeError, ValueError, RecursionError, LRARefusal) as exc:
            if isinstance(exc, ValidationRefusal):
                raise
            raise ValidationRefusal("invalid_spatial_draw_plan", str(exc)) from exc
        require(
            type(self.input_lineage) is tuple and bool(self.input_lineage),
            "Immutable complete upstream lineage required",
        )
        require(
            all(type(pair) is tuple and len(pair) == 2 for pair in self.input_lineage),
            "Lineage pairs required",
        )
        keys = tuple(key for key, _ in self.input_lineage)
        require(
            keys == tuple(sorted(set(keys))), "Sorted unique upstream lineage required"
        )
        for identities in (
            self.input_ids,
            self.admitted_external_ids,
            keys,
            *(parents for _, parents in self.input_lineage),
        ):
            require(
                type(identities) is tuple and len(identities) == len(set(identities)),
                "Immutable unique upstream lineage identities required",
            )
            for identity in identities:
                required_identity(identity)

    def _allows_reason(self, reason: object) -> bool:
        return reason in {
            "missing_role_in_bin",
            "ambiguous_role_in_bin",
            "nonfinite_child_cover",
            "numerical_refusal",
        }

    @property
    def draw_id(self) -> str:
        return str(json.loads(self.source_row_json)["draw_id"])

    @property
    def mass(self) -> Fraction:
        return joint_mass(json.loads(self.source_row_json)["mass"])

    def as_dict(self) -> dict[str, object]:
        return {
            "source_row": json.loads(self.source_row_json),
            "source_evidence_sha256": self.source_evidence_sha256,
            "temporal_support_id": self.temporal_support_id,
            "input_ids": self.input_ids,
            "input_lineage": dict(self.input_lineage),
            "admitted_external_ids": self.admitted_external_ids,
        }

    @property
    def sha256(self) -> str:
        return manifest_sha256(self.as_dict())


@dataclass(frozen=True)
class ProductUnavailableSpatialDraw(UnavailableSpatialDraw):
    """Preserve a refusal checked against a caller-pinned joint product.

    The source reader checks the product against the supplied digest at
    construction time. Its filesystem inventory is not atomic and cannot
    exclude change-and-restore. This is not independent source authentication;
    mapping the source bin to target support remains the caller's obligation.
    The product path is never included in the serialized draw.
    """

    product_directory: Path = field(repr=False, compare=False)
    _product_schema: str = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        from ....lra.uncertainty.reading import read_joint_lra_ensemble

        try:
            product = read_joint_lra_ensemble(
                self.product_directory,
                expected_manifest_sha256=self.source_evidence_sha256,
            )
            manifest = product.manifest()
            row = parse_joint_json(self.source_row_json.encode("utf-8"))
            matches = [
                candidate
                for candidate in manifest["rows"]
                if candidate["draw_id"] == row["draw_id"]
                and candidate["bin_id"] == row["bin_id"]
            ]
            require(
                len(matches) == 1 and canonical_json(matches[0]) == canonical_json(row),
                "Joint product row identity differs",
            )
            object.__setattr__(self, "_product_schema", manifest["schema_version"])
        except (LRARefusal, KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ValidationRefusal(
                "invalid_spatial_draw_plan",
                "Pinned joint product or selected row refused",
            ) from exc
        super().__post_init__()

    def _allows_reason(self, reason: object) -> bool:
        return (
            super()._allows_reason(reason)
            or (
                reason == "missing_child_cover"
                and self._product_schema == "lra-joint-product.v3"
            )
            or (
                reason == "unrepresentable_child_cover"
                and self._product_schema
                in {"lra-joint-product.v2", "lra-joint-product.v3"}
            )
        )

    def as_dict(self) -> dict[str, object]:
        return {
            **super().as_dict(),
            "source_product": {
                "schema_version": self._product_schema,
                "manifest_sha256": self.source_evidence_sha256,
                "verification": "unverified_object_claim",
                "source_authority_verified": False,
            },
        }


@dataclass(frozen=True)
class ProductRefusalSelection:
    """Identify a source row and the caller-admitted target support/lineage."""

    draw_id: str
    source_bin_id: str
    temporal_support_id: str
    input_ids: tuple[str, ...]
    input_lineage: tuple[tuple[str, tuple[str, ...]], ...]
    admitted_external_ids: tuple[str, ...]


def product_unavailable_draws(
    directory: Path,
    expected_manifest_sha256: str,
    selections: tuple[ProductRefusalSelection, ...],
) -> tuple[ProductUnavailableSpatialDraw, ...]:
    """Check one caller-pinned product once, then select its unavailable rows.

    This records a point-in-time reader check against the caller's digest. Its
    filesystem inventory is not atomic and cannot exclude change-and-restore.
    It does not authenticate source authority, verify a temporal mapping, or
    keep the product unchanged after the read. No caller-supplied verification token
    or preconstructed product is accepted.
    """
    from ....lra.uncertainty.reading import read_joint_lra_ensemble

    require(
        type(selections) is tuple
        and 1 <= len(selections) <= 64
        and all(type(selection) is ProductRefusalSelection for selection in selections),
        "Require 1–64 explicit product-row selections",
    )
    keys = [(selection.draw_id, selection.source_bin_id) for selection in selections]
    require(len(keys) == len(set(keys)), "Duplicate product-row selection")
    try:
        product = read_joint_lra_ensemble(
            directory, expected_manifest_sha256=expected_manifest_sha256
        )
        manifest = product.manifest()
        result: list[ProductUnavailableSpatialDraw] = []
        for selection in selections:
            matches = [
                row
                for row in manifest["rows"]
                if row["draw_id"] == selection.draw_id
                and row["bin_id"] == selection.source_bin_id
            ]
            require(len(matches) == 1, "Product-row selection is missing or ambiguous")
            draw = object.__new__(ProductUnavailableSpatialDraw)
            for name, value in (
                ("source_row_json", canonical_json(matches[0])),
                ("source_evidence_sha256", expected_manifest_sha256),
                ("temporal_support_id", selection.temporal_support_id),
                ("input_ids", selection.input_ids),
                ("input_lineage", selection.input_lineage),
                ("admitted_external_ids", selection.admitted_external_ids),
                ("product_directory", directory),
                ("_product_schema", manifest["schema_version"]),
            ):
                object.__setattr__(draw, name, value)
            # Validate the normal immutable-row contract without rereading the
            # product; all row bytes above came from this invocation's snapshot.
            UnavailableSpatialDraw.__post_init__(draw)
            result.append(draw)
        return tuple(result)
    except (LRARefusal, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise ValidationRefusal(
            "invalid_spatial_draw_plan", "Pinned joint product or selection refused"
        ) from exc


def revalidate_product_unavailable_draws(
    draws: tuple[JointSpatialDraw | UnavailableSpatialDraw, ...],
) -> tuple[JointSpatialDraw | UnavailableSpatialDraw, ...]:
    """Capture owned product rows after one reader check per distinct product.

    Each product's caller-supplied digest is checked at consumption time. The
    returned rows and schema come from the reader's immutable manifest snapshot.
    Target support and lineage are captured independently and remain caller
    premises; source authority and later changes remain outside the claim.
    """
    from ....lra.uncertainty.reading import read_joint_lra_ensemble

    manifests: dict[tuple[Path, str], dict[str, Any]] = {}
    owned: list[JointSpatialDraw | UnavailableSpatialDraw] = []
    for draw in draws:
        if not isinstance(draw, ProductUnavailableSpatialDraw):
            # Validate manual objects even when deserialization bypassed init.
            if isinstance(draw, UnavailableSpatialDraw):
                UnavailableSpatialDraw.__post_init__(draw)
            owned.append(draw)
            continue
        require(
            type(draw) is ProductUnavailableSpatialDraw,
            "Product-backed draw subclasses are unsupported",
        )
        try:
            # Snapshot caller fields before the reader or other callbacks run.
            directory = draw.product_directory
            source_sha = draw.source_evidence_sha256
            claimed_row = draw.source_row_json
            claimed_schema = draw._product_schema
            target_support = draw.temporal_support_id
            input_ids = draw.input_ids
            input_lineage = draw.input_lineage
            external_ids = draw.admitted_external_ids
            key = (directory, source_sha)
            if key not in manifests:
                product = read_joint_lra_ensemble(
                    directory, expected_manifest_sha256=source_sha
                )
                manifests[key] = product.manifest()
            manifest = manifests[key]
            row = parse_joint_json(claimed_row.encode("utf-8"))
            source_rows = manifest["rows"]
            require(type(source_rows) is list, "Joint source rows are malformed")
            matches = [
                candidate
                for candidate in source_rows
                if candidate["draw_id"] == row["draw_id"]
                and candidate["bin_id"] == row["bin_id"]
            ]
            require(
                len(matches) == 1
                and canonical_json(matches[0]) == canonical_json(row)
                and manifest["schema_version"] == claimed_schema,
                "Joint product row or version differs",
            )
            snapshot = object.__new__(ProductUnavailableSpatialDraw)
            for name, value in (
                ("source_row_json", canonical_json(matches[0])),
                ("source_evidence_sha256", source_sha),
                ("temporal_support_id", target_support),
                ("input_ids", input_ids),
                ("input_lineage", input_lineage),
                ("admitted_external_ids", external_ids),
                ("product_directory", directory),
                ("_product_schema", manifest["schema_version"]),
            ):
                object.__setattr__(snapshot, name, value)
            # Pickled/exact-class objects can bypass their constructor: recheck
            # the base immutable identity and reason contract on owned fields.
            UnavailableSpatialDraw.__post_init__(snapshot)
            owned.append(snapshot)
        except (
            LRARefusal,
            AttributeError,
            KeyError,
            TypeError,
            ValueError,
            RecursionError,
        ) as exc:
            raise ValidationRefusal(
                "invalid_spatial_draw_plan", "Pinned joint product or row refused"
            ) from exc
    return tuple(owned)
