"""Reopen complete exploratory products through their recorded byte inventory."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from jsonschema import Draft202012Validator

from ..engine.errors import LRARefusal
from ..inputs.numeric_identity import finite_binary64
from ..inputs.point_age_contract import validate_point_age_contract
from ..inputs.point_age_schema import POINT_REVEALS_SCHEMA
from ..inputs.validation import validate_request
from .contracts import request_metadata, validate_numerical_tables
from .love_draws import LoveDrawMeanAssessment
from .publication import LRAProduct
from .reveals_execution_contract import validate_reveals_execution


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(value: bytes) -> dict[str, Any]:
    result = json.loads(value, object_pairs_hook=_object, parse_float=finite_binary64)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    # Reject nonfinite values accepted by the Python JSON decoder.
    json.dumps(result, allow_nan=False)
    return result


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _inventory(directory: Path) -> dict[str, str]:
    paths = list(directory.rglob("*"))
    if directory.is_symlink() or any(path.is_symlink() for path in paths):
        raise ValueError("Product contains a symbolic link")
    if any(not path.is_file() and not path.is_dir() for path in paths):
        raise ValueError("Product contains a non-regular entry")
    return {
        path.relative_to(directory).as_posix(): _hash(path.read_bytes())
        for path in paths
        if path.is_file() and path != directory / "manifest.json"
    }


@dataclass(frozen=True)
class VerifiedLRAProduct:
    """Byte-verified bundle and scoped LOVE mean-consistency assessments.

    Each LOVE stage records its assessment status and checked ring populations.
    Table ordering does not authenticate sources, recompute quantiles from draws
    or approve science.
    """

    product: LRAProduct
    canonical_manifest: str
    love_draw_mean_assessments: tuple[LoveDrawMeanAssessment, ...] = ()
    regional_parameter_identity: str = "not_applicable"
    native_source_identity: str = "not_verified"

    def manifest(self) -> dict[str, Any]:
        """Return a fresh manifest copy; callers cannot mutate verified state."""
        return _json(self.canonical_manifest.encode())


def read_lra_product(
    directory: Path,
    *,
    expected_manifest_sha256: str | None = None,
    require_consistent_love_draw_means: bool = False,
    require_verified_regional_parameters: bool = False,
    native_source_input_root: Path | None = None,
    normalization_certificate: Path | None = None,
    normalization_source_root: Path | None = None,
    normalization_checker: Path | None = None,
    weighted_normalization_checker: Path | None = None,
    decimal_residual_checker: Path | None = None,
    three_taxon_normalization_checker: Path | None = None,
) -> VerifiedLRAProduct:
    """Verify all product bytes and identities without importing the optional engine.

    An independently retained manifest digest can authenticate an expected local
    product. Without it, this verifies internal consistency, not the identity of
    an author or scientific reviewer. Source evidence is checked separately when
    reusing a calculation. Symlinks and unlisted files are refused. An optional
    normalization witness requires a caller-retained product digest, source
    root and checker; checker identity and execution remain caller trust. The
    optional three-taxon checker instead derives its input directly from the
    source and reopened product and also requires the retained digest and source
    root. LOVE value assessments distinguish byte custody from an independent
    retained-draw mean consistency check with a per-population binary64
    summation bound. Require
    that check explicitly to refuse unavailable evidence or unsupported
    profiles. The optional regional-parameter check lazily uses the installed
    engine typed-identity implementation, without source or scientific approval.
    Supplying `native_source_input_root` also reruns the maintained point-source
    evidence and owner checks; this is not a source-use authorization.
    The returned product has no scientific approval status.
    """
    directory = directory.absolute()
    try:
        if type(require_verified_regional_parameters) is not bool:
            raise ValueError(
                "Regional parameter verification requirement must be Boolean"
            )
        if type(require_consistent_love_draw_means) is not bool:
            raise ValueError("LOVE value verification requirement must be Boolean")
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Product must be a real directory")
        encoded = (directory / "manifest.json").read_bytes()
        digest = _hash(encoded)
        if expected_manifest_sha256 is not None and digest != expected_manifest_sha256:
            raise ValueError("Manifest differs from the expected digest")
        manifest = _json(encoded)
        if (
            manifest["schema_version"] != "lra-product.v1"
            or manifest["status"] != "generated_exploratory"
            or manifest["scientific_acceptance"] != "not_evaluated"
        ):
            raise ValueError("Unsupported product schema or acceptance posture")
        inventory = _inventory(directory)
        if inventory != manifest["files"]:
            raise ValueError("Product inventory differs from recorded bytes")
        request = _json((directory / "request.json").read_bytes())
        canonical_request = json.dumps(
            request, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        if _hash(canonical_request.encode()) != manifest["request_sha256"]:
            raise ValueError("Request identity differs from recorded content")
        if request.get("schema_version") not in {
            "lra-request.v1",
            "lra-point-reveals-request.v1",
            "lra-regional-draw-love-request.v1",
        }:
            raise ValueError("Unsupported LRA request schema version")
        if request.get("schema_version") == "lra-point-reveals-request.v1":
            errors = list(
                Draft202012Validator(POINT_REVEALS_SCHEMA).iter_errors(request)
            )
            if errors:
                raise ValueError("Invalid point-age request schema")
        validate_point_age_contract(request)
        if any(
            manifest.get(key) != value
            for key, value in request_metadata(request).items()
        ):
            raise ValueError("Product metadata contradicts its request")
        identity = manifest["scientific_identity"]
        canonical_identity = (
            json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
        ).encode()
        if _hash(canonical_identity) != manifest["scientific_content_sha256"]:
            raise ValueError("Scientific content identity is inconsistent")
        scientific = _json((directory / "scientific_manifest.json").read_bytes())
        validate_reveals_execution(scientific, request)
        if (
            request.get("operation") == "reveals"
            and scientific.get("algorithm") == "REVEALS"
        ):
            saved_run = _json((directory / "numerical/run_manifest.json").read_bytes())
            saved_run.pop("generated_at_utc", None)
            if saved_run != scientific:
                raise ValueError(
                    "REVEALS run identity differs from scientific manifest"
                )
        if (
            identity["request_sha256"] != manifest["request_sha256"]
            or identity["engine"] != manifest["engine"]
            or identity["engine_scientific_manifest"] != scientific
        ):
            raise ValueError("Product identity graph is inconsistent")
        numerical = {
            key.removeprefix("numerical/"): value
            for key, value in inventory.items()
            if key.startswith("numerical/")
            and Path(key).name
            not in {"run_manifest.json", "checksums.json", "sha256_manifest.json"}
        }
        if numerical != identity["numerical_files"] or not numerical:
            raise ValueError("Numerical outputs differ from scientific identity")
        if require_verified_regional_parameters:
            from .reveals_parameters import verify_reveals_parameter_identity

            verify_reveals_parameter_identity(scientific, request)
        if native_source_input_root is not None:
            if (
                not isinstance(native_source_input_root, Path)
                or request.get("schema_version") != "lra-point-reveals-request.v1"
                or request.get("data_kind") != "source_observations"
            ):
                raise ValueError(
                    "Native source verification is unavailable for this profile"
                )
            verified_request = validate_request(
                request, input_root=native_source_input_root
            )
            if verified_request.sha256 != manifest["request_sha256"]:
                raise ValueError("Verified native request identity differs")
        love_assessments = validate_numerical_tables(directory, request)
        if require_consistent_love_draw_means and (
            not love_assessments
            or any(
                item.status != "consistent_retained_draw_means"
                for item in love_assessments
            )
        ):
            raise ValueError("Independent LOVE draw-value verification is unavailable")
        if _inventory(directory) != inventory:
            raise ValueError("Product entries changed during verification")
        if (directory / "manifest.json").read_bytes() != encoded:
            raise ValueError("Manifest changed during verification")
        two_taxon_requested = any(
            value is not None
            for value in (
                normalization_certificate,
                normalization_checker,
                weighted_normalization_checker,
                decimal_residual_checker,
            )
        )
        if two_taxon_requested and three_taxon_normalization_checker is not None:
            raise ValueError("Choose one normalization checker")
        if two_taxon_requested or (
            normalization_source_root is not None
            and three_taxon_normalization_checker is None
        ):
            if (
                expected_manifest_sha256 is None
                or normalization_certificate is None
                or normalization_source_root is None
                or normalization_checker is None
                or (
                    decimal_residual_checker is not None
                    and weighted_normalization_checker is None
                )
            ):
                raise ValueError(
                    "Normalization check requires product identity, source, witness and checker"
                )
            from .normalization import verify_two_taxon_witness

            certificate_bytes = normalization_certificate.read_bytes()
            if len(certificate_bytes) > 1024 * 1024:
                raise ValueError("Normalization witness exceeds the size limit")
            verify_two_taxon_witness(
                directory,
                digest,
                manifest,
                request,
                normalization_source_root,
                _json(certificate_bytes),
                normalization_checker,
                weighted_normalization_checker,
                decimal_residual_checker,
            )
            if (
                _inventory(directory) != inventory
                or (directory / "manifest.json").read_bytes() != encoded
                or normalization_certificate.read_bytes() != certificate_bytes
            ):
                raise ValueError(
                    "Product or normalization witness changed during verification"
                )
        if three_taxon_normalization_checker is not None:
            if expected_manifest_sha256 is None or normalization_source_root is None:
                raise ValueError(
                    "Three-taxon checking requires product identity and source"
                )
            from .three_taxon_normalization import verify_three_taxon_product

            verify_three_taxon_product(
                directory,
                request,
                normalization_source_root,
                three_taxon_normalization_checker,
            )
            if (
                _inventory(directory) != inventory
                or (directory / "manifest.json").read_bytes() != encoded
            ):
                raise ValueError("Product changed during three-taxon verification")
        if (
            native_source_input_root is not None
            and validate_request(request, input_root=native_source_input_root).sha256
            != manifest["request_sha256"]
        ):
            raise ValueError("Native source evidence changed during verification")
        return VerifiedLRAProduct(
            LRAProduct(directory, digest, manifest["scientific_content_sha256"]),
            json.dumps(manifest, sort_keys=True, separators=(",", ":")),
            love_assessments,
            (
                "verified_typed_parameter_identity"
                if require_verified_regional_parameters
                else "not_verified_requires_separate_typed_input_check"
                if request["operation"] in {"reveals", "lra", "series"}
                else "not_applicable"
            ),
            "verified_retained_native_correspondence"
            if native_source_input_root is not None
            else "not_verified",
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise LRARefusal("invalid_lra_product", str(exc)) from exc
