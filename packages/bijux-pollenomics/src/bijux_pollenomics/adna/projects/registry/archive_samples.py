from __future__ import annotations

from dataclasses import dataclass
from html import unescape
from pathlib import Path
import re

from bijux_pollenomics.adna.workflow.source_artifacts import read_source_artifact_text

__all__ = [
    "AdnaArchiveProjectSample",
    "read_archive_project_samples",
]

_NCBI_EXPERIMENT_LINK = re.compile(
    r'<a\s+[^>]*href="/sra/(?P<accession>SRX\d+)\[accn\]"[^>]*>'
    r"(?P<label>.*?)</a>",
    flags=re.IGNORECASE | re.DOTALL,
)
_HTML_TAG = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class AdnaArchiveProjectSample:
    """One source-native sample or experiment identity from an archive capture."""

    archive_native_sample_id: str
    archive_native_experiment_id: str
    source_native_identity_kind: str
    source_native_sample_label: str
    source_native_tax_ids: tuple[str, ...]
    source_native_scientific_names: tuple[str, ...]
    source_locator: str
    source_excerpt: str


def read_archive_project_samples(
    archive_path: Path,
    *,
    expected_project: str | None = None,
) -> tuple[AdnaArchiveProjectSample, ...]:
    """Read supported captures; project-scoped TSVs require exact native ownership.

    Cross-namespace aliases and capture provenance are not inferred from a path.
    The NCBI HTML fallback identifies experiments and does not validate study ownership.
    """
    archive_text = read_source_artifact_text(
        Path(archive_path), encoding="utf-8", errors="ignore"
    )
    tsv_rows = _read_ena_tsv_samples(archive_text, expected_project=expected_project)
    if tsv_rows:
        return tsv_rows
    return _read_ncbi_sra_experiments(archive_text)


def _read_ena_tsv_samples(
    archive_text: str,
    *,
    expected_project: str | None = None,
) -> tuple[AdnaArchiveProjectSample, ...]:
    lines = archive_text.splitlines()
    if not lines:
        return ()
    header = lines[0].split("\t")
    if "sample_accession" not in header:
        if expected_project is not None and "\t" in lines[0]:
            raise ValueError("archive TSV lacks sample_accession")
        return ()
    if len(header) != len(set(header)):
        raise ValueError("archive TSV contains duplicate column names")
    study_index = (
        header.index("study_accession") if "study_accession" in header else None
    )
    if expected_project is not None and study_index is None:
        raise ValueError("archive TSV lacks native study ownership")
    sample_index = header.index("sample_accession")
    tax_id_index = header.index("tax_id") if "tax_id" in header else None
    scientific_name_index = (
        header.index("scientific_name") if "scientific_name" in header else None
    )
    grouped: dict[str, set[tuple[str, str]]] = {}
    for row_number, line in enumerate(lines[1:], start=2):
        fields = line.split("\t")
        if len(fields) != len(header):
            raise ValueError(f"archive TSV row {row_number} has incorrect field count")
        if (
            expected_project is not None
            and study_index is not None
            and fields[study_index].strip() != expected_project
        ):
            raise ValueError(
                f"archive TSV row {row_number} has unverified study ownership"
            )
        accession = fields[sample_index].strip()
        if not accession:
            continue
        tax_id = (
            ""
            if tax_id_index is None or len(fields) <= tax_id_index
            else fields[tax_id_index].strip()
        )
        scientific_name = (
            ""
            if scientific_name_index is None or len(fields) <= scientific_name_index
            else fields[scientific_name_index].strip()
        )
        grouped.setdefault(accession, set()).add((tax_id, scientific_name))

    rows = []
    for accession, taxa in sorted(grouped.items()):
        tax_ids = tuple(sorted({tax_id for tax_id, _ in taxa if tax_id}))
        scientific_names = tuple(
            sorted({name for _, name in taxa if name}, key=str.casefold)
        )
        taxon_text = ", ".join(
            f"{name} (tax_id {tax_id})"
            for tax_id, name in sorted(taxa, key=lambda item: item[1].casefold())
            if tax_id or name
        )
        rows.append(
            AdnaArchiveProjectSample(
                archive_native_sample_id=accession,
                archive_native_experiment_id="",
                source_native_identity_kind="biological_sample_accession",
                source_native_sample_label="",
                source_native_tax_ids=tax_ids,
                source_native_scientific_names=scientific_names,
                source_locator=f"sample_accession:{accession}",
                source_excerpt=(
                    f"ENA archive metadata identifies sample {accession}"
                    + (f" as {taxon_text}." if taxon_text else ".")
                ),
            )
        )
    return tuple(rows)


def _read_ncbi_sra_experiments(
    archive_text: str,
) -> tuple[AdnaArchiveProjectSample, ...]:
    rows: dict[str, AdnaArchiveProjectSample] = {}
    for match in _NCBI_EXPERIMENT_LINK.finditer(archive_text):
        accession = match.group("accession").upper()
        label = unescape(_HTML_TAG.sub("", match.group("label"))).strip()
        if not label:
            continue
        previous = rows.get(accession)
        if previous is not None and previous.source_native_sample_label != label:
            raise ValueError(
                f"archive experiment {accession} has conflicting source labels"
            )
        rows[accession] = AdnaArchiveProjectSample(
            archive_native_sample_id="",
            archive_native_experiment_id=accession,
            source_native_identity_kind="sequencing_experiment_accession",
            source_native_sample_label=label,
            source_native_tax_ids=(),
            source_native_scientific_names=(),
            source_locator=f"experiment_accession:{accession}",
            source_excerpt=(
                f"NCBI SRA results identify experiment {accession} with source-native "
                f"label {label}."
            ),
        )
    return tuple(rows[accession] for accession in sorted(rows))
