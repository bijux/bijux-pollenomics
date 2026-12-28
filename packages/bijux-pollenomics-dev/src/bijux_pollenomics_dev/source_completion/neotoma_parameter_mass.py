"""Measure literal LandClim parameter-name mass in Swedish source pollen bins."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from .nordic_direct_pollen import TAXA
from .parameter_source_capture import capture
from .pollen_reconstruction.observed_parameter_mass import partition_reported_counts
from .pollen_reconstruction.swedish_score_review import _json_unique
from .swedish_direct_pollen import AGE_WIDTH
from .swedish_direct_pollen import DATASETS as PREPARED_DATASETS

PARAMETERS = Path(
    "docs/report/source-relations/neotoma/parameter-candidates/report.json"
)
POLLEN = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
DATASETS = ("19913", "53995", "54001")
COMMON_BINS = tuple(range(-1, 12))
EXCLUSION_FIELDS = (
    "dataset_id",
    "site_id",
    "site",
    "age_bin_index",
    "age_bin_lower_cal_bp",
    "age_bin_upper_cal_bp_exclusive",
    "taxon_native",
    "excluded_nisp_count",
    "reason",
)


def _identity(path: Path, repository: Path) -> dict[str, object]:
    """Retain the existing identity helper used by other report producers."""
    content = path.read_bytes()
    return {
        "path": path.relative_to(repository).as_posix(),
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def _csv_text(rows: list[dict[str, object]]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _literal_parameter_names(parameters: dict[str, Any]) -> set[str]:
    rows = parameters["rows"]
    if (
        parameters["parameter_row_count"] != 31
        or not isinstance(rows, list)
        or len(rows) != 31
        or parameters["exact_name_parameter_count"] != 20
        or type(parameters["lra_accepted_samples"]) is not int
        or parameters["lra_accepted_samples"] != 0
        or parameters["scientific_admission_allowed"] is not False
    ):
        raise ValueError("Swedish pollen parameter scope changed")
    names: set[str] = set()
    literal_names: set[str] = set()
    concept_ids: set[str] = set()
    for parameter in rows:
        name = parameter["parameter_source_name"]
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Swedish parameter names must be nonblank and unique")
        names.add(name)
        concepts = parameter["source_concepts"]
        for concept in concepts:
            identity = concept["review_row_id"]
            if (
                not isinstance(identity, str)
                or not identity.strip()
                or identity in concept_ids
            ):
                raise ValueError(
                    "Swedish source concept review IDs must be nonblank and unique"
                )
            concept_ids.add(identity)
        if parameter[
            "literal_name_match_status"
        ] == "exact_unreviewed_candidate" and any(
            concept["source_unit"] == "NISP"
            and concept["review_state"] == "needs_discussion"
            for concept in concepts
        ):
            literal_names.add(name)
    if len(literal_names) != 20:
        raise ValueError("Native NISP literal parameter set changed")
    return literal_names


def _validate_design(config: dict[str, Any]) -> int:
    width = config["age_bin_width_cal_bp"]
    common_bins = config["common_age_bin_ids"]
    sites = config["sites"]
    if (
        type(width) is not int
        or width != AGE_WIDTH
        or config["closed_taxa"] != list(TAXA)
        or not isinstance(common_bins, list)
        or any(type(index) is not int for index in common_bins)
        or common_bins != list(COMMON_BINS)
        or set(sites) != set(DATASETS)
    ):
        raise ValueError("Swedish pollen design or declared bin width changed")
    for dataset in DATASETS:
        spec = PREPARED_DATASETS[dataset]
        site_id = spec["site_id"]
        site = sites[dataset]
        if (
            site["site_id"] != site_id
            or site["label"] != spec["label"]
            or site["record_id"] != f"neotoma-dataset:{dataset}"
            or site["group_id"] != f"neotoma-site:{site_id}"
        ):
            raise ValueError("Swedish design site identity differs from source owner")
    return width


def _validate_profile(
    dataset: str, profile: dict[str, Any], declared_site: dict[str, Any]
) -> None:
    if (
        profile["dataset_id"] != dataset
        or profile["site_id"] != declared_site["site_id"]
        or profile["site"] != declared_site["label"]
        or profile["record_id"] != declared_site["record_id"]
        or profile["group_id"] != declared_site["group_id"]
    ):
        raise ValueError("Prepared Swedish pollen site identity changed")
    native_taxa = profile["all_taxa_native"]
    if (
        not isinstance(native_taxa, list)
        or any(not isinstance(taxon, str) or not taxon.strip() for taxon in native_taxa)
        or len(native_taxa) != len(set(native_taxa))
        or not set(TAXA) <= set(native_taxa)
    ):
        raise ValueError("Prepared Swedish native taxon inventory differs")
    bins = profile["bins"]
    if (
        not isinstance(bins, dict)
        or not {str(index) for index in COMMON_BINS} <= bins.keys()
    ):
        raise ValueError("Prepared Swedish pollen bin roster differs")
    for key, row in bins.items():
        if str(int(key)) != key:
            raise ValueError("Prepared Swedish pollen bin index is not canonical")
        counts = row["counts"]
        if not isinstance(counts, dict) or counts.keys() != set(TAXA):
            raise ValueError(
                "Prepared Swedish pollen counts differ from the 16-taxon roster"
            )
        if any(type(value) is not int or value < 0 for value in counts.values()):
            raise ValueError(
                "Prepared Swedish pollen counts must be nonnegative integers"
            )
        all_nisp, closed_nisp = row["all_nisp_count"], row["closed_nisp_count"]
        if (
            type(all_nisp) is not int
            or type(closed_nisp) is not int
            or all_nisp <= 0
            or not 0 <= closed_nisp <= all_nisp
            or closed_nisp != sum(counts.values())
        ):
            raise ValueError("Prepared Swedish pollen denominators do not close")


def _csv_integer(token: str) -> int:
    value = int(token)
    if str(value) != token:
        raise ValueError(
            "Swedish exclusion counts and bin fields require canonical integers"
        )
    return value


def _exclusion_counts(
    content: bytes, profiles: dict[str, dict[str, Any]], width: int
) -> dict[tuple[str, int], Counter[str]]:
    excluded: dict[tuple[str, int], Counter[str]] = defaultdict(Counter)
    with io.StringIO(content.decode("utf-8"), newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if tuple(reader.fieldnames or ()) != EXCLUSION_FIELDS:
            raise ValueError("Swedish pollen exclusion fields differ")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(
                    "Swedish pollen exclusion row does not match its fields"
                )
            dataset = row["dataset_id"]
            profile = profiles.get(dataset)
            if (
                profile is None
                or row["site_id"] != profile["site_id"]
                or row["site"] != profile["site"]
            ):
                raise ValueError("Swedish pollen exclusion site or dataset differs")
            index = _csv_integer(row["age_bin_index"])
            lower = _csv_integer(row["age_bin_lower_cal_bp"])
            upper = _csv_integer(row["age_bin_upper_cal_bp_exclusive"])
            if str(index) not in profile["bins"] or (lower, upper) != (
                index * width,
                (index + 1) * width,
            ):
                raise ValueError(
                    "Swedish pollen exclusion bin or declared bounds differ"
                )
            taxon = row["taxon_native"]
            if taxon in TAXA or taxon not in profile["all_taxa_native"]:
                raise ValueError(
                    "Swedish pollen exclusion is outside the disjoint native roster"
                )
            count = _csv_integer(row["excluded_nisp_count"])
            if count < 0:
                raise ValueError("Negative native pollen count in Swedish exclusion")
            # This CSV holds per-sample contributions without a sample key.
            excluded[(dataset, index)][taxon] += count
    for dataset, profile in profiles.items():
        for key, row in profile["bins"].items():
            if (
                row["closed_nisp_count"] + sum(excluded[(dataset, int(key))].values())
                != row["all_nisp_count"]
            ):
                raise ValueError("Swedish native pollen bin does not close")
    return excluded


def publish(repository: Path, output: Path) -> dict[str, object]:
    """Preserve native NISP denominators and unapproved literal-name leads."""
    repository = repository.resolve()
    parameter_bytes, parameter_id = capture(repository, PARAMETERS)
    config_bytes, config_id = capture(repository, POLLEN / "config.json")
    exclusion_bytes, exclusion_id = capture(repository, POLLEN / "exclusions.csv")
    literal_names = _literal_parameter_names(_json_unique(parameter_bytes))
    config = _json_unique(config_bytes)
    width = _validate_design(config)

    inputs = [parameter_id, config_id, exclusion_id]
    profiles: dict[str, dict[str, Any]] = {}
    for dataset in DATASETS:
        prepared_bytes, prepared_id = capture(
            repository, POLLEN / "prepared" / f"dataset-{dataset}.json"
        )
        inputs.append(prepared_id)
        profile = _json_unique(prepared_bytes)
        _validate_profile(dataset, profile, config["sites"][dataset])
        profiles[dataset] = profile
    excluded = _exclusion_counts(exclusion_bytes, profiles, width)

    rows: list[dict[str, object]] = []
    site_rows: list[dict[str, object]] = []
    for dataset, prepared in profiles.items():
        total = matched = shared = 0
        unmatched: Counter[str] = Counter()
        for index in COMMON_BINS:
            bin_row = prepared["bins"][str(index)]
            native: Counter[str] = Counter(bin_row["counts"])
            native.update(excluded[(dataset, index)])
            denominator = bin_row["all_nisp_count"]
            candidate_count, unmatched_count = partition_reported_counts(
                native, literal_names, denominator
            )
            shared_count = bin_row["closed_nisp_count"]
            unmatched.update(
                {
                    name: count
                    for name, count in native.items()
                    if name not in literal_names
                }
            )
            rows.append(
                {
                    "dataset_id": dataset,
                    "site_id": prepared["site_id"],
                    "site": prepared["site"],
                    "age_bin_index": index,
                    "younger_cal_bp": index * width,
                    "older_cal_bp_exclusive": (index + 1) * width,
                    "all_native_nisp": denominator,
                    "literal_parameter_name_nisp": candidate_count,
                    "unmatched_name_nisp": unmatched_count,
                    "literal_parameter_name_fraction": round(
                        candidate_count / denominator, 6
                    ),
                    "direct_16_taxon_nisp": shared_count,
                    "direct_16_taxon_fraction": round(shared_count / denominator, 6),
                    "lra_admitted": False,
                }
            )
            total += denominator
            matched += candidate_count
            shared += shared_count
        site_rows.append(
            {
                "dataset_id": dataset,
                "site_id": prepared["site_id"],
                "site": prepared["site"],
                "common_bin_count": len(COMMON_BINS),
                "all_native_nisp": total,
                "literal_parameter_name_nisp": matched,
                "literal_parameter_name_fraction": round(matched / total, 6),
                "direct_16_taxon_nisp": shared,
                "direct_16_taxon_fraction": round(shared / total, 6),
                "leading_unmatched_native_names": [
                    {"name": name, "count": count}
                    for name, count in sorted(
                        unmatched.items(), key=lambda item: (-item[1], item[0])
                    )[:10]
                ],
            }
        )
    if len(rows) != 39:
        raise ValueError("Swedish common-bin screen is incomplete")
    csv_text = _csv_text(rows)
    report: dict[str, Any] = {
        "schema_version": "swedish-neotoma-parameter-mass.v1",
        "source_role": "literal_name_candidate_screen",
        "count_unit": "native_NISP",
        "denominator": "all native NISP pollen counts in each source age bin",
        "candidate_parameter_name_count": len(literal_names),
        "common_bin_count": len(rows),
        "site_count": len(site_rows),
        "lra_admitted_samples": 0,
        "scientific_admission_allowed": False,
        "interpretation": (
            "Exact text equality is an unreviewed lead, not taxon equivalence, "
            "PPE/FSP applicability, complete pollen denominator or LRA admission. "
            "The prior-exposed direct-pollen 16-taxon response is a separate subcomposition."
        ),
        "sites": site_rows,
        "inputs": inputs,
        "bins_csv_sha256": hashlib.sha256(csv_text.encode("utf-8")).hexdigest(),
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "bins.csv").write_text(csv_text, encoding="utf-8")
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    """Run the CLI to measure literal LandClim parameter-name mass in Swedish source pollen bins."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = publish(args.repository, args.output)
    print(
        f"{report['common_bin_count']} Swedish pollen bins retain literal "
        "parameter-name mass without LRA admission"
    )


if __name__ == "__main__":
    main()
