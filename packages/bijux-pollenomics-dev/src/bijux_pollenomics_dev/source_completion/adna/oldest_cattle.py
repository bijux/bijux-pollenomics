"""Source-bound extrema for the retained Nordic wild-cattle sample roster."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

CHRONOLOGY = Path(
    "data/adna/governance/source_library/projects/PRJEB75467/sample_chronology.json"
)
MASTER = Path(
    "data/adna/governance/source_library/projects/PRJEB75467/sample_master.json"
)
SOURCES = {
    MASTER: "1e01eb456b27e835e54802505a6b51895eda7b0e9f272fdab443af4b170e1ee9",
    CHRONOLOGY: "2224127d3d04a7d48f7258a1c992bd35c9ca0daf218d2b2e354959502c1d4532",
    Path(
        "docs/report/countries/sweden/sweden_animal_adna_v66_summary.json"
    ): "3037bcd0946008af5f8b9d651319a1a80995f2325099527ec6982c1aea201315",
    Path(
        "docs/report/countries/denmark/denmark_animal_adna_v66_summary.json"
    ): "b5e7d9208f8717c6758a317da82a9e8142d98ba16fe3f609c4c0350d7998333b",
}
EXPECTED = {
    "Sweden": frozenset({"prjeb75467:samea115574441", "prjeb75467:samea115574442"}),
    "Denmark": frozenset(
        {
            "prjeb75467:samea115574419",
            "prjeb75467:samea115574456",
            "prjeb75467:samea115574457",
        }
    ),
}
PREFIX = "bos_taurus:sample:"


def _load(repository: Path, path: Path) -> dict[str, Any]:
    payload = (repository / path).read_bytes()
    if sha256(payload).hexdigest() != SOURCES[path]:
        raise ValueError(f"Pinned source differs: {path}")
    result: Any = json.loads(payload)
    if not isinstance(result, dict):
        raise ValueError("Expected source object")
    return result


def source_report(repository: Path, checker: Path) -> dict[str, Any]:
    """Check represented owner claims; no calibrated or ecological inference."""
    chronology = _load(repository, CHRONOLOGY)
    if chronology["project_accession"] != "PRJEB75467" or chronology[
        "row_count"
    ] != len(chronology["rows"]):
        raise ValueError("Chronology source population differs")
    source: dict[str, dict[str, Any]] = {}
    for row in chronology["rows"]:
        owner = row["repo_stable_sample_id"]
        if owner in source:
            raise ValueError("Duplicate chronology owner")
        source[owner] = row
    master = _load(repository, MASTER)
    if master["project_accession"] != "PRJEB75467" or master[
        "recovered_sample_count"
    ] != len(master["rows"]):
        raise ValueError("Sample master population differs")
    fre1 = [
        row
        for row in master["rows"]
        if row["repo_stable_sample_id"] == "prjeb75467:supplement:fre1"
    ]
    if (
        len(fre1) != 1
        or fre1[0]["sample_identity_resolution"] != "provisional"
        or fre1[0]["archive_native_sample_id"] != ""
        or fre1[0]["sample_basis"] != "supplementary_table_paper_only_sequence_refusal"
    ):
        raise ValueError("Paper-only Fre1 source disposition differs")
    excluded = source.get("prjeb75467:supplement:fre1")
    if (
        excluded is None
        or excluded["chronology_strength"] != "sample_owned_interval"
        or (excluded["time_start_bp"], excluded["time_end_bp"]) != (10422, 10751)
        or fre1[0]["political_entity"] != "Denmark"
    ):
        raise ValueError("Paper-only Fre1 interval or country differs")
    groups: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    for country, expected in EXPECTED.items():
        path = Path(
            f"docs/report/countries/{country.lower()}/{country.lower()}_animal_adna_v66_summary.json"
        )
        payload = _load(repository, path)
        if (
            payload["schema_version"] != "country-animal-adna-summary.v1"
            or payload["country"] != country
        ):
            raise ValueError("Country source identity differs")
        selected = [
            r
            for r in payload["sample_rows"]
            if r["species_latin_name"] == "Bos taurus"
            and r["animal_scope"] == "wild_or_progenitor_context"
        ]
        rows: list[dict[str, Any]] = []
        for entry in selected:
            token = entry["sample_record_id"]
            if not isinstance(token, str) or not token.startswith(PREFIX):
                raise ValueError("Unsupported sample identity namespace")
            owner = token.removeprefix(PREFIX)
            row = source[owner]
            if (
                entry["project_accession"] != "PRJEB75467"
                or row["project_accession"] != entry["project_accession"]
                or row["chronology_strength"] != "sample_owned_interval"
            ):
                raise ValueError("Sample source or chronology ownership differs")
            lo, hi = row["time_start_bp"], row["time_end_bp"]
            if type(lo) is not int or type(hi) is not int or lo < 0 or lo > hi:
                raise ValueError("Missing or invalid sample interval")
            rows.append(
                {
                    "owner": owner,
                    "locality": entry["locality"],
                    "lower": lo,
                    "upper": hi,
                    "precision": row["chronology_precision_posture"],
                }
            )
        if (
            len(rows) != len(expected)
            or frozenset(r["owner"] for r in rows) != expected
        ):
            raise ValueError("Country sample roster differs")
        rows.sort(key=lambda x: x["owner"])
        max_lower = max(r["lower"] for r in rows)
        max_upper = max(r["upper"] for r in rows)
        for row in rows:
            rivals = [r for r in rows if r["owner"] != row["owner"]]
            row["possible_oldest"] = all(row["upper"] >= r["lower"] for r in rivals)
            row["necessarily_unique"] = all(row["lower"] > r["upper"] for r in rivals)
            row["witness_bp"] = (
                {row["owner"]: row["upper"], **{r["owner"]: r["lower"] for r in rivals}}
                if row["possible_oldest"]
                else None
            )
            claims.append(
                {
                    "lower": row["lower"],
                    "upper": row["upper"],
                    "others": [[r["lower"], r["upper"]] for r in rivals],
                    "possible": row["possible_oldest"],
                    "necessary": row["necessarily_unique"],
                }
            )
        groups.append(
            {
                "country": country,
                "oldest_range_bp": [max_lower, max_upper],
                "samples": rows,
            }
        )
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0 or result.stdout != b"interval-winners-accepted\n":
        raise ValueError("Interval winner checker refused")
    return {
        "source_hashes": {str(k): v for k, v in SOURCES.items()},
        "groups": groups,
        "excluded_paper_only": {
            "owner": "prjeb75467:supplement:fre1",
            "interval_bp": [excluded["time_start_bp"], excluded["time_end_bp"]],
            "identity_resolution": fre1[0]["sample_identity_resolution"],
            "reason": fre1[0]["sample_basis"],
        },
        "scope": "Conditional independent values inside the represented source intervals; dates and owners are not independently authenticated. Paper-only Fre1 is outside the retained country sample roster.",
        "formal_scope": "The checker establishes possible and necessarily unique winners for the encoded intervals; source identity, host encoding, and maximum-range arithmetic remain outside its theorem.",
    }


def main() -> None:
    """Print the checked retained-roster account."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--checker", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            source_report(args.repository.resolve(), args.checker.resolve()),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
