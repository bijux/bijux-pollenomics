"""Review one archive correspondence without admitting receiver geometry.

Run with ``python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.biskopstorp_correspondence --repository . --output artifacts/biskopstorp-review``.
The private product is an archive metadata comparison, not a license to use
restricted pollen series or a qualification of receiver geometry.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from bijux_pollenomics.core.filesystem import (
    OwnedTreeWriter,
    read_regular_file,
    validate_regular_namespace,
)

from ...ci.report_rebuild.artifact_paths import require_absent_artifact_output
from ...ci.report_rebuild.source_paths import safe_source_file
from ..swedish_site_identity import sheet_rows
from .site_correspondence import SOURCES as CORRESPONDENCE_SOURCES

NEOTOMA = "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
WORKBOOK = "data/landclim/raw/landclim_ii_site_metadata.xlsx"
TIES = "docs/report/source-relations/neotoma/landclim-site-identity/nearest-ties.json"
SOURCES = {
    NEOTOMA: CORRESPONDENCE_SOURCES[NEOTOMA],
    WORKBOOK: CORRESPONDENCE_SOURCES[WORKBOOK],
    TIES: "a4e53c88020692dc2b54583383e97175cdf5c2e4ebfa04a2fcda585a7e5dda0c",
}
LEADS = (("HOLK", 998), ("KALV", 1000), ("TRAL", 1044))
SOURCE_SIZES = {NEOTOMA: 24477671, WORKBOOK: 264067, TIES: 4690}
REVIEW_LIMIT = 8192


def inspect(repository: Path) -> dict[str, Any]:
    """Bind archive owner and handle to the retained three-lead comparison."""
    raw = {}
    for name, digest in SOURCES.items():
        path = safe_source_file(repository, name, "correspondence source")
        value = read_regular_file(path, max_bytes=SOURCE_SIZES[name])
        if len(value) != SOURCE_SIZES[name] or sha256(value).hexdigest() != digest:
            raise ValueError(f"Source identity differs: {name}")
        raw[name] = value
    archive = json.loads(raw[NEOTOMA])
    if (
        archive.get("source") != "Neotoma"
        or archive.get("generated_on") != "2026-04-01"
    ):
        raise ValueError("Neotoma archive generation differs")
    sites = [row["site"] for row in archive["rows"] if row["site"]["siteid"] == 28857]
    if len(sites) != 1:
        raise ValueError("Neotoma site identity is not unique")
    site = sites[0]
    dataset, unit = site["dataset"], site["collectionunit"]
    if (
        dataset["datasetid"] != 53974
        or dataset["datasettype"] != "pollen"
        or unit["collectionunitid"] != 39226
        or unit["handle"] != "TRAL"
        or unit["dataset"]["datasetid"] != dataset["datasetid"]
        or unit["dataset"]["datasetpi"] != dataset["datasetpi"]
        or unit["depositionalenvironment"] != "Bog"
        or len(dataset["datasetpi"]) != 1
    ):
        raise ValueError("Neotoma collection-unit owner differs")
    pi = dataset["datasetpi"][0]
    if pi["contactid"] != 9729:
        raise ValueError("Neotoma dataset PI differs")
    pi_name = f"{pi['firstname']} {pi['familyname']}"
    ties = json.loads(raw[TIES])
    if ties.get("landclim_workbook_sha256") != SOURCES[WORKBOOK]:
        raise ValueError("Tie review belongs to another workbook")
    matches = [
        row
        for row in ties["tied_sites"]
        if row["neotoma_site_id"] == "neotoma:site:28857"
    ]
    expected_leads = [{"sequence": name, "source_row": row} for name, row in LEADS]
    if len(matches) != 1:
        raise ValueError("Tie review does not identify one native site")
    tie = matches[0]
    if (
        tie["candidates"] != expected_leads
        or tie["identity_decision"] != "not_established"
        or tie["radius_transfer"] != "refused"
        or tie["status"] != "represented_coordinate_tie"
        or tie["target_coincident"] is not True
    ):
        raise ValueError("Tie review or geometry refusal differs")
    with ZipFile(BytesIO(raw[WORKBOOK])) as workbook:
        rows = sheet_rows(workbook, "xl/worksheets/sheet2.xml")
    if rows[0][1].get("J") != "Database/Authorname and/or data collector":
        raise ValueError("Workbook collector axis differs")
    selected = []
    for code, number in LEADS:
        found = [(n, row) for n, row in rows[1:] if row.get("B") == code]
        if len(found) != 1 or found[0][0] != number:
            raise ValueError("Workbook sequence identity differs")
        selected.append(found[0][1])
    if selected[2]["A"] != site["sitename"] or selected[2]["J"] != pi_name:
        raise ValueError("Archive name or dataset PI does not match the sequence")
    return {
        "schema": "biskopstorp-archive-correspondence.v1",
        "source_sha256": SOURCES,
        "archive": {
            "site_id": 28857,
            "dataset_id": 53974,
            "collection_unit_id": 39226,
            "handle": unit["handle"],
            "dataset_pi_contact_id": pi["contactid"],
        },
        "positional_leads": expected_leads,
        "archive_handle_correspondence": "TRAL",
        "correspondence_basis": "case-sensitive handle, site name and dataset PI/collector metadata",
        "physical_core_identity": "not_established",
        "radius_transfer": "refused",
        "geometry_time_validity": "not_established",
        "fit_eligibility": "not_established",
        "interpretation": "The retained positional tie remains. Source correspondence does not authenticate a physical core or a receiver geometry.",
        "authorities": [
            "https://doi.org/10.21233/62WY-KA37",
            "https://doi.org/10.1594/PANGAEA.937075",
            "https://doi.org/10.1111/j.1365-2699.2007.01813.x",
            "https://www.lansstyrelsen.se/download/18.68fbc90d193243b379e49593/1732529200683/2002%3A27%20-%20Bokskogens%20historia%20och%20dynamik%20i%20Biskopstorp%20och%20D%C3%B6mestorp%20%E2%80%93%20resultat%20fr%C3%A5n%20makrofossilstudier.pdf",
        ],
        "landclim_attribution": "Fyfe et al. (2021), LandClim II metadata, PANGAEA, doi:10.1594/PANGAEA.937075. The metadata license does not authorize restricted pollen series.",
        "source_custody": "Digests identify retained bytes. They do not independently authenticate the original acquisition.",
        "authority_scope": "The study describes distinct hollows. The county report distinguishes a macrofossil core from the pollen core at Trälhultet. These do not establish receiver geometry.",
    }


def publish(repository: Path, output: Path) -> str:
    """Write a private review and verify the materialized product."""
    root = repository.resolve(strict=True)
    destination = require_absent_artifact_output(
        root, output if output.is_absolute() else root / output
    )
    result = inspect(root)
    payload = (
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    anchor = destination.parent.stat(follow_symlinks=False)
    with OwnedTreeWriter(
        destination,
        max_bytes=len(payload),
        max_files=1,
        private=True,
        expected_parent=(anchor.st_dev, anchor.st_ino),
    ) as writer:
        writer.write_bytes("correspondence.json", payload)
        writer.validate_publication_attachment(destination)
    if read_review(root, destination) != result:
        raise ValueError("Materialized correspondence differs")
    return sha256(payload).hexdigest()


def read_review(repository: Path, output: Path) -> dict[str, Any]:
    """Compare an exact private review with a fresh source-bound production."""
    output = output.absolute()
    validate_regular_namespace(
        output, {"correspondence.json"}, max_files=1, max_bytes=REVIEW_LIMIT
    )
    member = output / "correspondence.json"
    if (
        output.stat(follow_symlinks=False).st_mode & 0o077
        or member.stat(follow_symlinks=False).st_mode & 0o077
    ):
        raise ValueError("Correspondence review is not private")
    payload = read_regular_file(member, max_bytes=REVIEW_LIMIT)
    result = inspect(repository)
    expected = (
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    if payload != expected:
        raise ValueError("Correspondence review invariants differ")
    return result


def main() -> None:
    """Write the private source correspondence from the command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps({"correspondence_sha256": publish(args.repository, args.output)}))


if __name__ == "__main__":
    main()
