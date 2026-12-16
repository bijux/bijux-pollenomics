"""Bind source point coincidences to an exact-integer checker input."""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.source_completion import swedish_site_identity

SCALE = 10**15
SOURCES = {
    "data/landclim/raw/landclim_ii_site_metadata.xlsx": "2d4a0cf1401e36c2606f7761cecc85c4bbc15272460c2a4926cb1702d4565ebb",
    "data/landclim/raw/landclim_sources.json": "c2a34ecfc5fc83a811b9a7d84eb3ff4d44edce403f1c06d3de9cc43048ddf80e",
    "docs/report/source-relations/neotoma/lra-prerequisites/projection.json": "26135d91bbe5d729dcca3a1f6f0ea69f5cec4dc00a54a6dd740d5004d4e4b809",
    "data/neotoma/relational/surfaces/sites/part-00001.json": "b6ca4e49d0aec59aee576fc540c77b6c2e21601ce28338227e98717ee0bb93e9",
}


def integer(value: Decimal) -> int:
    """Encode one finite decimal exactly on the declared scale."""
    if not value.is_finite():
        raise ValueError("coordinate is not finite")
    numerator, denominator = value.as_integer_ratio()
    if SCALE % denominator:
        raise ValueError("coordinate exceeds the exact integer scale")
    return numerator * (SCALE // denominator)


def encoded_point(point: tuple[Decimal, Decimal]) -> dict[str, int]:
    """Encode a represented longitude and latitude on the declared scale."""
    return {"longitude": integer(point[0]), "latitude": integer(point[1])}


def prepare(repository: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return checker claims and source-linked subject outcomes."""
    for name, digest in SOURCES.items():
        path = repository / name
        if (
            not path.is_file()
            or path.is_symlink()
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise ValueError(f"source differs: {name}")
    projection = json.loads(
        (
            repository
            / "docs/report/source-relations/neotoma/lra-prerequisites/projection.json"
        ).read_text()
    )
    if projection["denominators"]["accepted_samples"] != 0:
        raise ValueError("source cohort is no longer refused")
    selected_rows = [
        row for row in projection["basin_rows"] if row["country_code"] == "SE"
    ]
    subjects = [row["site_id"] for row in selected_rows]
    if len(subjects) != 77 or len(set(subjects)) != len(subjects):
        raise ValueError("selected site roster differs")
    capture = json.loads(
        (
            repository / "data/neotoma/relational/surfaces/sites/part-00001.json"
        ).read_text()
    )
    source_rows = capture["rows"]
    source_ids = [row["site_id"] for row in source_rows]
    if len(source_ids) != len(set(source_ids)) or not set(subjects) <= set(source_ids):
        raise ValueError("source site identities are duplicated or absent")
    source = {row["site_id"]: row for row in source_rows}
    sites = swedish_site_identity.published_sites(
        repository / "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        repository / "data/landclim/raw/landclim_sources.json",
    )
    if len(sites) != 84:
        raise ValueError("published sequence roster differs")
    records = [
        {"identity": site["sequence"], "point": encoded_point(site["point_exact"])}
        for site in sites
    ]
    claims = []
    outcomes = []
    for identity in sorted(subjects):
        source_point = swedish_site_identity.exact_point_geometry(
            source[identity]["source_payload"]
        )
        if source_point is None:
            outcomes.append(
                {
                    "site_id": identity,
                    "status": "not_evaluated",
                    "coincident_sequences": None,
                }
            )
            continue
        candidates = sorted(
            site["sequence"] for site in sites if site["point_exact"] == source_point
        )
        claims.append(
            {
                "target": encoded_point(source_point),
                "records": records,
                "expected": candidates,
            }
        )
        outcomes.append(
            {
                "site_id": identity,
                "status": "evaluated",
                "coincident_sequences": candidates,
            }
        )
    if len(claims) != 68 or len(outcomes) != 77:
        raise ValueError("point geometry roster differs")
    return claims, outcomes


def checked_result(repository: Path, checker: Path) -> dict[str, Any]:
    """Run the compiled checker before reporting any source-linked outcomes."""
    claims, outcomes = prepare(repository)
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0 or result.stdout != b"coincident-points-accepted\n":
        raise ValueError("coincidence checker refused")
    return {
        "source_sha256": SOURCES,
        "coordinate_scale": SCALE,
        "subjects": outcomes,
        "scope": (
            "Exact equality of encoded source point labels only; the proof assumes host encoding and source identity. "
            "It does not prove physical location, haversine arithmetic, geographic uncertainty or shared cores."
        ),
    }


def main() -> None:
    """Print source-bound coincidences after the provided checker accepts."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--checker", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            checked_result(args.repository, args.checker), indent=2, ensure_ascii=False
        )
    )


if __name__ == "__main__":
    main()
