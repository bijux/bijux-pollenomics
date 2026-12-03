"""Bind exact token-parser extensions without equating current and native values."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule
from .native_reference_transport import native_reference_transport_extension_matches

_REFERENCE_VECTOR_IDENTITIES = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/live_reference_comparison.py": (
        12289,
        "8e725129e23f92c594084116c0d2a5e282af9fb71048b28ea58adac3f2e460d2",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/reference_replay.py": (
        12286,
        "09414776bf42a8ae475e55d84a8874ba8afdc83523b845fd11ec4944cbdaf1fa",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/retained_reference/comparison.py": (
        12359,
        "3dce275e685e0b868bf54f3b3fece648fc0be28089fafe46739f8c0e9844c3f5",
    ),
}

_REFERENCE_VECTOR_SPANS = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/live_reference_comparison.py": (
        (b"", b"    numeric_vector_values,\n"),
        (
            b'    return pd.to_numeric(\n        data["value"].replace({"NaN": np.nan, "NA": np.nan}), errors="raise"\n    ).to_numpy(float)\n',
            b'    return numeric_vector_values(data["value"])\n',
        ),
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/reference_replay.py": (
        (
            b"",
            b'\n\ndef numeric_vector_values(values: pd.Series) -> np.ndarray:\n    """Validate the established R lexical contract, then round original decimals."""\n    # Pandas\' numeric conversion can lose binary64 precision. Retain its\n    # existing refusals (including underscores and overflow) as validation,\n    # and obtain correctly rounded values from the original CSV tokens.\n    normalized = values.mask(values.isin(["NaN", "NA"]), np.nan)\n    pd.to_numeric(normalized, errors="raise")\n    return np.fromiter(\n        (np.nan if value in ("NaN", "NA", "") else float(value) for value in values),\n        dtype=float,\n        count=len(values),\n    )\n',
        ),
        (
            b'                else pd.to_numeric(\n                    raw["value"].replace({"NaN": np.nan, "NA": np.nan}), errors="raise"\n                ).to_numpy(float)\n',
            b'                else numeric_vector_values(raw["value"])\n',
        ),
        (
            b'            actual = pd.read_csv(bundle / "source-domains" / f"{case.id}-R.csv")[\n                "value"\n            ].to_numpy(float)\n',
            b'            raw = pd.read_csv(\n                bundle / "source-domains" / f"{case.id}-R.csv",\n                dtype=str,\n                keep_default_na=False,\n            )\n            actual = numeric_vector_values(raw["value"])\n',
        ),
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/retained_reference/comparison.py": (
        (b"", b"    numeric_vector_values,\n"),
        (
            b'    return pd.to_numeric(\n        raw["value"].replace({"NaN": np.nan, "NA": np.nan}), errors="raise"\n    ).to_numpy(float)\n',
            b'    return numeric_vector_values(raw["value"])\n',
        ),
    ),
}

_REFERENCE_REPLAY = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
    "lra_validation/reference_replay.py"
)
_NUMERIC_ADMISSION_EXTENSION = (
    b"    for token in values:\n"
    b'        if token in ("NaN", "NA", ""):\n'
    b"            continue\n"
    b"        stripped = token.strip()\n"
    b'        if re.fullmatch(r"[+-]?[0-9]+", stripped):\n'
    b"            integer = int(stripped)\n"
    b"            if not -(2**63) <= integer <= 2**64 - 1:\n"
    b'                raise ValueError("R integer token exceeds supported range")\n'
    b'        if np.isinf(float(token)) and token.lstrip("+-").casefold() not in {\n'
    b'            "inf",\n'
    b'            "infinity",\n'
    b"        }:\n"
    b'            raise ValueError("R numeric token overflows binary64")\n'
)
_LEGACY_REPLAY_SPANS = _REFERENCE_VECTOR_SPANS[_REFERENCE_REPLAY]
_parser_previous, _parser_inserted = _LEGACY_REPLAY_SPANS[0]
_parser_inserted = _parser_inserted.replace(
    b'    """Validate the established R lexical contract, then round original decimals."""\n'
    b"    # Pandas' numeric conversion can lose binary64 precision. Retain its\n"
    b"    # existing refusals (including underscores and overflow) as validation,\n"
    b"    # and obtain correctly rounded values from the original CSV tokens.\n",
    b'    """Validate R vector tokens and round original decimals to binary64."""\n'
    b"    # Pandas validates the lexical grammar, which can vary with its version.\n"
    b"    # Additional checks refuse out-of-range integer-form tokens and conversions to\n"
    b"    # infinity from non-infinity tokens; original decimals determine rounding.\n",
)
_numeric_validation = b'    pd.to_numeric(normalized, errors="raise")\n'
_REFERENCE_VECTOR_SPANS[_REFERENCE_REPLAY] = (
    (
        _parser_previous,
        _parser_inserted.replace(
            _numeric_validation, _numeric_validation + _NUMERIC_ADMISSION_EXTENSION
        ),
    ),
    *_LEGACY_REPLAY_SPANS[1:],
)
_CURRENT_REPLAY_SPANS = _REFERENCE_VECTOR_SPANS[_REFERENCE_REPLAY]

REFERENCE_VECTOR_PRECISION_SOURCES = frozenset(_REFERENCE_VECTOR_IDENTITIES)

_RETAINED_COMPARISON = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
    "lra_validation/retained_reference/comparison.py"
)
_WORKSPACE_POSTIMAGE = (
    12261,
    "d58c7d40dbcec8a88e51d04eebdf33f45ce87b4308be1e827883ac7a361bedcb",
)
_WORKSPACE_RUNTIME_ANCHOR = (
    b'            for name in (\n                "bijux-pollenomics-dev",\n'
)
_WORKSPACE_RUNTIME_PREIMAGE = (
    b'            for name in (\n                "bijux-pollenomics-repository",\n'
    b'                "bijux-pollenomics-dev",\n'
)

_REPLAY_IDENTITY_POSTIMAGE = (
    16672,
    "d7ee110586b0bb1a97fa3484c4e39bda2dc410cbe37727f93f33da3ddbd98093",
)
_REPLAY_IDENTITY_PREIMAGE = (
    13465,
    "eeb269bd6c16e2c916d1664886a2f18a3937e4d5e13aa60771279509e572d717",
)


def _replay_identity_postimage(name: str, current: bytes) -> bool:
    return (
        name == _REFERENCE_REPLAY
        and len(current) == _REPLAY_IDENTITY_POSTIMAGE[0]
        and hashlib.sha256(current).hexdigest() == _REPLAY_IDENTITY_POSTIMAGE[1]
    )


def _restore_replay_identity_preimage(current: bytes) -> bytes | None:
    start = b"\n\ndef _require_installed_engine_sources("
    end = b"\n\ndef _replay_source_hashes("
    calls = (
        b"    _require_installed_engine_sources(repository)\n"
        b"    _require_loaded_oracle_sources(repository)\n"
    )
    scope = (
        b'        "runtime_source_identity_scope": (\n'
        b'            "before-and-after on-disk source and engine/oracle module path checks; "\n'
        b'            "loaded code and bytecode caches are not attested; capture is not atomic"\n'
        b"        ),\n"
    )
    if any(current.count(part) != 1 for part in (start, end, calls, scope)):
        return None
    begin, finish = current.index(start), current.index(end)
    if begin >= finish:
        return None
    restored = (
        (current[:begin] + current[finish:])
        .replace(calls, b"", 1)
        .replace(scope, b"", 1)
    )
    if (
        len(restored),
        hashlib.sha256(restored).hexdigest(),
    ) != _REPLAY_IDENTITY_PREIMAGE:
        return None
    return restored


_REFERENCE_VECTOR_CAPTURES = {
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        "executions/optimizer-diagnostics/first-party-inputs/",
    ),
    "data/method-certification/linux-r-source-capture": (
        "fa6e9a4fa9c12013a04cc461fef52d0fd54044d517e132e802a9c176def2a913",
        "source/",
    ),
}


def _workspace_postimage(name: str, current: bytes) -> bool:
    return (
        name == _RETAINED_COMPARISON
        and len(current) == _WORKSPACE_POSTIMAGE[0]
        and hashlib.sha256(current).hexdigest() == _WORKSPACE_POSTIMAGE[1]
    )


def reference_vector_precision_matches(
    name: str, historical: bytes, current: bytes
) -> bool:
    """Reconstruct the captured bytes without asserting historical execution."""
    identity = _REFERENCE_VECTOR_IDENTITIES.get(name)
    spans = _REFERENCE_VECTOR_SPANS.get(name)
    if (
        identity is None
        or spans is None
        or len(historical) != identity[0]
        or hashlib.sha256(historical).hexdigest() != identity[1]
        or not 0 < len(current) <= 128 * 1024
    ):
        return False
    restored = current
    if _replay_identity_postimage(name, current):
        preimage = _restore_replay_identity_preimage(current)
        if preimage is None:
            return False
        restored = preimage
    if _workspace_postimage(name, current):
        if restored.count(_WORKSPACE_RUNTIME_ANCHOR) != 1:
            return False
        restored = restored.replace(
            _WORKSPACE_RUNTIME_ANCHOR, _WORKSPACE_RUNTIME_PREIMAGE, 1
        )
    if (
        name == _REFERENCE_REPLAY
        and spans == _CURRENT_REPLAY_SPANS
        and restored.count(_NUMERIC_ADMISSION_EXTENSION) == 0
    ):
        spans = _LEGACY_REPLAY_SPANS
    for previous, inserted in spans:
        if restored.count(inserted) != 1:
            return False
        restored = restored.replace(inserted, previous, 1)
    if restored == historical:
        return True
    return native_reference_transport_extension_matches(name, historical, restored)


def validated_reference_vector_precision_source(
    repository: Path,
    historical: JsonObject,
    logical: str,
    source_buffer: SourceCapsule,
) -> JsonObject:
    """Authenticate three exact parser paths in their two frozen source contexts."""
    name = historical.get("path")
    identity = _REFERENCE_VECTOR_IDENTITIES.get(name) if isinstance(name, str) else None
    context = _REFERENCE_VECTOR_CAPTURES.get(source_buffer.prefix)
    if identity is None or context is None or not isinstance(name, str):
        raise ReportRebuildError("Reference vector source is outside its fixed scope")
    expected = {"bytes": identity[0], "sha256": identity[1]}
    if (
        repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.descriptor.capture.get("sha256") != context[0]
        or set(historical) != {"path", "bytes", "sha256"}
        or type(historical.get("bytes")) is not int
        or historical != {"path": name, **expected}
        or logical != context[1] + name
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != expected
        or [
            path
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [name]
    ):
        raise ReportRebuildError("Reference vector source member binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    current_file = _regular_confined_file(
        repository, name, "current reference vector reader"
    )
    before = current_file.stat()
    if before.st_nlink != 1 or not 0 < before.st_size <= 128 * 1024:
        raise ReportRebuildError(
            "Current reference vector reader is linked or unbounded"
        )
    current = current_file.read_bytes()
    if not reference_vector_precision_matches(name, captured, current):
        raise ReportRebuildError(
            "Reference vector source differs beyond reviewed changes"
        )
    source_buffer.fresh()
    again = _regular_confined_file(repository, name, "current reference vector reader")
    after = again.stat()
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
        or again.read_bytes() != current
    ):
        raise ReportRebuildError(
            "Reference vector source changed during correspondence"
        )
    return {
        "path": name,
        "classification": "finite_reference_vector_precision_extension",
        "original_member": logical,
        "original_sha256": identity[1],
        "original_bytes": identity[0],
        "whole_old_module_reconstructed": True,
        "current_regular_single_link_and_stable": True,
        "current_numeric_parser_changes_binary64_coordinates": True,
        "current_csv_token_lexical_controls_required": True,
        "current_root_distribution_runtime_entry_removed": _workspace_postimage(
            name, current
        ),
        "current_replay_engine_identity_guard_added": _replay_identity_postimage(
            name, current
        ),
        "historical_runtime_executed_by_reconstruction": False,
        "historical_native_outputs_equal_current_claimed": False,
        "historical_outputs_regenerated": False,
    }
