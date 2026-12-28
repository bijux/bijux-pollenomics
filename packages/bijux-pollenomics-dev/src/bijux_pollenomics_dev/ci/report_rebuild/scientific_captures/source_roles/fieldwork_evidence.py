"""Authenticate the retained fieldwork actors separately from current evidence rules."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.core.filesystem import read_regular_file

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

_ANALYSIS = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/"
_IDENTITIES: dict[str, tuple[tuple[int, str], tuple[int, str]]] = {
    "fieldwork/evidence_richness/candidates/__init__.py": (
        (3912, "128a580de1bc7d8be583a89b9e4943452c3406ca53f709c99ef08c66b5ab7cd5"),
        (3820, "8a9cff76d845bf15fd1343dcce0a71d7cb67cd67138498831d6233d680aab44b"),
    ),
    "fieldwork/evidence_richness/candidates/matching.py": (
        (5539, "a3df752cf8e483996e83c6f29b29624437f691b23d594de62f50a48a48d96bbb"),
        (5795, "bce395964e6070caae81a0a64be6a93267077d7c72db9303555070d76e60f01f"),
    ),
    "fieldwork/evidence_richness/candidates/pollen.py": (
        (11362, "cc53de291cd46bc1288e523ed9ecfd72e00770fdae5bf4089688a1a4c63ef52c"),
        (11475, "d62d49dfcbe1e758d394abd0dd75a7149ee7d8236a8393017a96f5a019c2d114"),
    ),
    "fieldwork/evidence_richness/candidates/registry.py": (
        (13546, "a627fb58bbf44e4695acf9eec4d40eccbe017bc854911b4e23c6360f0e0c26be"),
        (14341, "bbfcb40103f530557cf59128805479a29817826eef040a414ee20075b1177ff6"),
    ),
    "fieldwork/evidence_richness/candidates/uncertainty.py": (
        (2470, "034fa0c160d5d2f692e778781a8578d742352141f9991da33e68a3a38a40507a"),
        (3504, "4a4dbffca738473a86295dc10a487b77cb43bd43db2ff771adccc068cb68115c"),
    ),
    "fieldwork/evidence_richness/inputs.py": (
        (10232, "dd1c6a9df751e9343b22c611add7b10c5b4c642821676bfae7dc6cfdc9ef7845"),
        (16272, "10958604a41a7c222e71da5729f35079769e1c44b3f8cbc000466c455dd4f779"),
    ),
    "fieldwork/evidence_richness/methodology.py": (
        (17889, "91908afa0ba6d96237398dd81a486571bb297da386211afe92518b9ac4b623f6"),
        (17334, "a90540e8cf02ddb46bd50b0111a18622dcf30d4e49bc618a8c43b315895bc084"),
    ),
    "fieldwork/evidence_richness/models.py": (
        (11828, "47e49c71995701a4dbee90361e60d86b3efe3b145f9433b4a429cf9dbc9f01d6"),
        (12828, "c3d946e85000d0830b58899581fbbb416fddbb876b5233a2dca4c0cd099c5c3f"),
    ),
    "fieldwork/evidence_richness/scoring.py": (
        (9831, "ecd42c0b5f4c4527fb32533c5d36bf1728bbe94fa7d02483b2e6bd9a1b9d98dc"),
        (10212, "09f3d32be51c3f26b340fc60b5e66529198489769b88c338971b677bd3e8466e"),
    ),
    "fieldwork/evidence_richness/service/svar_report.py": (
        (3101, "4590b945b84cbbb09c095b08d21050f57c48134cc20279d9f4a69f3ea8dc0057"),
        (5898, "0302e8563b1b6c1e183b3b02d89f46846554c4bd3e5a28724a2271227c5081c5"),
    ),
    "fieldwork/evidence_richness/temporal.py": (
        (17359, "c25ed5682f8f511632cf99119493568c9c0f08d49063999eec2d9c922b5e2ad4"),
        (18648, "29e96b56774e6e06e1da81726808d496b10a1252cd3db51ef33f211df9a84468"),
    ),
    "review/fieldwork/lake_archaeology_sensitivity.py": (
        (12650, "d9b9b08d29cffbfa16f37dd6b0d328e244b0b01e796e9884f0540058d83101bd"),
        (15417, "018358062ce22698450f7fb80d6f9ed499b4de62a5f46c8605cc1eb84c80a975"),
    ),
    "review/fieldwork/lake_evidence_richness_packets/methodology.py": (
        (8880, "1b3deaf9a2ebd97a56dabf4a26f463b5436a6c75003e12c1311a5e28f369179b"),
        (12264, "f487e8ecac7967096e4dc1ed446f1351676b300c6e31d2a2081791ac0afb63f8"),
    ),
}
FIELDWORK_EVIDENCE_SOURCES = frozenset(_ANALYSIS + name for name in _IDENTITIES)


def _read_current(repository: Path, name: str) -> bytes:
    current = _regular_confined_file(repository, name, "current fieldwork source")
    if current.stat().st_nlink != 1:
        raise ReportRebuildError("Current fieldwork evidence actor requires one link")
    return read_regular_file(current, max_bytes=64 * 1024)


def validated_fieldwork_evidence_source(
    repository: Path, historical: JsonObject, logical: str, source_buffer: SourceCapsule
) -> JsonObject:
    """Bind the captured fieldwork actor and the exact current counterpart."""
    name = historical.get("path")
    if (
        not isinstance(name, str)
        or name not in FIELDWORK_EVIDENCE_SOURCES
        or repository != repository.resolve()
        or source_buffer.repository != repository
    ):
        raise ReportRebuildError("Fieldwork evidence actor identity differs")
    (old_bytes, old_sha), (current_bytes, current_sha) = _IDENTITIES[
        name.removeprefix(_ANALYSIS)
    ]
    expected = {"bytes": old_bytes, "sha256": old_sha}
    if (
        historical != {"path": name, **expected}
        or type(historical.get("bytes")) is not int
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
        raise ReportRebuildError("Historical fieldwork evidence owner differs: " + name)
    source_buffer.fresh()
    old = source_buffer.read_source(logical)
    if (len(old), sha256(old).hexdigest()) != (old_bytes, old_sha):
        raise ReportRebuildError("Historical fieldwork evidence bytes differ: " + name)
    current = _read_current(repository, name)
    if (len(current), sha256(current).hexdigest()) != (current_bytes, current_sha):
        raise ReportRebuildError("Current fieldwork evidence actor differs: " + name)
    source_buffer.fresh()
    if _read_current(repository, name) != current:
        raise ReportRebuildError("Current fieldwork evidence actor changed: " + name)
    return {
        "path": name,
        "classification": "historical_fieldwork_evidence_actor",
        "historical": expected,
        "current_counterpart": {"bytes": current_bytes, "sha256": current_sha},
        "current_execution_claimed": False,
        "score_equivalence_claimed": False,
    }
