"""Prepare national observation jobs only through fresh source-use assessment."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...swedish_source_use.neotoma_json import native_json_text
from ..observed_profiles.chronology_access import collect_profile_inputs
from .native_reference import NativeReference, read_native_reference
from .observed_workers import ObservedJob, prepare_observed_jobs, producer_inventory
from .planning import (
    RegisteredFrame,
    read_registered_frame,
    reconcile_native_frame,
)


def source_owner_pins(repository: Path) -> tuple[tuple[str, str], ...]:
    """Record fixed loaded source owners, including the actual imported entry points."""
    root = repository.resolve(strict=True)
    dev = root / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev"
    core = root / "packages/bijux-pollenomics/src/bijux_pollenomics"
    relative = "source_completion/pollen_reconstruction/"
    owners = (
        (
            "bijux_pollenomics_dev",
            dev,
            relative + "national_execution/source_preparation.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            relative + "national_execution/native_reference.py",
        ),
        ("bijux_pollenomics_dev", dev, relative + "national_execution/planning.py"),
        (
            "bijux_pollenomics_dev",
            dev,
            relative + "observed_profiles/chronology_access.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            "source_completion/pollen_count_balance/source.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            "source_completion/pollen_count_balance/licensed_native.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            "source_completion/swedish_source_use/neotoma_public.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            "source_completion/swedish_source_use/neotoma_chronology.py",
        ),
        (
            "bijux_pollenomics_dev",
            dev,
            "source_completion/swedish_source_use/neotoma_json.py",
        ),
        ("bijux_pollenomics", core, "evidence/source_use/materialization.py"),
        ("bijux_pollenomics", core, "collection/sources/neotoma/source_evidence.py"),
    )
    pins = {}
    for package, prefix, name in owners:
        module = import_module(
            package + "." + name.removesuffix(".py").replace("/", ".")
        )
        expected = (prefix / name).resolve(strict=True)
        if module.__file__ is None or Path(module.__file__).resolve() != expected:
            raise ValueError("National source adapter belongs to a foreign owner")
        pins[str(expected)] = sha256(
            read_regular_file(expected, max_bytes=4 * 1024 * 1024)
        ).hexdigest()
    for function, function_name, name in (
        (
            collect_profile_inputs,
            "collect_profile_inputs",
            relative + "observed_profiles/chronology_access.py",
        ),
        (
            read_native_reference,
            "read_native_reference",
            relative + "national_execution/native_reference.py",
        ),
        (
            read_registered_frame,
            "read_registered_frame",
            relative + "national_execution/planning.py",
        ),
    ):
        module = import_module(
            "bijux_pollenomics_dev." + name.removesuffix(".py").replace("/", ".")
        )
        if function is not getattr(module, function_name):
            raise ValueError("National source entry point has a substituted callable")
        if Path(function.__code__.co_filename).resolve() != (dev / name).resolve(
            strict=True
        ):
            raise ValueError("National source entry point has a foreign owner")
    return tuple(sorted(pins.items()))


@dataclass(frozen=True, slots=True)
class SourceSettings:
    """Captured source locations and trusted register and capture identities."""

    raw_root: Path
    normalized_root: Path
    register: Path
    register_sha256: str
    retained_screen: Path
    policy: Path
    capture_receipt: Path
    trusted_capture_sha256: str
    public_responses: Path
    historical_records: Path | None = None


@dataclass(frozen=True, slots=True)
class PreparedObservations:
    """One assessed transaction; persisted bytes do not renew its permissions."""

    frame: RegisteredFrame
    native: NativeReference
    jobs: tuple[ObservedJob, ...]
    chronology_bytes: bytes
    authority_bytes: bytes
    input_pins: tuple[tuple[str, str], ...]

    def assert_unchanged(self) -> None:
        """Refuse changed inputs before using checkpoints or releasing products."""
        for name, expected in self.input_pins:
            content = read_regular_file(Path(name), max_bytes=512 * 1024 * 1024)
            if sha256(content).hexdigest() != expected:
                raise ValueError("National source or effective authority changed")
        owner = import_module(__package__ + ".observed_workers")
        if producer_inventory is not owner.producer_inventory:
            raise ValueError("National observed inventory has a foreign callable owner")
        inventories = {
            repository: producer_inventory(Path(repository))
            for repository in {job.repository for job in self.jobs}
        }
        if any(job.producer_pins != inventories[job.repository] for job in self.jobs):
            raise ValueError("National observed producer changed after preparation")


def _input_pins(
    settings: SourceSettings, counts: dict[str, Any]
) -> tuple[tuple[str, str], ...]:
    roots = {
        "raw": settings.raw_root,
        "normalized": settings.normalized_root,
        "selected_owner": settings.raw_root.parent,
    }
    pins = {
        str((roots[row["authority"]] / row["path"]).absolute()): row["sha256"]
        for row in counts["source_inputs"]
    }
    pins.update(counts["source_use"]["authority_input_sha256"])
    pins[str(settings.register.absolute())] = counts["register_sha256"]
    pins[str(settings.retained_screen.absolute())] = counts["retained_screen_sha256"]
    return tuple(sorted(pins.items()))


def prepare_observations(
    repository: Path,
    settings: SourceSettings,
    *,
    reviewer_records: Sequence[DecisionRecord] = (),
    reviewer_context: Mapping[str, str] | None = None,
    verify_reviewer: DecisionVerifier | None = None,
) -> PreparedObservations:
    """Read validated sources and independently compare owners before computation.

    No caller-supplied native evidence, counts, cached permissions or source
    roster can replace the maintained source and licence adapters. Each call
    reassesses the named observed-profile purpose in one frozen decision
    context. These permissions do not authorize public release or model fits.
    """
    records = tuple(reviewer_records)
    context = dict(reviewer_context or {})
    code_pins = source_owner_pins(repository)
    capture = read_regular_file(settings.capture_receipt, max_bytes=128 * 1024 * 1024)
    frame = read_registered_frame(
        settings.register, expected_sha256=settings.register_sha256
    )
    native = read_native_reference(
        settings.raw_root,
        settings.normalized_root,
        scope_capture=capture,
        trusted_scope_sha256=settings.trusted_capture_sha256,
        register_sha256=settings.register_sha256,
    )
    if not reconcile_native_frame(native, frame)["equal"]:
        raise ValueError(
            "National register does not conserve independently read owners"
        )
    counts, chronology = collect_profile_inputs(
        settings.raw_root,
        settings.normalized_root,
        settings.register,
        settings.register_sha256,
        settings.retained_screen,
        policy=settings.policy,
        capture_receipt=settings.capture_receipt,
        trusted_capture_sha256=settings.trusted_capture_sha256,
        public_responses=settings.public_responses,
        historical_records=settings.historical_records,
        reviewer_records=records,
        reviewer_context=context,
        verify_reviewer=verify_reviewer,
        include_model_rosters=True,
    )
    jobs = prepare_observed_jobs(counts, frame, repository)
    producer_files = {
        str(repository.resolve(strict=True) / name): digest
        for job in jobs
        for name, digest in job.producer_pins
        if not name.startswith("runtime:")
    }
    result = PreparedObservations(
        frame,
        native,
        jobs,
        native_json_text(chronology).encode(),
        native_json_text(counts["source_use"]).encode(),
        tuple(
            sorted(
                {
                    **dict(_input_pins(settings, counts)),
                    **dict(code_pins),
                    **producer_files,
                }.items()
            )
        ),
    )
    result.assert_unchanged()
    if source_owner_pins(repository) != code_pins:
        raise ValueError("National source adapter changed during preparation")
    return result
