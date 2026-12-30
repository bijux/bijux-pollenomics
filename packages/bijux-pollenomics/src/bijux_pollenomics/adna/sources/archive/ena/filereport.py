from __future__ import annotations

from .models import AdnaEnaQuery, AdnaEnaRecord

_ENA_API_BASE = "https://www.ebi.ac.uk/ena/portal/api/filereport"


def build_ena_filereport_url(accession: str, result_kind: str = "read_run") -> str:
    """Build the canonical ENA filereport URL for one accession."""
    AdnaEnaQuery(
        projects=(accession,),
        samples=(),
        extra_accessions=(),
        result_kind=result_kind,
    ).validate()
    fields = ",".join(_filereport_fields(result_kind))
    return (
        f"{_ENA_API_BASE}?accession={accession}&result={result_kind}&fields={fields}"
        "&format=tsv&download=true&limit=0"
    )


def parse_ena_filereport_tsv(
    tsv: str,
    query: AdnaEnaQuery,
) -> tuple[AdnaEnaRecord, ...]:
    """Decode an ENA filereport TSV payload into typed records."""
    query.validate()
    lines = tsv.splitlines()
    if not lines:
        raise ValueError("ENA filereport response is empty")
    headers = lines[0].split("\t")
    _validate_headers(headers, query.result_kind)

    rows: list[AdnaEnaRecord] = []
    for line_number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        values = line.split("\t")
        if len(values) != len(headers):
            raise ValueError(
                f"ENA filereport row {line_number} has {len(values)} columns, expected {len(headers)}"
            )
        row = dict(zip(headers, values, strict=True))
        _validate_required_values(row, query.result_kind, line_number)
        study_accession = _opt_field(row.get("study_accession", ""))
        sample_accession = _opt_field(row.get("sample_accession", ""))
        sample_accessions = (
            _positional_tokens(sample_accession or "", "sample_accession", line_number)
            if query.result_kind == "analysis"
            else ((sample_accession,) if sample_accession else ())
        )
        if len(set(sample_accessions)) != len(sample_accessions):
            raise ValueError(
                f"ENA filereport row {line_number} has duplicate sample accessions"
            )
        if len(sample_accessions) > 1:
            sample_accession = None
        experiment_accession = _opt_field(row.get("experiment_accession", ""))
        run_accession = _opt_field(row.get("run_accession", ""))
        analysis_accession = _opt_field(row.get("analysis_accession", ""))
        if not any(
            query.record_allowed(
                study_accession,
                sample,
                experiment_accession,
                run_accession,
                analysis_accession,
            )
            for sample in sample_accessions or (None,)
        ):
            continue
        fastq_bytes = _parse_int_list(
            row.get("fastq_bytes", ""), "fastq_bytes", line_number
        )
        fastq_ftp = _positional_tokens(
            row.get("fastq_ftp", ""), "fastq_ftp", line_number
        )
        if fastq_bytes and len(fastq_bytes) != len(fastq_ftp):
            raise ValueError(
                f"ENA filereport row {line_number} has {len(fastq_bytes)} "
                f"fastq byte values for {len(fastq_ftp)} FASTQ files"
            )
        rows.append(
            AdnaEnaRecord(
                study_accession=study_accession,
                sample_accession=sample_accession,
                sample_accessions=(
                    sample_accessions if query.result_kind == "analysis" else ()
                ),
                experiment_accession=experiment_accession,
                run_accession=run_accession,
                analysis_accession=analysis_accession,
                analysis_type=_opt_field(row.get("analysis_type", "")),
                tax_id=_opt_field(row.get("tax_id", "")),
                scientific_name=_opt_field(row.get("scientific_name", "")),
                library_layout=_opt_field(row.get("library_layout", "")),
                library_source=_opt_field(row.get("library_source", "")),
                library_strategy=_opt_field(row.get("library_strategy", "")),
                instrument_model=_opt_field(row.get("instrument_model", "")),
                base_count=_parse_optional_int(
                    row.get("base_count", ""), "base_count", line_number
                ),
                read_count=_parse_optional_int(
                    row.get("read_count", ""), "read_count", line_number
                ),
                fastq_bytes=fastq_bytes,
                fastq_ftp=fastq_ftp,
                submitted_ftp=(
                    _positional_tokens(
                        row.get("submitted_ftp", ""), "submitted_ftp", line_number
                    )
                    if query.result_kind == "analysis"
                    else _split_field(row.get("submitted_ftp", ""))
                ),
                sra_ftp=_split_field(row.get("sra_ftp", "")),
                bam_ftp=_split_field(row.get("bam_ftp", "")),
                submitted_format=(
                    _positional_tokens(
                        row.get("submitted_format", ""), "submitted_format", line_number
                    )
                    if query.result_kind == "analysis"
                    else ()
                ),
            )
        )
    return tuple(rows)


def _filereport_fields(result_kind: str) -> tuple[str, ...]:
    if result_kind == "read_run":
        return (
            "study_accession",
            "sample_accession",
            "experiment_accession",
            "run_accession",
            "tax_id",
            "scientific_name",
            "library_layout",
            "library_source",
            "library_strategy",
            "instrument_model",
            "base_count",
            "read_count",
            "fastq_bytes",
            "fastq_ftp",
            "submitted_ftp",
            "sra_ftp",
        )
    return (
        "study_accession",
        "sample_accession",
        "experiment_accession",
        "analysis_accession",
        "analysis_type",
        "tax_id",
        "scientific_name",
        "submitted_ftp",
        "submitted_format",
    )


def _required_headers(result_kind: str) -> tuple[str, ...]:
    if result_kind == "read_run":
        return (
            "study_accession",
            "sample_accession",
            "experiment_accession",
            "run_accession",
        )
    return (
        "study_accession",
        "sample_accession",
        "experiment_accession",
        "analysis_accession",
    )


def _validate_headers(headers: list[str], result_kind: str) -> None:
    duplicates = sorted({name for name in headers if headers.count(name) > 1})
    if duplicates:
        names = ", ".join(duplicates)
        raise ValueError(f"ENA filereport payload has duplicate columns: {names}")
    missing = [name for name in _required_headers(result_kind) if name not in headers]
    if missing:
        names = ", ".join(missing)
        raise ValueError(f"ENA filereport payload is missing required columns: {names}")


def _validate_required_values(
    row: dict[str, str], result_kind: str, line_number: int
) -> None:
    required_values = _required_headers(result_kind)
    if result_kind == "analysis":
        required_values = tuple(
            name for name in required_values if name != "experiment_accession"
        )
    blank = [name for name in required_values if not row[name].strip()]
    if blank:
        names = ", ".join(blank)
        raise ValueError(
            f"ENA filereport row {line_number} has blank required values: {names}"
        )


def _opt_field(value: str) -> str | None:
    normalized = value.strip()
    if not normalized:
        return None
    return normalized


def _parse_optional_int(value: str, field_name: str, line_number: int) -> int | None:
    normalized = _opt_field(value)
    if normalized is None:
        return None
    try:
        parsed = int(normalized)
    except ValueError as error:
        raise ValueError(
            f"ENA filereport row {line_number} has invalid {field_name} value {normalized!r}: {error}"
        ) from error
    if parsed < 0:
        raise ValueError(
            f"ENA filereport row {line_number} has negative {field_name} value {parsed}"
        )
    return parsed


def _parse_int_list(value: str, field_name: str, line_number: int) -> tuple[int, ...]:
    out: list[int] = []
    for normalized in _positional_tokens(value, field_name, line_number):
        try:
            parsed = int(normalized)
        except ValueError as error:
            raise ValueError(
                f"ENA filereport row {line_number} has invalid {field_name} value {normalized!r}: {error}"
            ) from error
        if parsed < 0:
            raise ValueError(
                f"ENA filereport row {line_number} has negative {field_name} value {parsed}"
            )
        out.append(parsed)
    return tuple(out)


def _positional_tokens(
    value: str, field_name: str, line_number: int
) -> tuple[str, ...]:
    """Keep a wholly absent field distinct from ambiguous empty list slots."""
    if not value.strip():
        return ()
    tokens = tuple(token.strip() for token in value.split(";"))
    if any(not token for token in tokens):
        raise ValueError(
            f"ENA filereport row {line_number} has an empty {field_name} position"
        )
    return tokens


def _split_field(value: str) -> tuple[str, ...]:
    return tuple(token.strip() for token in value.split(";") if token.strip())
