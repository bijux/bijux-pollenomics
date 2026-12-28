"""Verify the retained Neotoma identities through both live report consumers."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path

import pytest

from bijux_pollenomics.core.filesystem import BoundedInputTree
from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.descriptor import (
    normalize_members,
)
from bijux_pollenomics_dev.ci.report_rebuild.retained_source.index import (
    validated_descriptor,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures import (
    sample_chronology_capture as chronology,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.neotoma_country_claims import (
    NEOTOMA_COUNTRY_CLAIM_CAPTURES,
    NEOTOMA_COUNTRY_CLAIM_SOURCES,
    validated_neotoma_country_claim_source,
)

pytestmark = pytest.mark.generated_artifacts
_ATLAS = "data/atlas/sample-chronology-source-view-capture"
_OPTIMIZER = "data/method-certification/author-optimizer-diagnostic-source-capture"


@pytest.fixture(scope="module", params=sorted(NEOTOMA_COUNTRY_CLAIM_CAPTURES))
def capsule(request: pytest.FixtureRequest) -> SourceCapsule:
    """Authenticate the actual recorded member catalogue and retained Git sources."""
    root = next(
        (
            parent
            for parent in Path(__file__).resolve().parents
            if (parent / ".git").exists()
        ),
        None,
    )
    if root is None or not (root / ".git").is_dir():
        pytest.skip("The retained source capsule requires a physical Git clone")
    prefix: str = request.param
    packet = json.loads((root / prefix / "capture.json").read_bytes())
    return validated_descriptor(
        root, prefix, normalize_members(packet.get("members", packet.get("files")))
    )


def retained_row(capsule: SourceCapsule, name: str) -> tuple[str, dict[str, object]]:
    """Select the unique recorded logical member for a source path."""
    (logical,) = [
        member
        for group in capsule.descriptor.groups
        for member, path in group["resolved_paths"]
        if path == name
    ]
    return logical, {"path": name, **capsule.descriptor.members[logical]}


@pytest.mark.parametrize("name", sorted(NEOTOMA_COUNTRY_CLAIM_SOURCES))
def test_exact_members_use_their_report_consumer(
    capsule: SourceCapsule, name: str
) -> None:
    logical, historical = retained_row(capsule, name)
    result: dict[str, object] | None
    if capsule.prefix == _ATLAS:
        original = capsule.read_source(logical)
        chronology._validate_current_source(
            capsule.repository,
            name,
            logical,
            original,
            str(historical["sha256"]),
            capsule.detached,
            source_buffer=capsule,
        )
        result = validated_neotoma_country_claim_source(
            capsule.repository, historical, logical, capsule
        )
    else:
        assert capsule.prefix == _OPTIMIZER
        result = validated_current_scientific_source(
            capsule.repository, historical, logical, capsule
        )
    assert result is not None
    assert result["classification"] == "neotoma_country_claim_historical_transport"
    assert result["historical"] == capsule.descriptor.members[logical]
    assert result["current_execution_claimed"] is False
    assert result["historical_callable_execution_claimed"] is False
    assert result["numerical_equivalence_claimed"] is False


def test_atlas_imported_owners_are_separate_from_the_catalogued_footprint(
    capsule: SourceCapsule,
) -> None:
    if capsule.prefix != _ATLAS:
        return
    observation = json.loads(
        capsule.read_source("source-producer/producer-import-origins.json")
    )
    old_root = Path(observation["source_root"])
    imported = {
        Path(row["path"]).relative_to(old_root).as_posix(): row["sha256"]
        for row in observation["actual_origins"]
    }
    claimed_imports = set()
    for name in NEOTOMA_COUNTRY_CLAIM_SOURCES:
        logical, identity = retained_row(capsule, name)
        result = validated_neotoma_country_claim_source(
            capsule.repository, identity, logical, capsule
        )
        if result["historical_atlas_import_observed"]:
            claimed_imports.add(name)
            assert imported[name] == identity["sha256"]
    assert claimed_imports == imported.keys() & NEOTOMA_COUNTRY_CLAIM_SOURCES
    assert len(claimed_imports) == 7


@pytest.mark.parametrize("field", ["historical_source_commit", "source_revision"])
def test_old_epoch_and_effective_revision_cannot_be_replaced(
    capsule: SourceCapsule, field: str
) -> None:
    name = min(NEOTOMA_COUNTRY_CLAIM_SOURCES)
    logical, historical = retained_row(capsule, name)
    groups = tuple(
        {**group, field: "a" * 40}
        if [logical, name] in group["resolved_paths"]
        else group
        for group in capsule.descriptor.groups
    )
    tampered = replace(capsule, descriptor=replace(capsule.descriptor, groups=groups))
    with pytest.raises(ReportRebuildError, match="historical binding differs"):
        validated_neotoma_country_claim_source(
            capsule.repository, historical, logical, tampered
        )


@pytest.mark.parametrize(
    "drift", ["capture", "mapped_path", "retained_bytes", "live_bytes", "claim_owner"]
)
def test_exact_retained_and_live_source_drift_is_refused(
    capsule: SourceCapsule, monkeypatch: pytest.MonkeyPatch, drift: str
) -> None:
    name = min(NEOTOMA_COUNTRY_CLAIM_SOURCES)
    logical, historical = retained_row(capsule, name)
    if drift == "capture":
        descriptor = replace(
            capsule.descriptor,
            capture={**capsule.descriptor.capture, "sha256": "a" * 64},
        )
        capsule = replace(capsule, descriptor=descriptor)
        message = "historical binding differs"
    elif drift == "mapped_path":
        groups = tuple(
            {
                **group,
                "resolved_paths": [
                    [member, "packages/unrelated.py" if member == logical else path]
                    for member, path in group["resolved_paths"]
                ],
            }
            for group in capsule.descriptor.groups
        )
        capsule = replace(
            capsule, descriptor=replace(capsule.descriptor, groups=groups)
        )
        message = "historical binding differs"
    elif drift == "retained_bytes":
        original = capsule.read_source(logical)
        monkeypatch.setattr(capsule, "read_source", lambda _: b"!" + original[1:])
        message = "retained bytes differ"
    else:
        read = BoundedInputTree.read
        target = (
            capsule.repository / name
            if drift == "live_bytes"
            else capsule.repository / Path(name).parents[1] / "country/claims.py"
        )

        def changed(
            tree: BoundedInputTree, path: Path, *, max_bytes: int | None = None
        ) -> bytes:
            original = read(tree, path, max_bytes=max_bytes)
            return b"!" + original[1:] if path == target else original

        monkeypatch.setattr(BoundedInputTree, "read", changed)
        message = "Reviewed live Neotoma country source bytes differ"

    with pytest.raises(ReportRebuildError, match=message):
        validated_neotoma_country_claim_source(
            capsule.repository, historical, logical, capsule
        )
