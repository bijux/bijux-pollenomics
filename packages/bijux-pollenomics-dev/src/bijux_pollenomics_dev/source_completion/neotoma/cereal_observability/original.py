"""Guard the original ABBO count fields before comparing reporting states."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import csv
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from ...pollen_reconstruction.abborrtjarnen_source_counts.sources import read_original
from ...swedish_source_use.purposes import CEREAL_OBSERVABILITY

ORIGINAL_SHA256 = "ee4671277fc4120c65f6fe4fa19fb1d302167e419d5419a55287d09c226ab154"
CONDITIONS = (
    ("attribution", "Thomas Giesecke; European Pollen Database; PANGAEA"),
    ("commercial_use", "no"),
    ("export_scope", "private_local_only"),
    ("license", "CC-BY-NC-3.0"),
)


@dataclass(frozen=True)
class OriginalReportingSource:
    """A scoped result plus captured files; this is not historical core approval."""

    result: InternalResult
    files: tuple[tuple[Path, bytes], ...]

    def __post_init__(self) -> None:
        """Bind the captured result to its exact reviewed source and purpose."""
        expected = SourceIdentity(
            "pangaea:dataset:738429", ORIGINAL_SHA256, ORIGINAL_SHA256
        )
        if (
            self.result.plan.purpose != CEREAL_OBSERVABILITY
            or self.result.plan.sources != (expected,)
            or self.result.plan.data_classes != ("counts", "metadata")
        ):
            raise ValueError("Original source result has a different authority scope")

    def assert_unchanged(self) -> None:
        """Refuse changed source or current licence evidence after assessment."""
        for path, raw in self.files:
            if read_regular_file(path, max_bytes=2 * 1024 * 1024) != raw:
                raise ValueError("Original reporting source or authority changed")


def capture_original_reporting(
    original: Path,
    current_metadata: Path,
    metadata_sha256: str,
    *,
    context: Mapping[str, str],
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
) -> OriginalReportingSource:
    """Assess six named count fields for a declared local noncommercial review.

    The caller independently supplies the current DataCite evidence pin and its
    actual use context. The licensor, source identity, licence and field scope
    are checked here; the grant is not a human signature or public-use right.
    """
    raw = read_regular_file(original, max_bytes=128 * 1024)
    metadata = read_regular_file(current_metadata, max_bytes=2 * 1024 * 1024)
    if sha256(raw).hexdigest() != ORIGINAL_SHA256:
        raise ValueError(
            "Original ABBO table differs from its independent retained pin"
        )
    if sha256(metadata).hexdigest() != metadata_sha256:
        raise ValueError("Current original-source licence metadata differs")
    document = json.loads(metadata)
    data = document.get("data") if isinstance(document, dict) else None
    attributes = data.get("attributes") if isinstance(data, dict) else None
    rights = attributes.get("rightsList") if isinstance(attributes, dict) else None
    if (
        not isinstance(attributes, dict)
        or not isinstance(attributes.get("doi"), str)
        or attributes["doi"].lower() != "10.1594/pangaea.738429"
        or attributes.get("url") != "https://doi.pangaea.de/10.1594/PANGAEA.738429"
        or not isinstance(rights, list)
        or len(rights) != 1
        or not isinstance(rights[0], dict)
        or not isinstance(rights[0].get("rightsIdentifier"), str)
        or rights[0]["rightsIdentifier"].lower() != "cc-by-nc-3.0"
        or rights[0].get("rightsUri")
        not in {
            "https://creativecommons.org/licenses/by-nc/3.0/legalcode",
            "https://creativecommons.org/licenses/by-nc/3.0/",
        }
    ):
        raise ValueError(
            "Current original-source identity or noncommercial terms differ"
        )
    source = SourceIdentity("pangaea:dataset:738429", ORIGINAL_SHA256, ORIGINAL_SHA256)
    plan = MaterializationPlan((source,), ("counts", "metadata"), CEREAL_OBSERVABILITY)
    scopes = (
        ("counts", "analysis"),
        ("counts", "internal"),
        ("counts", "derivative"),
        ("metadata", "analysis"),
        ("metadata", "internal"),
        ("metadata", "derivative"),
        ("exports", "internal"),
    )
    grants = tuple(
        PublishedLicenseGrant(
            f"pangaea-738429:{kind}:{use}:{CEREAL_OBSERVABILITY}",
            "Thomas Giesecke; European Pollen Database; PANGAEA",
            "https://doi.pangaea.de/10.1594/PANGAEA.738429",
            metadata_sha256,
            ORIGINAL_SHA256,
            UseRequest(source, kind, use, CEREAL_OBSERVABILITY),
            CONDITIONS,
        )
        for kind, use in scopes
    )

    def compute(captured: Mapping[str, bytes]) -> dict[str, Any]:
        text = captured[source.native_key].decode("utf-8")
        anchor = read_original(text)
        description, body = text.split("*/", 1)
        lines = [
            line
            for line in description.splitlines()
            if "Secale cereale [#] (Sec.c) *" in line
        ]
        if (
            len(lines) != 1
            or lines[0].rsplit("* COMMENT:", 1)[-1].strip() != "Secale cereale"
            or len(anchor.columns) != 95
            or len(anchor.rows) != 107
            or anchor.columns.count("Sec.c [#]") != 1
        ):
            raise ValueError("Original source cereal parameter or population differs")
        rows = list(
            csv.reader(
                body.lstrip("\r\n").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE
            )
        )
        position = anchor.columns.index("Sec.c [#]")
        return {
            "anchor": anchor,
            "secale_tokens": tuple(row[position] for row in rows[1:]),
            "native_taxon_id": 3926,
            "original_column": "Sec.c [#]",
            "original_comment": "Secale cereale",
            "scope": "literal original recorded cells; no implicit zero, age, cultivation or core admission",
        }

    def verify(grant: PublishedLicenseGrant) -> bool:
        return grant in grants and grant.policy_sha256 == sha256(metadata).hexdigest()

    result = materialize_internal(
        plan,
        reviewer_records,
        context=context,
        verify=verify_reviewer,
        license_grants=grants,
        verify_license=verify,
        additional_requirements=(
            ("counts", "derivative"),
            ("metadata", "derivative"),
            ("exports", "internal"),
        ),
        load_source=lambda _source: raw,
        compute=compute,
    )
    assessment = OriginalReportingSource(
        result, ((original, raw), (current_metadata, metadata))
    )
    assessment.assert_unchanged()
    return assessment
