"""Execution cannot renew source permissions from serialized records or changed inputs."""

from hashlib import sha256
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution import (
    source_preparation as module,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.native_reference import (
    NativeReference,
)

from .test_observed_workers import ROOT, inputs


def test_explicit_loaded_source_owners_are_bound_to_candidate() -> None:
    pins = module.source_owner_pins(ROOT)
    assert len(pins) == 11
    assert all(sha256(Path(name).read_bytes()).hexdigest() == pin for name, pin in pins)


def test_substituted_source_entry_point_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(module, "collect_profile_inputs", module.source_owner_pins)
    with pytest.raises(ValueError, match="substituted callable"):
        module.source_owner_pins(ROOT)


def test_effective_authority_is_rechecked_before_reusing_prepared_jobs(
    tmp_path: Path,
) -> None:
    _, frame = inputs()
    authority = tmp_path / "authority.json"
    authority.write_bytes(b'{"decision":"allow"}')
    prepared = module.PreparedObservations(
        frame,
        NativeReference("", "", "", (), (), (), (), ()),
        (),
        b"{}",
        b"{}",
        ((str(authority), sha256(authority.read_bytes()).hexdigest()),),
    )
    prepared.assert_unchanged()
    authority.write_bytes(b'{"decision":"deny"}')
    with pytest.raises(ValueError, match="effective authority changed"):
        prepared.assert_unchanged()


def test_prepared_cached_jobs_recheck_observed_runtime_without_worker_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.observed_workers import (
        prepare_observed_jobs,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
        profiles,
    )

    counts, frame = inputs()
    prepared = module.PreparedObservations(
        frame,
        NativeReference("", "", "", (), (), (), (), ()),
        prepare_observed_jobs(counts, frame, ROOT),
        b"{}",
        b"{}",
        (),
    )
    prepared.assert_unchanged()
    monkeypatch.setitem(profiles.CLASS_REASONS, "controlled_helper_change", "changed")
    with pytest.raises(ValueError, match="observed producer changed"):
        prepared.assert_unchanged()


def test_prepared_jobs_reject_substituted_inventory_callable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, frame = inputs()
    prepared = module.PreparedObservations(
        frame,
        NativeReference("", "", "", (), (), (), (), ()),
        (),
        b"{}",
        b"{}",
        (),
    )
    monkeypatch.setattr(module, "producer_inventory", lambda _: ())
    with pytest.raises(ValueError, match="foreign callable owner"):
        prepared.assert_unchanged()
