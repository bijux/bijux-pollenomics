"""Keep captured Swedish calculations distinct from current scalar admission."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_PREFIX = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/"
HISTORICAL = {
    _PREFIX + "swedish_parameter_transfer/comparison.py": {
        "bytes": 4532,
        "sha256": "aa9f76f1803c2caa33e6fd4876a4ee8579cb3aa55ef93f6e28978ce985c8b04e",
    },
    _PREFIX + "swedish_parameter_transfer/sources.py": {
        "bytes": 2716,
        "sha256": "3fa49872686f9bd13445cf99d0ccc34572eeee957e7bd61ca554a7fe20ce7e16",
    },
}
SOURCES = frozenset(HISTORICAL)
CAPTURES = {
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        "executions/optimizer-diagnostics/first-party-inputs/",
    ),
    "data/method-certification/author-radius-source-capture": (
        "e7d813c70f4a15befd4d99cd5ca02aa062075cad5e28081aed9aa28ec56b7e41",
        "executions/radius-forward/first-party-inputs/",
    ),
    "data/method-certification/constrained-author-source-capture": (
        "fa46f5757af2acfb647f82162314b11c5e9401fbd7ecdbff585b70a687b9080c",
        "executions/complete-constrained/first-party-inputs/",
    ),
}
_SPANS = {
    _PREFIX + "swedish_parameter_transfer/comparison.py": (
        (
            b'        if not isinstance(lower, (int, float)) or not isinstance(upper, (int, float)):\n            raise ValueError("Conditional window boundaries must be numeric")\n',
            b'        if (\n            any(\n                isinstance(value, bool)\n                or not isinstance(value, (int, float))\n                or not math.isfinite(value)\n                for value in (lower, upper)\n            )\n            or lower >= upper\n        ):\n            raise ValueError(\n                "Conditional window boundaries must be finite, numeric and ordered"\n            )\n',
        ),
    ),
    _PREFIX + "swedish_parameter_transfer/sources.py": (
        (b"", b"import math\n"),
        (
            b"",
            b'    declared_edges = physical["age_window_edges_cal_bp"]\n    if not isinstance(declared_edges, list) or any(\n        isinstance(edge, bool)\n        or not isinstance(edge, (int, float))\n        or not math.isfinite(edge)\n        for edge in declared_edges\n    ):\n        raise ValueError(\n            "declared calendar BP windows must contain finite numeric edges"\n        )\n',
        ),
    ),
}


def swedish_comparison_admission_matches(
    name: str, historical: bytes, current: bytes
) -> bool:
    """Reverse only a reviewed refusal span and compare every historical byte."""
    identity = HISTORICAL.get(name)
    span = _SPANS.get(name)
    if (
        identity is None
        or span is None
        or len(historical) != identity["bytes"]
        or hashlib.sha256(historical).hexdigest() != identity["sha256"]
        or not 0 < len(current) <= 32768
    ):
        return False
    for old, inserted in span:
        if current.count(inserted) != 1:
            return False
        current = current.replace(inserted, old, 1)
    return current == historical


def validated_swedish_comparison_admission(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Qualify bounded input refusals without resealing historical native epochs."""
    name = historical.get("path")
    identity = HISTORICAL.get(name) if isinstance(name, str) else None
    capture = CAPTURES.get(source_buffer.prefix)
    if (
        not isinstance(name, str)
        or identity is None
        or capture is None
        or historical != {"path": name, **identity}
        or repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.descriptor.capture.get("sha256") != capture[0]
        or logical != capture[1] + name
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != identity
        or [
            path
            for group in source_buffer.descriptor.groups
            for original, path in group["resolved_paths"]
            if original == logical
        ]
        != [name]
    ):
        raise ReportRebuildError("Swedish comparison capture binding differs")
    expected = HISTORICAL[name]
    path = _regular_confined_file(repository, name, "current Swedish comparison")
    try:
        with BoundedInputTree(
            path.parent, max_bytes=32768, max_files=1, selected=path.name
        ) as inputs:
            current = inputs.read(path)
            source_buffer.fresh()
            captured = source_buffer.read_source(logical)
            if (
                len(captured) != expected["bytes"]
                or hashlib.sha256(captured).hexdigest() != expected["sha256"]
            ):
                raise ReportRebuildError("Swedish comparison historical member differs")
            if current == captured:
                result = None
            elif swedish_comparison_admission_matches(name, captured, current):
                result = {
                    "path": name,
                    "classification": "swedish_comparison_scalar_and_window_refusals",
                    "original_member": logical,
                    "original_bytes": expected["bytes"],
                    "original_sha256": expected["sha256"],
                    "whole_old_module_reconstructed": True,
                    "all_other_old_source_bytes_exact": True,
                    "current_regular_single_link_and_stable": True,
                    "historical_outputs_regenerated": False,
                    "historical_native_execution_equal_current_claimed": False,
                    "scope": "Only the reviewed numeric window or raw-edge refusal span is reversed. Current scalar and caller controls require separate qualification; no historical output, numerical, taxonomy or source-use equivalence is established.",
                }
            else:
                raise ReportRebuildError(
                    "Swedish comparison differs beyond reviewed admission guards"
                )
            source_buffer.fresh()
            inputs.validate()
    except (OSError, ValueError) as error:
        raise ReportRebuildError(
            "Swedish comparison current source is not stable and bounded"
        ) from error
    return result
