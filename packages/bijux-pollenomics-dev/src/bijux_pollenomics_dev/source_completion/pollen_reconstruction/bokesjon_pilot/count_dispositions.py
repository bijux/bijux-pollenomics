"""Bind the literal two-taxon pooling panel to the native observation roster."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any, cast

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
    TAXA,
    integer,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.measurements import (
    NumberToken,
    exact_value,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.native import (
    native_occurrences,
)

from .taxa.native import audit_native_window, literal_pollen_dispositions

_PANEL = {(cast(int, taxon["taxon_id"]), cast(str, taxon["label"])) for taxon in TAXA}


def _positive_id(value: object) -> bool:
    return type(value) is int and value > 0


@dataclass(frozen=True)
class ObservationDisposition:
    """One reported occurrence and its stated count status, including nulls."""

    identity: str
    sample_id: int
    analysis_unit_id: int
    native_taxon_id: int | None
    native_label: str | None
    native_metadata: dict[str, object]
    unit: str | None
    numeric_token: str | None
    numeric_status: str | None
    amount: Fraction | None
    represented_nisp: int | None
    category: str
    reason: str


@dataclass(frozen=True)
class WindowCountPartition:
    """The selected source counts consumed by one bounded pollen window."""

    observations: tuple[ObservationDisposition, ...]
    counts_by_sample: dict[int, dict[str, int]]
    unavailable_panel_cells: tuple[dict[str, Any], ...]

    def summary(self) -> dict[str, Any]:
        """Summarize observation and exact value partitions without mixing units."""
        identities: set[str] = set()
        occurrences: Counter[str] = Counter()
        source_values: dict[str, Fraction] = defaultdict(Fraction)
        values: dict[str, dict[str, Fraction]] = defaultdict(
            lambda: defaultdict(Fraction)
        )
        for row in self.observations:
            if row.identity in identities:
                raise ValueError("Duplicate native observation in window dispositions")
            identities.add(row.identity)
            occurrences[row.category] += 1
            if row.unit is not None and row.amount is not None:
                source_values[row.unit] += row.amount
                values[row.unit][row.category] += row.amount
        if any(
            sum(values[unit].values()) != value for unit, value in source_values.items()
        ):
            raise ValueError("Native window values do not close by exact source unit")
        roster = [
            {
                "observation_id": row.identity,
                "sample_id": row.sample_id,
                "analysis_unit_id": row.analysis_unit_id,
                "native_taxon_id": row.native_taxon_id,
                "native_label": row.native_label,
                "native_metadata": row.native_metadata,
                "source_unit": row.unit,
                "numeric_token": row.numeric_token,
                "numeric_status": row.numeric_status,
                "represented_nisp": row.represented_nisp,
                "disposition": row.category,
                "reason": row.reason,
            }
            for row in sorted(self.observations, key=lambda row: row.identity)
        ]
        return {
            "observations": len(identities),
            "occurrence_dispositions": roster,
            "observation_roster_sha256": sha256(
                json.dumps(roster, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
            "observation_dispositions": dict(sorted(occurrences.items())),
            "unavailable_panel_cells": list(self.unavailable_panel_cells),
            "represented_values_by_exact_unit": {
                unit: {key: str(value) for key, value in sorted(buckets.items())}
                for unit, buckets in sorted(values.items())
            },
        }

    def check_represented_nisp(self, checker: Path) -> None:
        """Check the ordered identity projection and integer NISP partition in Lean."""
        rows = sorted(self.observations, key=lambda row: row.identity)
        if not rows or len({row.identity for row in rows}) != len(rows):
            raise ValueError("Native observation roster is empty or duplicated")
        source = []
        observed = []
        claimed = [0] * 6
        for index, row in enumerate(rows):
            amount = row.represented_nisp
            source.append(
                {
                    "id": index,
                    "amount": amount,
                    "outside": False,
                    "excluded": row.category == "excluded",
                    "unmapped": row.category == "unresolved",
                    "unparameterized": False,
                }
            )
            category = (
                0
                if amount is None
                else {"included": 5, "excluded": 2, "unresolved": 3}[row.category]
            )
            observed.append({"id": index, "amount": amount, "category": category})
            if amount is not None:
                claimed[category] += amount
        result = subprocess.run(
            [checker],
            input=json.dumps(
                {"source": source, "observed": observed, "claimed": claimed}
            ).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
        if (result.returncode, result.stdout, result.stderr) != (0, b"accepted\n", b""):
            raise ValueError(
                "Native count disposition checker refused the represented roster"
            )


def _selected_samples(
    decoded: dict[str, Any], dataset: int, owner: dict[str, Any], *, precise: bool
) -> dict[int, dict[str, Any]]:
    def source_id(value: int) -> int | NumberToken:
        return NumberToken(str(value)) if precise else value

    def owned(value: object, expected: int) -> bool:
        return type(value) is type(source_id(expected)) and value == source_id(expected)

    samples: dict[int, dict[str, Any]] = {}
    matches = [
        row["site"]
        for row in decoded["rows"]
        if owned(row["site"]["dataset"]["datasetid"], dataset)
    ]
    if len(matches) != 1:
        raise ValueError("Native count disposition dataset is missing or repeated")
    site = matches[0]
    unit = site["collectionunit"]
    if (
        not owned(site["siteid"], owner["site_id"])
        or not owned(unit["collectionunitid"], owner["collection_unit_id"])
        or not owned(unit["dataset"]["datasetid"], dataset)
    ):
        raise ValueError("Native count disposition differs from the dataset owner")
    source_owners = owner["selected_sample_ids"]
    if any(not _positive_id(identifier) for identifier in source_owners) or len(
        set(source_owners)
    ) != len(source_owners):
        raise ValueError("Native count disposition has an invalid sample owner")
    selected = {source_id(identifier): identifier for identifier in source_owners}
    for row in unit["dataset"]["samples"]:
        identity = row["sampleid"]
        if identity not in selected:
            continue
        key = selected[identity]
        if key in samples or type(identity) is not type(source_id(key)):
            raise ValueError("Native count disposition sample is invalid or repeated")
        samples[key] = row
    if len(samples) != len(owner["selected_sample_ids"]):
        raise ValueError(
            "Native count disposition does not cover every selected sample"
        )
    return samples


def _observed_counts(
    account: dict[str, Any],
) -> dict[tuple[int, int, str], tuple[int, str]]:
    observed: dict[tuple[int, int, str], tuple[int, str]] = {}
    owners = set(account["selected_sample_ids"])
    for taxon in account["taxon_axis"]:
        identifier, label = taxon["taxon_id"], taxon["native_label"]
        for cell in taxon["cells"]:
            if not _positive_id(cell["sample_id"]) or cell["sample_id"] not in owners:
                raise ValueError("Native count cell has an invalid sample owner")
            if cell["state"] not in {"reported_positive", "reported_zero"}:
                if cell["count"] is not None:
                    raise ValueError(
                        "An unavailable native cell cannot contribute counts"
                    )
                continue
            count = cell["count"]
            if (
                not _positive_id(identifier)
                or not isinstance(label, str)
                or not label
                or not integer(count)
                or cell["state"] != ("reported_positive" if count else "reported_zero")
                or len(cell["native_matches"]) != 1
            ):
                raise ValueError(
                    "Reported native cell lacks an exact observation witness"
                )
            key = (cell["sample_id"], identifier, label)
            if key in observed:
                raise ValueError("Native count cell occurs more than once")
            observed[key] = (count, digest(cell["native_matches"][0]))
    return observed


def validate_window_counts(
    content: bytes, account: dict[str, Any]
) -> WindowCountPartition:
    """Reconcile every consumed count against the exact selected native payload."""
    dataset = account["dataset_id"]
    if any(
        not _positive_id(account[key])
        for key in ("site_id", "dataset_id", "collection_unit_id")
    ):
        raise ValueError("Native count disposition requires integral dataset ownership")
    decoded = json.loads(content)
    samples = _selected_samples(decoded, dataset, account, precise=False)
    tokens = _selected_samples(
        json.loads(content, parse_int=NumberToken, parse_float=NumberToken),
        dataset,
        account,
        precise=True,
    )
    observations: list[ObservationDisposition] = []
    seen: set[str] = set()
    expected: dict[tuple[int, int, str], tuple[int, str]] = {}
    counts: dict[int, dict[str, int]] = {}
    analysis_units: set[int] = set()
    unavailable_cells: list[dict[str, Any]] = []
    for sid, sample in samples.items():
        analysis_unit = sample.get("analysisunitid")
        if (
            type(analysis_unit) is not int
            or analysis_unit <= 0
            or analysis_unit in analysis_units
            or tokens[sid].get("analysisunitid") != NumberToken(str(analysis_unit))
        ):
            raise ValueError(
                "Native count disposition requires distinct analysis-unit owners"
            )
        analysis_units.add(analysis_unit)
        data = sample["datum"]
        pollen = literal_pollen_dispositions(data)
        panel: dict[str, int] = {}
        mentioned: set[str] = set()
        counts[sid] = panel
        for index, ((identity, payload, row), token) in enumerate(
            zip(
                native_occurrences(f"neotoma:sample:{sid}", data),
                tokens[sid]["datum"],
                strict=True,
            )
        ):
            if identity in seen:
                raise ValueError("Duplicate native observation in window dispositions")
            seen.add(identity)
            value = exact_value(token.get("value"), present="value" in token)
            unit = row.get("units")
            unit = unit if isinstance(unit, str) else None
            amount = value["exact_numeric_value"]
            fraction = Fraction(amount) if amount is not None else None
            count = row.get("value")
            represented = count if unit == "NISP" and integer(count) else None
            if integer(count) and fraction != count:
                raise ValueError(
                    "Native observation differs from its exact count token"
                )
            tid, label = row.get("taxonid"), row.get("variablename")
            if index in pollen:
                mentioned.update(
                    name
                    for identifier, name in _PANEL
                    if tid == identifier or label == name
                )
            reason = pollen.get(index, "outside_literal_pollen_element")
            if index not in pollen:
                category = "excluded"
            elif reason != "reported_literal_nisp":
                category = "unresolved"
            else:
                if (
                    represented is None
                    or type(tid) is not int
                    or tid <= 0
                    or not isinstance(label, str)
                ):
                    raise ValueError(
                        "Qualified source row does not carry a native count"
                    )
                expected[(sid, tid, label)] = (represented, payload)
                if (tid, label) in _PANEL:
                    category, reason = "included", "reported_native_panel_count"
                    panel[label] = represented
                else:
                    category, reason = "excluded", "outside_two_taxon_panel"
            observations.append(
                ObservationDisposition(
                    identity,
                    sid,
                    analysis_unit,
                    tid if type(tid) is int else None,
                    label if isinstance(label, str) else None,
                    {
                        field: row[field]
                        for field in (
                            "taxonid",
                            "variablename",
                            "element",
                            "elementtype",
                            "context",
                            "units",
                        )
                        if field in row
                    },
                    unit,
                    value["numeric_token"],
                    value["numeric_status"],
                    fraction,
                    represented,
                    category,
                    reason,
                )
            )
        unavailable_cells.extend(
            {
                "sample_id": sid,
                "analysis_unit_id": analysis_unit,
                "native_taxon_id": identifier,
                "native_label": label,
                "status": "unresolved_source_cell"
                if label in mentioned
                else "omitted_source_cell",
            }
            for identifier, label in sorted(_PANEL)
            if label not in panel
        )

    if expected != _observed_counts(account):
        raise ValueError(
            "Native count cells differ from their source observation roster"
        )
    chronology = account.get("chronology_id")
    window = account.get("window")
    if (
        type(chronology) is not int
        or type(window) is not list
        or len(window) != 2
        or any(type(bound) is not int for bound in window)
    ):
        raise ValueError("Native count disposition has an invalid window declaration")
    replayed = audit_native_window(
        decoded,
        dataset_id=dataset,
        collection_unit_id=account["collection_unit_id"],
        chronology_id=chronology,
        window=(window[0], window[1]),
    )
    for field in (
        "selected_sample_ids",
        "taxon_axis",
        "known_window_native_pollen_N",
        "window_native_pollen_N",
    ):
        if digest(account[field]) != digest(replayed[field]):
            raise ValueError(
                f"Native count slot ledger differs from source replay: {field}"
            )
    return WindowCountPartition(tuple(observations), counts, tuple(unavailable_cells))
