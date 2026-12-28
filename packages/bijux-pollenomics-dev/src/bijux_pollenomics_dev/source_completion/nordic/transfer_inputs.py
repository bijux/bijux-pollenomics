"""Admit the blind Nordic transfer inputs and their physical owners."""

from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from functools import cached_property
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path, PurePosixPath
from typing import Any

from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.core.filesystem import read_regular_file

from ..nordic_direct_pollen import (
    RELATIONAL_BUILD,
    SOURCE_SNAPSHOT,
    SWEDISH_DATASETS,
    _site_coordinate,
)
from .nordic_selected_transfer_replay import (
    HISTORICAL_MANIFEST_SHA,
    HISTORICAL_PREPARED,
    RELATIONAL,
)
from .prediction_scope import METHODS

DIRECT = Path("docs/report/regions/nordic/direct-pollen")
REFUSAL = "fewer_than_two_training_site_groups_with_positive_closed_counts"
SiteBin = tuple[str, int]


def digest(body: bytes) -> str:
    """Return the SHA256 of exactly the captured input bytes."""
    return sha256(body).hexdigest()


def read(path: Path) -> bytes:
    """Capture a bounded regular member before interpreting it."""
    return read_regular_file(path, max_bytes=64 * 1024 * 1024)


def read_pinned(path: Path, expected: object) -> bytes:
    """Require a supplied SHA256 before admitting a sealed member."""
    if (
        not isinstance(expected, str)
        or len(expected) != 64
        or any(character not in "0123456789abcdef" for character in expected)
    ):
        raise ValueError(f"Nordic transfer requires a SHA256: {path.name}")
    body = read(path)
    if digest(body) != expected:
        raise ValueError(f"Nordic transfer input differs from its digest: {path.name}")
    return body


def _unique_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate Nordic transfer JSON member: {key}")
        result[key] = value
    return result


def document(body: bytes) -> dict[str, Any]:
    """Parse an already captured JSON object, refusing duplicate members."""
    value = json.loads(body, object_pairs_hook=_unique_members)
    if not isinstance(value, dict):
        raise ValueError("Nordic transfer input must be a JSON object")
    return value


def indexed(rows: list[dict[str, Any]], field: str) -> dict[str, dict[str, Any]]:
    """Index nonempty string identities without dropping duplicate owners."""
    values = {row[field]: row for row in rows}
    if len(values) != len(rows) or any(
        not isinstance(key, str) or not key for key in values
    ):
        raise ValueError(f"Nordic transfer ownership is duplicate or invalid: {field}")
    return values


def coordinate(value: dict[str, Any]) -> SiteCoordinate:
    """Validate original numeric coordinates in the declared geographic CRS."""
    if value.get("crs", "EPSG:4326") not in ("EPSG:4326", "OGC:CRS84"):
        raise ValueError("Nordic transfer coordinates must declare WGS84")
    return SiteCoordinate(latitude=value["latitude"], longitude=value["longitude"])


def site_bin_key(row: dict[str, Any], field: str = "target_site_id") -> SiteBin:
    """Read a native site and integer bin without coercing its identity."""
    site, bin_id = row[field], row["bin_id"]
    if not isinstance(site, str) or type(bin_id) is not int:
        raise ValueError("Nordic transfer requires a native site and integer bin")
    return site, bin_id


def _samples(metadata: dict[str, Any], targets: dict[str, dict[str, Any]]) -> None:
    samples = [
        sample for site in targets.values() for sample in site["candidate_sample_ids"]
    ]
    if (
        len(set(samples)) != len(samples)
        or set(samples) != set(metadata["selected_age_claim_ids"])
        or len(samples) != metadata["candidate_samples"]
    ):
        raise ValueError(
            "Nordic transfer candidates differ from the unique prepared sample roster"
        )


def _targets(
    metadata: dict[str, Any], cohort: list[dict[str, Any]], country: str
) -> dict[str, dict[str, Any]]:
    census = indexed(cohort, "site_id")
    targets = indexed(metadata["sites"], "site_id")
    indexed(metadata["sites"], "group_id")
    _samples(metadata, targets)
    if metadata["country"] != country or targets.keys() != census.keys():
        raise ValueError("Prepared Nordic target countries or site identities changed")
    for site_id, site in targets.items():
        coordinate(site["coordinate"])
        row, bins = census[site_id], site["candidate_bin_ids"]
        if (
            site["country"] != country
            or site["site_name"] != row["site_name"]
            or set(site["dataset_details"]) != set(row["dataset_ids"].split(";"))
            or len(site["candidate_sample_ids"]) != int(row["candidate_samples"])
            or len(set(bins)) != len(bins)
            or any(str(int(bin_id)) != bin_id for bin_id in bins)
            or ";".join(bins) != row["candidate_age_bins"]
        ):
            raise ValueError("Prepared Nordic target ownership or denominator changed")
    return targets


@dataclass(frozen=True)
class PreparedCountry:
    """A country fold with admitted training sources and outcome-blind target sites."""

    training: dict[str, dict[str, Any]]
    metadata: dict[str, Any]
    targets: dict[str, dict[str, Any]]
    digests: dict[str, str]
    fixed_predictions: dict[str, Any]

    @cached_property
    def roster(self) -> dict[SiteBin, dict[str, Any]]:
        """Return the complete prepared target population by native site and bin."""
        return {
            (site_id, int(bin_id)): site
            for site_id, site in self.targets.items()
            for bin_id in site["candidate_bin_ids"]
        }

    @cached_property
    def donors_by_bin(self) -> dict[int, list[dict[str, Any]]]:
        """Retain the original order of positive physical donors in each bin."""
        return {
            int(bin_id): [
                profile
                for profile in self.training.values()
                if bin_id in profile["bins"]
                and profile["bins"][bin_id]["closed_nisp"] > 0
            ]
            for bin_id in {str(bin_id) for _, bin_id in self.roster}
        }

    @cached_property
    def predicted_keys(self) -> set[SiteBin]:
        """Identify the targets with enough independent donors for a prediction."""
        return {key for key in self.roster if len(self.donors_by_bin[key[1]]) >= 2}


def _admit_fixed_geometry(country: str, prepared: PreparedCountry) -> None:
    fixed = prepared.fixed_predictions
    if (
        fixed["schema_version"] != "nordic-direct-pollen-country-held-out.v1"
        or fixed["country"] != country
        or fixed["target_outcome_use"]
        != "No target pollen count profile is present in this process input."
    ):
        raise ValueError(
            "Nordic fixed predictions declare an inconsistent fold or blind role"
        )
    rows = fixed["predictions"]
    if Counter((*site_bin_key(row), row["method"]) for row in rows) != Counter(
        (site, bin_id, method)
        for site, bin_id in prepared.predicted_keys
        for method in METHODS
    ):
        raise ValueError(
            "Nordic fixed prediction coverage differs from the prepared fold"
        )
    for row in rows:
        site = prepared.roster[site_bin_key(row)]
        if (
            row["country"] != country
            or row["target_site_name"] != site["site_name"]
            or row["target_pollen_counts_read"] is not False
            or coordinate(row["target_coordinate_input"])
            != coordinate(site["coordinate"])
        ):
            raise ValueError(
                "Nordic fixed prediction disagrees with prepared target geometry or blind ownership"
            )


@dataclass(frozen=True)
class TransferInputs:
    """A single captured source snapshot shared by prediction and frozen readback."""

    published: dict[str, Any]
    prepared: dict[str, Any]
    manifest_digests: dict[str, str]
    countries: dict[str, PreparedCountry]

    def development_pins(self) -> dict[str, str]:
        """Associate each development role with the source bytes actually admitted."""
        return {
            **self.manifest_digests,
            **{
                f"inputs/training-{code}.json": prepared.digests["training"]
                for code, prepared in self.countries.items()
            },
        }


def _native_sites(
    repository: Path, prepared: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    pins = prepared.get("relational_file_sha256")
    if not isinstance(pins, dict):
        raise ValueError("Nordic preparation lacks native geometry source pins")
    relational = repository / RELATIONAL
    manifest = document(
        read_pinned(relational / "manifest.json", pins.get("manifest.json"))
    )
    if (
        manifest.get("source_snapshot_id") != SOURCE_SNAPSHOT
        or manifest.get("build_id") != RELATIONAL_BUILD
    ):
        raise ValueError("Nordic native geometry source edition differs")
    surface = manifest["surfaces"]["sites"]
    rows = []
    for part in surface["parts"]:
        name, expected = part["path"], part["sha256"]
        path = PurePosixPath(name)
        if (
            path.parent != PurePosixPath("surfaces/sites")
            or path.suffix != ".json"
            or pins.get(name) != expected
        ):
            raise ValueError("Nordic preparation has no matching native site part pin")
        payload = document(read_pinned(relational / name, expected))
        part_rows = payload["rows"]
        if (
            payload.get("surface") != "sites"
            or payload.get("source_snapshot_id") != SOURCE_SNAPSHOT
            or payload.get("build_id") != RELATIONAL_BUILD
            or len(part_rows) != part["row_count"]
        ):
            raise ValueError("Nordic native site part changes its source or census")
        rows.extend(part_rows)
    if not rows or len(rows) != surface["row_count"]:
        raise ValueError("Nordic native site census is incomplete")
    return indexed(rows, "site_id")


def _verify_native_geometry(
    prepared: PreparedCountry, native_sites: dict[str, dict[str, Any]]
) -> None:
    bound_sites: set[str] = set()
    for profile in (*prepared.targets.values(), *prepared.training.values()):
        site_id = profile["site_id"]
        if profile["country"] == "SE":
            dataset = profile.get("dataset_id")
            declaration = (
                SWEDISH_DATASETS.get(dataset) if isinstance(dataset, str) else None
            )
            if (
                declaration is None
                or site_id != declaration["site_id"]
                or profile["group_id"] != f"neotoma-site:{site_id}"
                or profile["record_id"] != f"neotoma-dataset:{dataset}"
            ):
                raise ValueError("Nordic Swedish contributor native identity differs")
            site_id = f"neotoma:site:{site_id}"
        source = native_sites.get(site_id)
        if (
            source is None
            or site_id in bound_sites
            or source["country_code"] != profile["country"]
            or _site_coordinate(source["source_payload"]["geography"])
            != coordinate(profile["coordinate"])
        ):
            raise ValueError(
                "Nordic prepared coordinates differ from native site geometry"
            )
        bound_sites.add(site_id)


def admit_inputs(
    repository: Path, inputs: Path, countries: tuple[str, ...]
) -> TransferInputs:
    """Verify the published study and exact target/training members before any outcome read."""
    published_body = read(repository / DIRECT / "manifest.json")
    prepared_body = read(inputs / "input-manifest.json")
    published, prepared = document(published_body), document(prepared_body)
    if (
        prepared != published["input_identity"]
        or prepared["target_outcomes_in_prediction_inputs"] is not False
    ):
        raise ValueError("Nordic prepared source identity or blind role changed")
    manifest_digests = {
        (DIRECT / "manifest.json").as_posix(): digest(published_body),
        "input-manifest.json": digest(prepared_body),
    }
    native_sites = None
    if (
        manifest_digests[(DIRECT / "manifest.json").as_posix()]
        == HISTORICAL_MANIFEST_SHA
    ):
        pins = HISTORICAL_PREPARED
        if digest(prepared_body) != pins["input-manifest.json"]:
            raise ValueError("Nordic historical preparation identity changed")
    else:
        pins = {
            name.removeprefix("inputs/"): pin
            for name, pin in prepared.get("prepared_file_sha256", {}).items()
            if name.startswith("inputs/")
        }
        native_sites = _native_sites(repository, prepared)
    cohort_body = read_pinned(
        repository / DIRECT / "cohort.csv", published["cohort_sha256"]
    )
    cohort = list(csv.DictReader(StringIO(cohort_body.decode("utf-8"), newline="")))
    indexed(cohort, "site_id")
    if {row["country"] for row in cohort} != set(countries):
        raise ValueError("Published Nordic cohort country population changed")
    admitted: dict[str, PreparedCountry] = {}
    for country in countries:
        bodies = {}
        for kind in ("training", "metadata"):
            name = f"{kind}-{country}.json"
            pin = pins.get(name)
            if not isinstance(pin, str):
                raise ValueError(
                    f"Nordic prepared member lacks an independent source pin: {name}"
                )
            bodies[kind] = read_pinned(inputs / "inputs" / name, pin)
        training, metadata = document(bodies["training"]), document(bodies["metadata"])
        if any(profile["country"] == country for profile in training.values()):
            raise ValueError("Outer target country leaked into training profiles")
        for owner in ("site_id", "group_id", "record_id"):
            indexed(list(training.values()), owner)
        for profile in training.values():
            coordinate(profile["coordinate"])
        targets = _targets(
            metadata, [row for row in cohort if row["country"] == country], country
        )
        if (
            set(targets) & {profile["site_id"] for profile in training.values()}
            or {site["group_id"] for site in targets.values()}
            & {profile["group_id"] for profile in training.values()}
            or metadata["candidate_samples"]
            != prepared["country_candidate_samples"][country]
        ):
            raise ValueError(
                "Nordic prepared transfer folds overlap or change the sample census"
            )
        fixed = document(
            read_pinned(
                repository / DIRECT / f"predictions-{country}.json",
                published["prediction_sha256"][country],
            )
        )
        fold = PreparedCountry(
            training,
            metadata,
            targets,
            {kind: digest(body) for kind, body in bodies.items()},
            fixed,
        )
        _admit_fixed_geometry(country, fold)
        if native_sites is not None:
            _verify_native_geometry(fold, native_sites)
        admitted[country] = fold
    return TransferInputs(published, prepared, manifest_digests, admitted)
