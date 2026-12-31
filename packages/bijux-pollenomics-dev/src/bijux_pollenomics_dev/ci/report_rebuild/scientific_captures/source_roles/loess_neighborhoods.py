"""Keep historical LOESS execution distinct from current interpolation-domain, mask and rank refusals."""

from __future__ import annotations

import hashlib
from pathlib import Path

from bijux_pollenomics.core.filesystem import BoundedInputTree

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

SOURCE = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/loess.py"
HISTORICAL = {
    "bytes": 5972,
    "sha256": "3c631b0c5877801b477c6bfec32773b7f60b5058946f5ff56aebf51de2a8ecf4",
}
CAPTURE = "data/method-certification/author-optimizer-diagnostic-source-capture"
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
LOGICAL = "executions/optimizer-diagnostics/first-party-inputs/" + SOURCE
_MAX_BYTES = 7152

_REPLACEMENTS = (
    (
        b'        if not self.vertices[0] <= domain[0] < domain[1] <= self.vertices[-1]:\n            raise ValidationError("LOESS domain extends beyond interpolation vertices")\n',
        b"",
    ),
    (
        b'        """Evaluate unmasked queries within the domain; return NaN outside it."""\n        if np.ma.is_masked(x):\n            raise ValidationError("LOESS does not admit masked prediction queries")\n',
        b'        """Evaluate within the fitted R model domain; return NaN outside it."""\n',
    ),
    (
        b'        This implementation is intentionally limited to the exact one-predictor,\n        degree-two use case needed by LRA.  It uses split vertices, tricube\n        weights, column-equilibrated least squares, and local first derivatives.\n        Masked values are refused before conversion. Every vertex requires at\n        least three positive-weight observations and rank three under the\n        equilibrated solver\'s relative cutoff, 100 times binary64 epsilon.\n        Unsupported fits raise ValidationError; no degree or span fallback is\n        applied, including when native R returns a warning-bearing pseudoinverse.\n        """\n        if np.ma.is_masked(x) or np.ma.is_masked(y):\n            raise ValidationError(\n                "LOESS does not admit masked predictor/response pairs"\n            )\n',
        b'        This implementation is intentionally limited to the exact one-predictor,\n        degree-two use case needed by LRA.  It uses split vertices, tricube\n        weights, column-equilibrated least squares, and local first derivatives.\n        """\n',
    ),
    (
        b'            if np.count_nonzero(square_root_weights > 0) < 3:\n                raise ValidationError(\n                    "LOESS quadratic requires three positive-weight observations"\n                )\n',
        b"",
    ),
    (
        b'            coefficients, _, rank, _ = lstsq(\n                design / norms,\n                square_root_weights * y_values[selected],\n                cond=100 * np.finfo(float).eps,\n                lapack_driver="gelsd",\n            )\n            if rank != 3:\n                raise ValidationError(\n                    "LOESS quadratic neighbourhood has deficient rank"\n                )\n            beta = coefficients / norms\n',
        b'            beta = (\n                lstsq(\n                    design / norms,\n                    square_root_weights * y_values[selected],\n                    cond=100 * np.finfo(float).eps,\n                    lapack_driver="gelsd",\n                )[0]\n                / norms\n            )\n',
    ),
)


def loess_neighborhoods_match(captured: bytes, current: bytes) -> bool:
    """Reconstruct every historical byte by reversing only reviewed refusals."""
    if (
        len(captured) != HISTORICAL["bytes"]
        or hashlib.sha256(captured).hexdigest() != HISTORICAL["sha256"]
    ):
        return False
    for inserted, original in _REPLACEMENTS:
        if current.count(inserted) != 1:
            return False
        current = current.replace(inserted, original, 1)
    return current == captured


def validated_loess_neighborhoods(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject | None:
    """Qualify exact current refusals without rewriting retained native epochs."""
    path = _regular_confined_file(repository, SOURCE, "current LOESS owner")
    try:
        with BoundedInputTree(
            path.parent, max_bytes=_MAX_BYTES, max_files=1, selected=path.name
        ) as inputs:
            current = inputs.read(path)
            if (
                len(current) == historical["bytes"]
                and hashlib.sha256(current).hexdigest() == historical["sha256"]
            ):
                return None
            if (
                repository != repository.resolve()
                or source_buffer.repository != repository
                or source_buffer.prefix != CAPTURE
                or source_buffer.descriptor.capture.get("sha256") != CAPTURE_SHA256
                or historical != {"path": SOURCE, **HISTORICAL}
                or logical != LOGICAL
                or logical not in source_buffer.detached
                or source_buffer.descriptor.members.get(logical) != HISTORICAL
                or [
                    path
                    for group in source_buffer.descriptor.groups
                    for original, path in group["resolved_paths"]
                    if original == logical
                ]
                != [SOURCE]
            ):
                raise ReportRebuildError("LOESS neighborhood capture binding differs")
            source_buffer.fresh()
            captured = source_buffer.read_source(logical)
            if not loess_neighborhoods_match(captured, current):
                raise ReportRebuildError(
                    "LOESS source differs beyond reviewed interpolation and fit refusals"
                )
            source_buffer.fresh()
            inputs.validate()
    except (OSError, ValueError) as error:
        raise ReportRebuildError(
            "LOESS current source is not stable and bounded"
        ) from error
    return {
        "path": SOURCE,
        "classification": "loess_mask_and_rank_refusals",
        "original_member": logical,
        "original_bytes": HISTORICAL["bytes"],
        "original_sha256": HISTORICAL["sha256"],
        "whole_old_module_reconstructed": True,
        "all_other_old_source_bytes_exact": True,
        "current_regular_single_link_and_stable": True,
        "historical_numeric_outputs_regenerated": False,
        "historical_native_software_equal_current_claimed": False,
        "scope": "Current out-of-vertex domains, masked fits/queries and deficient local fits refuse explicitly. No degree/span fallback is introduced. Unchanged admitted solver expressions reconstruct the complete historical module after reversing only the reviewed contract/refusal spans. Historical native outputs remain dated evidence; current supported fits and native-R warnings require separate numerical qualification.",
    }
