"""Bind a prospective residual-reporting change to the retained Linux runner."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

RUNNER = "packages/bijux-pollenomics-lra/tests/reference/lra_oracle/run_live_r.py"
CAPTURE_PREFIX = "data/method-certification/linux-r-source-capture"
CAPTURE_SHA256 = "fa6e9a4fa9c12013a04cc461fef52d0fd54044d517e132e802a9c176def2a913"
ORIGINAL = (11553, "db0938b2b5652fccac545d308a324fe2cdd70eea3eef687e7142003a9544e849")
POSTIMAGE = (11915, "adb750c42fc65b811d84475ec5e127b7d81211e1c0d4a9266eea5a42d2c3c015")
OLD_BLOCK = b'                if approximate.any():\n                    np.testing.assert_allclose(\n                        actual[approximate],\n                        expected[approximate],\n                        rtol=case.rtol,\n                        atol=case.atol,\n                        equal_nan=True,\n                    )\n                finite = np.isfinite(actual) & np.isfinite(case.expected)\n                errors = np.abs(actual[finite] - case.expected[finite])\n                case_result["max_abs_error"] = (\n                    float(errors.max()) if errors.size else 0.0\n                )\n'
NEW_BLOCK = b'                with np.errstate(over="ignore", invalid="ignore"):\n                    if approximate.any():\n                        np.testing.assert_allclose(\n                            actual[approximate],\n                            expected[approximate],\n                            rtol=case.rtol,\n                            atol=case.atol,\n                            equal_nan=True,\n                        )\n                    finite = np.isfinite(actual) & np.isfinite(case.expected)\n                    errors = np.abs(actual[finite] - case.expected[finite])\n                if not np.isfinite(errors).all():\n                    raise AssertionError(\n                        "finite-pair absolute error exceeds binary64 range"\n                    )\n                case_result["finite_pairs"] = int(finite.sum())\n                case_result["max_abs_error"] = (\n                    float(errors.max()) if errors.size else None\n                )\n'


def runner_residual_matches(historical: bytes, current: bytes) -> bool:
    """Require both exact images and restore every captured runner byte."""
    return (
        (len(historical), hashlib.sha256(historical).hexdigest()) == ORIGINAL
        and (len(current), hashlib.sha256(current).hexdigest()) == POSTIMAGE
        and current.count(NEW_BLOCK) == 1
        and current.replace(NEW_BLOCK, OLD_BLOCK, 1) == historical
    )


def validated_live_oracle_residual_source(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Authenticate one captured runner and the bounded prospective postimage."""
    expected = {"bytes": ORIGINAL[0], "sha256": ORIGINAL[1]}
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.prefix != CAPTURE_PREFIX
        or source_buffer.descriptor.capture.get("sha256") != CAPTURE_SHA256
        or historical != {"path": RUNNER, **expected}
        or type(historical.get("bytes")) is not int
        or logical != "source/" + RUNNER
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != expected
        or [
            path
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [RUNNER]
    ):
        raise ReportRebuildError("Live oracle runner capture binding differs")
    source_buffer.fresh()
    old = source_buffer.read_source(logical)
    current_file = _regular_confined_file(
        repository, RUNNER, "current live oracle runner"
    )
    before = current_file.stat()
    if before.st_nlink != 1 or not 0 < before.st_size <= 128 * 1024:
        raise ReportRebuildError("Live oracle runner is linked or unbounded")
    current = current_file.read_bytes()
    if not runner_residual_matches(old, current):
        raise ReportRebuildError("Live oracle runner differs beyond residual reporting")
    source_buffer.fresh()
    after_file = _regular_confined_file(
        repository, RUNNER, "current live oracle runner"
    )
    after = after_file.stat()
    fields = (
        "st_dev",
        "st_ino",
        "st_mode",
        "st_nlink",
        "st_size",
        "st_mtime_ns",
        "st_ctime_ns",
    )
    if (
        any(getattr(before, field) != getattr(after, field) for field in fields)
        or after_file.read_bytes() != current
    ):
        raise ReportRebuildError("Live oracle runner changed during correspondence")
    return {
        "path": RUNNER,
        "classification": "live_oracle_residual_reporting_extension",
        "original_member": logical,
        "original_sha256": ORIGINAL[1],
        "original_bytes": ORIGINAL[0],
        "whole_old_module_reconstructed": True,
        "current_regular_single_link_and_stable": True,
        "current_zero_finite_pair_reporting_changed": True,
        "current_unrepresentable_finite_residual_refused": True,
        "historical_execution_performed_by_reconstruction": False,
        "historical_outputs_regenerated": False,
        "historical_native_outputs_equal_current_claimed": False,
    }
