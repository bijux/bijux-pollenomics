"""Plan every declared site and audit its owners independently from native input."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, TypedDict

from bijux_pollenomics.analysis.lra.completeness.requests import (
    RunKey,
    native_owner_digest,
)
from bijux_pollenomics.collection.sources.landclim.catalog import (
    LANDCLIM_II_EXPECTED_TIME_WINDOW_COUNT,
    time_window_from_tw_filename,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory.reading import (
    _EXPECTED_WINDOWS as _REFERENCE_WINDOWS,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from .native_reference import NativeReference

STAGES = ("observations", "regional_applicability", "local_applicability")


class OwnerDifference(TypedDict):
    """Missing and extra owner tuples for one declared native entity class."""

    missing: list[str]
    extra: list[str]


class FrameAudit(TypedDict):
    """Exact registered/native owner differences without physical admission."""

    equal: bool
    differences: dict[str, OwnerDifference]
    countries: dict[str, int]
    registered_sites_without_scoped_datasets: list[int]
    registered_units_without_scoped_datasets: list[int]
    physical_independence: str


@dataclass(frozen=True, slots=True)
class RegisteredFrame:
    """Independently parsed register owners; countries do not prove physical identity."""

    register_sha256: str
    source_snapshot: str
    sites: tuple[tuple[int, str], ...]
    units: tuple[tuple[int, int], ...]
    datasets: tuple[tuple[int, int, int], ...]
    samples: tuple[tuple[int, int, int, int], ...]

    def owner_digest(self, site: int) -> str:
        """Bind a site to its native dataset, unit and sample owners."""
        if site not in {identity for identity, _country in self.sites}:
            raise ValueError("Unknown planned native site")
        return native_owner_digest(site, self.units, self.datasets, self.samples)


def _id(value: object, kind: str) -> int:
    prefix = f"neotoma:{kind}:"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError("Register owner does not use its native namespace")
    tail = value.removeprefix(prefix)
    if (
        not tail.isascii()
        or not tail.isdecimal()
        or int(tail) < 1
        or str(int(tail)) != tail
    ):
        raise ValueError("Register owner is not a canonical native integer")
    return int(tail)


def _register_owners(
    rows: Sequence[dict[str, Any]], *, digest: str, snapshot: str
) -> RegisteredFrame:
    site_rows: dict[int, str] = {}
    unit_rows: dict[int, tuple[int, int]] = {}
    dataset_rows: dict[int, tuple[int, int, int]] = {}
    sample_rows: dict[int, tuple[int, int, int, int]] = {}
    for row in rows:
        site = _id(row.get("site_id"), "site")
        country = row.get("country_code")
        if not isinstance(country, str) or not country or country != country.strip():
            raise ValueError("Register country disposition is unavailable")
        kind = row.get("entity_kind")
        if kind == "site":
            if (
                site in site_rows
                or type(row.get("source_site_id")) is not int
                or row["source_site_id"] != site
            ):
                raise ValueError("Register site owner is repeated or inconsistent")
            site_rows[site] = country
        elif kind == "collection_unit":
            unit = _id(row.get("collection_unit_id"), "collection-unit")
            if unit in unit_rows:
                raise ValueError("Register collection owner is repeated")
            unit_rows[unit] = (site, unit)
        elif kind == "dataset":
            unit = _id(row.get("collection_unit_id"), "collection-unit")
            dataset = _id(row.get("dataset_id"), "dataset")
            if dataset in dataset_rows:
                raise ValueError("Register dataset owner is repeated")
            dataset_rows[dataset] = (site, unit, dataset)
        elif kind == "sample":
            unit = _id(row.get("collection_unit_id"), "collection-unit")
            dataset = _id(row.get("dataset_id"), "dataset")
            sample = _id(row.get("sample_id"), "sample")
            if sample in sample_rows:
                raise ValueError("Register sample owner is repeated")
            sample_rows[sample] = (site, unit, dataset, sample)
        else:
            raise ValueError("Unknown planned register entity")
    if not site_rows:
        raise ValueError("A nonempty declared source frame is required")
    for row in rows:
        if site_rows.get(_id(row["site_id"], "site")) != row["country_code"]:
            raise ValueError("Register child country disagrees with its site owner")
    if any(site not in site_rows for site, _unit in unit_rows.values()):
        raise ValueError("Register collection lacks a declared site")
    if any(
        unit_rows.get(unit) != (site, unit)
        for site, unit, _dataset in dataset_rows.values()
    ):
        raise ValueError("Register dataset lacks its native collection owner")
    if any(
        dataset_rows.get(dataset) != (site, unit, dataset)
        for site, unit, dataset, _sample in sample_rows.values()
    ):
        raise ValueError("Register sample has a foreign dataset owner")
    return RegisteredFrame(
        digest,
        snapshot,
        tuple(sorted(site_rows.items())),
        tuple(sorted(unit_rows.values())),
        tuple(sorted(dataset_rows.values())),
        tuple(sorted(sample_rows.values())),
    )


def read_registered_frame(path: Path, *, expected_sha256: str) -> RegisteredFrame:
    """Capture one governed Parquet edition without discovering expected keys from jobs."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    from ...swedish_register.coverage import coverage

    content = read_regular_file(path, max_bytes=64 * 1024 * 1024)
    if sha256(content).hexdigest() != expected_sha256:
        raise ValueError("Planned register differs from its pinned source edition")
    table = pq.read_table(pa.BufferReader(content))
    provenance = coverage(table)["provenance"]
    snapshot = provenance.get("source_snapshot")
    if not isinstance(snapshot, str) or not snapshot:
        raise ValueError("Planned register lacks its source snapshot")
    result = _register_owners(
        table.to_pylist(), digest=expected_sha256, snapshot=snapshot
    )
    if read_regular_file(path, max_bytes=64 * 1024 * 1024) != content:
        raise ValueError("Planned register changed during owner capture")
    return result


def reconcile_native_frame(
    native: NativeReference, planned: RegisteredFrame
) -> FrameAudit:
    """Audit declared dataset-derived owners, without inventing unsupplied parents."""
    if (
        native.register_sha256 != planned.register_sha256
        or native.source_snapshot != planned.source_snapshot
    ):
        raise ValueError(
            "Native reference and planned register name different editions"
        )

    def encoded(rows: Sequence[tuple[int, ...]]) -> set[str]:
        return {"/".join(str(value) for value in row) for row in rows}

    pairs = {
        "sites": (
            {str(site) for site in native.sites},
            {str(site) for site, _country in planned.sites},
        ),
        "units": (encoded(native.units), encoded(planned.units)),
        "datasets": (encoded(native.datasets), encoded(planned.datasets)),
        "samples": (encoded(native.samples), encoded(planned.samples)),
    }
    differences: dict[str, OwnerDifference] = {
        kind: {"missing": sorted(expected - actual), "extra": sorted(actual - expected)}
        for kind, (expected, actual) in pairs.items()
    }
    return {
        "equal": all(
            not row["missing"] and not row["extra"] for row in differences.values()
        ),
        "differences": differences,
        "countries": dict(
            sorted(Counter(country for _site, country in planned.sites).items())
        ),
        "registered_sites_without_scoped_datasets": sorted(
            {site for site, _country in planned.sites}
            - {site for site, _unit, _dataset in planned.datasets}
        ),
        "registered_units_without_scoped_datasets": sorted(
            {unit for _site, unit in planned.units}
            - {unit for _site, unit, _dataset in planned.datasets}
        ),
        "physical_independence": "not_established_by_native_ownership",
    }


def source_windows() -> tuple[str, ...]:
    """Use source-owned labels without selecting an age model or admitting a sample."""
    return tuple(
        time_window_from_tw_filename(f"TW{index}.RV.estimates.jun21.csv")
        for index in range(1, LANDCLIM_II_EXPECTED_TIME_WINDOW_COUNT + 1)
    )


def plan_requests(frame: RegisteredFrame) -> tuple[RunKey, ...]:
    """Declare the three top-level stage decisions before any eligibility filter."""
    keys: list[RunKey] = []
    for site, _country in frame.sites:
        digest = frame.owner_digest(site)
        for window in source_windows():
            for stage in STAGES:
                keys.append(
                    RunKey(
                        frame.source_snapshot,
                        "declared_swedish_register",
                        "site",
                        f"neotoma:site:{site}",
                        digest,
                        "no_selected_chronology",
                        window,
                        "ecological_definitions_unreviewed",
                        stage,
                        "declared_source_frame",
                    )
                )
    return tuple(keys)


def native_expected_requests(reference: NativeReference) -> tuple[RunKey, ...]:
    """Derive the independent reference without calling planner cohort or key loops."""
    digests = {site: reference.owner_digest(site) for site in reference.sites}
    return tuple(
        RunKey(
            reference.source_snapshot,
            "declared_swedish_register",
            "site",
            f"neotoma:site:{site}",
            digests[site],
            "no_selected_chronology",
            window,
            "ecological_definitions_unreviewed",
            stage,
            "declared_source_frame",
        )
        for stage in ("observations", "regional_applicability", "local_applicability")
        for window in _REFERENCE_WINDOWS
        for site in reference.sites
    )
