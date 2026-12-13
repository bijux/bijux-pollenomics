"""Preserve archive accession families without inferring specimen identity."""

import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re

import pytest

from bijux_pollenomics.adna import (
    resolve_accession_lineage,
    resolve_accession_reference,
)

SOURCE = (
    Path(__file__).resolve().parents[6]
    / "data/adna/governance/source_library/projects/SRP073444/sample_locality_evidence.csv"
)
SOURCE_SHA256 = "ee255f55c51f3bc8e1f0da8b310ccd89c0580254b4a35a8f611115c9b3a29fde"


def test_retained_experiments_and_runs_preserve_archive_family() -> None:
    raw = SOURCE.read_bytes()
    assert sha256(raw).hexdigest() == SOURCE_SHA256
    rows = list(csv.DictReader(StringIO(raw.decode("utf-8"))))
    assert len(rows) == 20
    extracted = [
        (
            re.search(
                r"(?:^|;)experiment_accession:([^;]+)", row["location_evidence_locator"]
            ),
            re.search(
                r"(?:^|;)run_accession:([^;]+)", row["location_evidence_locator"]
            ),
        )
        for row in rows
    ]
    assert all(experiment and run for experiment, run in extracted)
    experiments = [match.group(1) for match, _ in extracted if match]
    runs = [match.group(1) for _, match in extracted if match]
    assert len(set(experiments)) == len(set(runs)) == 20
    assert experiments[0] == "SRX1711548" and runs[0] == "SRR3400280"
    refs = resolve_accession_lineage(tuple(experiments + runs))
    assert len(refs) == 40
    assert [item.accession for item in refs] == experiments + runs
    assert [item.family for item in refs] == ["sra_experiment"] * 20 + ["sra_run"] * 20
    assert resolve_accession_reference("SAMN04631877").family == "sra_sample"
    assert resolve_accession_reference("AY123456.1").family == "genbank_accession"


@pytest.mark.parametrize(
    "prefix,family",
    [
        ("SRX", "sra_experiment"),
        ("ERX", "sra_experiment"),
        ("DRX", "sra_experiment"),
        ("SRR", "sra_run"),
        ("ERR", "sra_run"),
        ("DRR", "sra_run"),
    ],
)
def test_insdc_experiment_and_run_namespaces(prefix: str, family: str) -> None:
    reference = resolve_accession_reference("SRA:" + prefix + "123456")
    assert (reference.family, reference.accession, reference.relation) == (
        family,
        prefix + "123456",
        "sra",
    )


def test_reserved_archive_tokens_do_not_become_genbank_ranges() -> None:
    assert resolve_accession_reference("DRS123456").family == "sra_sample"
    assert resolve_accession_reference("AY123456-AY123460").family == "genbank_range"
    for token in (
        "SRX12345",
        "SRR123456.1",
        "SRX123456-SRX123457",
        "AY123456-SRR123456",
    ):
        with pytest.raises(ValueError, match="Unsupported accession"):
            resolve_accession_reference(token)
