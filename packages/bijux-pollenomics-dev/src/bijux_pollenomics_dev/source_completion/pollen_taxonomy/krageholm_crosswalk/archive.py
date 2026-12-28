"""Authorize and decode only the two reviewed PANGAEA profile exports."""

from collections.abc import Mapping, Sequence
import csv
from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re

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

from ...swedish_source_use.purposes import CEREAL_SOURCE_CROSSWALK
from .contracts import Channel, Profile

LICENSE_URL = "https://creativecommons.org/licenses/by-nc/3.0/"
LICENSE = "CC-BY-NC-3.0"


@dataclass(frozen=True)
class ArchiveRow:
    """One original unaffected depth token and selected literal count cells."""

    ordinal: int
    depth: str
    tokens: tuple[str, ...]


@dataclass(frozen=True)
class ArchiveTable:
    """The selected channel order, source method and full archived row roster."""

    rows: tuple[ArchiveRow, ...]
    method: str


@dataclass(frozen=True)
class ArchiveUse:
    """The issued private result and its exact publisher evidence files."""

    result: InternalResult
    files: tuple[tuple[Path, bytes], ...]

    def assert_unchanged(self) -> None:
        """Refuse source or rights-document changes during crosswalk review."""
        for path, body in self.files:
            if read_regular_file(path, max_bytes=2 * 1024 * 1024) != body:
                raise ValueError("Krageholm archive or licence evidence changed")


class _JsonLd(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] | None = None
        self.blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self.parts is not None:
            self.blocks.append("".join(self.parts))
            self.parts = None

    def handle_data(self, data: str) -> None:
        if self.parts is not None:
            self.parts.append(data)


def _licensor(profile: Profile, raw: bytes) -> str:
    parser = _JsonLd()
    parser.feed(raw.decode("utf-8"))
    datasets = [
        row
        for value in parser.blocks
        if (row := json.loads(value)).get("@type") == "Dataset"
    ]
    if len(datasets) != 1:
        raise ValueError("Unique PANGAEA rights record required")
    record = datasets[0]
    if (
        record.get("identifier") != f"https://doi.org/{profile.doi}"
        or record.get("url") != f"https://doi.pangaea.de/{profile.doi}"
        or record.get("name")
        != f"Pollen profile {profile.handle}, Krageholmssjön, Sweden"
        or record.get("license") != LICENSE_URL
        or record.get("creator", {}).get("name") != profile.analyst
        or record.get("publisher", {}).get("name") != "PANGAEA"
    ):
        raise ValueError("PANGAEA profile, publisher or noncommercial licence differs")
    return f"{profile.analyst}; European Pollen Database; PANGAEA"


def column_name(profile: Profile, channel: Channel) -> str:
    """Derive the exact exported column without normalizing the source label."""
    return f"{channel.code} [#]" + (
        f" ({channel.comment})" if profile.commented_columns else ""
    )


def parse_table(profile: Profile, raw: bytes) -> ArchiveTable:
    """Read depths and literal tokens only after the archive owner is qualified."""
    header, separator, body = raw.decode("utf-8-sig").partition("*/")
    if (
        not separator
        or profile.doi not in header
        or not any(
            line.startswith(f"Event(s):\t{profile.handle} * ")
            for line in header.splitlines()
        )
        or not any(
            line.startswith("License:\t") and LICENSE in line and LICENSE_URL in line
            for line in header.splitlines()
        )
    ):
        raise ValueError(
            "Original archive does not identify the reviewed core and licence"
        )
    header_text = header.splitlines()
    method = [
        line.removeprefix("Comment:\t")
        for line in header_text
        if line.startswith("Comment:\tMethod:")
    ]
    if len(method) != 1:
        raise ValueError("Original source method declaration differs")
    for channel in profile.channels:
        declarations = [
            line.rsplit(" * COMMENT: ", 1)[-1]
            for line in header_text
            if f" [#] ({channel.code}) * PI: " in line
        ]
        if declarations != [channel.comment]:
            raise ValueError("Exact archive parameter declaration differs")
    table = list(
        csv.reader(
            body.lstrip("\r\n").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE
        )
    )
    columns, *rows = table
    selected = [
        "Depth sed [m]",
        *(column_name(profile, channel) for channel in profile.channels),
    ]
    if (
        len(set(columns)) != len(columns)
        or not set(selected).issubset(columns)
        or len(rows) != profile.samples
        or any(len(row) != len(columns) for row in rows)
    ):
        raise ValueError("Original archive columns or sample population differ")
    depth, *positions = (columns.index(name) for name in selected)
    if any(re.fullmatch(r"[0-9]+\.[0-9]{2}", row[depth]) is None for row in rows):
        raise ValueError("Original depth does not retain its recorded precision")
    return ArchiveTable(
        tuple(
            ArchiveRow(i, row[depth], tuple(row[k] for k in positions))
            for i, row in enumerate(rows, 1)
        ),
        method[0],
    )


def assess_archive(
    profile: Profile,
    archive: Path,
    metadata: Path,
    *,
    local_noncommercial: bool,
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
) -> ArchiveUse:
    """Require exact publisher custody and the declared private noncommercial use."""
    raw = read_regular_file(archive, max_bytes=128 * 1024)
    rights = read_regular_file(metadata, max_bytes=2 * 1024 * 1024)
    if (
        sha256(raw).hexdigest() != profile.archive_sha256
        or sha256(rights).hexdigest() != profile.metadata_sha256
    ):
        raise ValueError(
            "Archived count table or PANGAEA authority differs from its reviewed bytes"
        )
    if not local_noncommercial:
        raise ValueError("Explicit private noncommercial declaration is required")
    attribution = _licensor(profile, rights)
    conditions = {
        "attribution": attribution,
        "commercial_use": "no",
        "export_scope": "private_local_only",
        "license": LICENSE,
    }
    source = SourceIdentity(
        f"pangaea:dataset:{profile.pangaea_id}",
        profile.archive_sha256,
        profile.archive_sha256,
    )
    use = CEREAL_SOURCE_CROSSWALK
    plan = MaterializationPlan((source,), ("counts", "metadata"), use)
    requirements = (
        ("counts", "derivative"),
        ("metadata", "derivative"),
        ("exports", "internal"),
    )
    grants = tuple(
        PublishedLicenseGrant(
            f"pangaea-{profile.pangaea_id}:{kind}:{action}:{use}",
            attribution,
            f"https://doi.pangaea.de/{profile.doi}",
            profile.metadata_sha256,
            profile.archive_sha256,
            UseRequest(source, kind, action, use),
            tuple(sorted(conditions.items())),
        )
        for kind, action in (
            ("counts", "analysis"),
            ("counts", "internal"),
            ("metadata", "analysis"),
            ("metadata", "internal"),
            *requirements,
        )
    )

    def decode(captured: Mapping[str, bytes]) -> ArchiveTable:
        return parse_table(profile, captured[source.native_key])

    result = materialize_internal(
        plan,
        reviewer_records,
        context=conditions,
        verify=verify_reviewer,
        license_grants=grants,
        verify_license=lambda grant: grant in grants,
        additional_requirements=requirements,
        load_source=lambda _source: raw,
        compute=decode,
    )
    custody = ArchiveUse(result, ((archive, raw), (metadata, rights)))
    custody.assert_unchanged()
    return custody
