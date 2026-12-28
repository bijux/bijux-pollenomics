"""Capture and recheck authorized source inputs for an occurrence audit."""

from __future__ import annotations

from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)
from bijux_pollenomics.evidence.source_use.materialization import InternalResult

from ...swedish_source_use.neotoma_json import decode_neotoma_source
from .country_boundary import CountryBoundary
from .public_scopes import PublicScopes, assess_public_scopes
from .query_scope import assess_query_membership
from .source_frame import declare_source_frame


@dataclass(frozen=True)
class SourceTransaction:
    """Private scope results and their exact source inputs, not an acquisition signature."""

    manifest: bytes
    manifest_sha256: str
    scopes: tuple[PublicScopes, ...]
    query: InternalResult
    boundary: CountryBoundary
    input_sha256: dict[str, str]
    response_loads: tuple[int, ...]

    def assert_unchanged(self) -> None:
        """Refuse publication if any captured input or boundary has changed."""
        for name, expected in self.input_sha256.items():
            if (
                sha256(
                    read_regular_file(Path(name), max_bytes=128 * 1024 * 1024)
                ).hexdigest()
                != expected
            ):
                raise ValueError("Occurrence source input changed during audit")
        self.boundary.assert_unchanged()


def _path(value: object) -> Path:
    if not isinstance(value, str) or not value or not Path(value).is_absolute():
        raise ValueError("Occurrence audit source paths must be absolute")
    return Path(value)


def _digest(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Occurrence audit source pin is invalid")
    return value


def capture_sources(
    configuration: Path,
    trusted_configuration_sha256: str,
    *,
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
) -> SourceTransaction:
    """Assess each declared source under independently supplied input pins.

    The caller-supplied pins bind bytes but do not authenticate network origin.
    Empty or refused public responses remain opaque and are not opened here.
    """
    records = tuple(deepcopy(reviewer_records))
    config_path = _path(str(configuration))
    expected_config = _digest(trusted_configuration_sha256)
    config_raw = read_regular_file(config_path, max_bytes=1024 * 1024)
    if sha256(config_raw).hexdigest() != expected_config:
        raise ValueError("Occurrence audit configuration differs from its trusted pin")
    config = decode_neotoma_source(config_raw)
    expected_keys = {
        "source_manifest",
        "source_manifest_sha256",
        "policy",
        "query_manifest",
        "query_manifest_sha256",
        "query",
        "query_sha256",
        "boundary_root",
        "boundary_authority_id",
        "captures",
    }
    if set(config) != expected_keys:
        raise ValueError("Occurrence audit configuration fields differ")
    inputs = {str(config_path): expected_config}

    def read(value: object, expected: str | None = None) -> bytes:
        path = _path(value)
        raw = read_regular_file(path, max_bytes=128 * 1024 * 1024)
        digest = sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("Occurrence audit input differs from its trusted pin")
        prior = inputs.get(str(path))
        if prior is not None and prior != digest:
            raise ValueError("Occurrence audit input changed while capturing")
        inputs[str(path)] = digest
        return raw

    manifest_sha = _digest(config["source_manifest_sha256"])
    manifest = read(config["source_manifest"], manifest_sha)
    frame = declare_source_frame(manifest, manifest_sha)
    policy = read(config["policy"])
    query_manifest_sha = _digest(config["query_manifest_sha256"])
    query_manifest = read(config["query_manifest"], query_manifest_sha)
    query_sha = _digest(config["query_sha256"])
    query = assess_query_membership(
        policy=policy,
        source_manifest=query_manifest,
        trusted_manifest_sha256=query_manifest_sha,
        trusted_query_sha256=query_sha,
        load_query=lambda: read(config["query"], query_sha),
        reviewer_records=records,
        verify_reviewer=verify_reviewer,
    )
    boundary_root = _path(config["boundary_root"])
    authority_id = config["boundary_authority_id"]
    if not isinstance(authority_id, str):
        raise ValueError("Boundary authority identity is missing")
    boundary = CountryBoundary.capture(boundary_root, authority_id)
    boundary.assert_unchanged()
    captures = config["captures"]
    if not isinstance(captures, list) or not captures:
        raise ValueError("At least one pinned public capture is required")
    indexed: dict[int, tuple[bytes, str, Path]] = {}
    for capture in captures:
        if not isinstance(capture, dict) or set(capture) != {
            "receipt",
            "receipt_sha256",
            "responses",
        }:
            raise ValueError("Public capture declaration is malformed")
        pin = _digest(capture["receipt_sha256"])
        raw = read(capture["receipt"], pin)
        directory = _path(capture["responses"])
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Public response root is not an ordinary directory")
        receipt_document = decode_neotoma_source(raw)
        entries = receipt_document.get("results")
        if not isinstance(entries, list):
            raise ValueError("Public capture source roster is missing")
        for entry in entries:
            if (
                not isinstance(entry, dict)
                or type(entry.get("dataset_id")) is not int
                or entry["dataset_id"] <= 0
            ):
                raise ValueError("Public capture dataset identity is malformed")
            identity = entry["dataset_id"]
            if identity in indexed:
                raise ValueError("Public capture dataset identity is duplicated")
            indexed[identity] = (raw, pin, directory)
    if set(indexed) != {item.dataset_id for item in frame.occurrences}:
        raise ValueError(
            "Public capture coverage differs from the declared source frame"
        )
    loads: list[int] = []
    scopes = []
    for item in frame.occurrences:
        receipt, pin, directory = indexed[item.dataset_id]

        def load(identity: int, *, source_directory: Path = directory) -> bytes:
            loads.append(identity)
            return read(str(source_directory / f"{identity}.json"))

        scopes.append(
            assess_public_scopes(
                manifest,
                manifest_sha,
                item.dataset_id,
                policy=policy,
                capture_receipt=receipt,
                trusted_capture_sha256=pin,
                load_public_response=load,
                reviewer_records=records,
                verify_reviewer=verify_reviewer,
                boundary=boundary,
            )
        )
    boundary.assert_unchanged()
    withheld = {item.dataset_id for item in scopes if item.metadata is None}
    if withheld & set(loads):
        # An explicit restriction may be discovered only after a public response
        # is examined. Unavailable responses, however, must never be opened.
        unavailable = {
            item.dataset_id for item in scopes if item.metadata_status == "unavailable"
        }
        if unavailable & set(loads):
            raise ValueError("An unavailable source response was opened")
    transaction = SourceTransaction(
        manifest, manifest_sha, tuple(scopes), query, boundary, inputs, tuple(loads)
    )
    transaction.assert_unchanged()
    return transaction
