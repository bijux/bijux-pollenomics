from __future__ import annotations

import unittest

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational import (
    build_neotoma_relational_snapshot,
)
from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
    source_reference_matches,
)
from bijux_pollenomics.collection.sources.neotoma.site_inventory import (
    build_neotoma_site_rows_from_downloads,
)
from tests.support.neotoma import download_row
from tests.support.neotoma.relational_shapes import mapping, nested, rows


@pytest.mark.parametrize(
    ("source_id", "reference", "matches"),
    [
        (None, None, False),
        (False, False, False),
        ("", " ", False),
        (7001, None, False),
        (None, 7001, False),
        (7001, 7002, False),
        (7001, 7001, True),
        (7001, "7001", True),
        (7001.0, 7001, True),
    ],
)
def test_source_reference_requires_present_matching_native_ids(
    source_id: object, reference: object, matches: bool
) -> None:
    assert source_reference_matches(source_id, reference) is matches


class NeotomaDefaultChronologySelectionTests(unittest.TestCase):
    def test_null_chronology_cannot_match_absent_collection_reference(self) -> None:
        source = download_row()
        unit = nested(source, "site", "collectionunit")
        unit["defaultchronology"] = None
        unit["chronologies"] = [
            {
                "chronology": {
                    "chronologyid": None,
                    "chronology": None,
                    "chroncontrols": [{"chroncontrolid": None, "depth": None}],
                }
            }
        ]
        snapshot = build_neotoma_relational_snapshot(
            [source], source_snapshot_id="sha256:fixture", build_id="fixture-build"
        )
        model = rows(snapshot["chronologies"])[0]
        self.assertFalse(model["selected_by_collection_unit_reference"])
        self.assertIsNone(model["source_chronology_id"])
        self.assertEqual(
            model["source_payload"], {"chronologyid": None, "chronology": None}
        )
        self.assertEqual(len(rows(snapshot["chronology_controls"])), 1)
        self.assertEqual(
            sorted(
                (orphan["entity_type"], orphan["reason"])
                for orphan in rows(snapshot["orphans"])
                if orphan["reason"] == "missing_source_identifier"
            ),
            [
                ("chronology", "missing_source_identifier"),
                ("chronology_control", "missing_source_identifier"),
            ],
        )

    def test_site_rows_retain_collection_unit_owned_chronologies(self) -> None:
        site_rows = build_neotoma_site_rows_from_downloads([download_row()])

        dataset = rows(mapping(site_rows[0])["collectionunits"])[0]
        dataset = rows(dataset["datasets"])[0]
        self.assertEqual(dataset["defaultchronology"], 7001)
        self.assertEqual(len(rows(dataset["chronologies"])), 2)
        self.assertEqual(site_rows[0]["chronology_count"], 2)

    def test_explicit_default_coexists_with_other_age_type_default(
        self,
    ) -> None:
        payload = build_neotoma_relational_snapshot(
            [download_row()],
            source_snapshot_id="sha256:fixture",
            build_id="fixture-build",
        )

        selected = {
            chronology["source_chronology_id"]: chronology[
                "selected_by_collection_unit_reference"
            ]
            for chronology in rows(payload["chronologies"])
        }
        source_assertions = {
            chronology["source_chronology_id"]: chronology[
                "source_is_default_assertion"
            ]
            for chronology in rows(payload["chronologies"])
        }
        self.assertEqual(selected, {7001: True, 7002: False})
        self.assertEqual(source_assertions, {7001: True, 7002: True})
        default_conflicts = [
            conflict
            for conflict in rows(payload["conflicts"])
            if conflict["conflict_kind"] == "default_chronology_assertions_conflict"
        ]
        self.assertEqual(default_conflicts, [])

    def test_two_defaults_of_same_age_type_remain_a_conflict(self) -> None:
        row = download_row()
        chronologies = rows(nested(row, "site", "collectionunit")["chronologies"])
        nested(chronologies[1], "chronology", "chronology")["modelagetype"] = (
            "Calibrated radiocarbon years BP"
        )
        payload = build_neotoma_relational_snapshot(
            [row], source_snapshot_id="sha256:fixture", build_id="fixture-build"
        )
        conflicts = [
            conflict
            for conflict in rows(payload["conflicts"])
            if conflict["conflict_kind"] == "default_chronology_assertions_conflict"
        ]
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(
            mapping(conflicts[0]["detail"])["duplicate_default_age_types"],
            {"Calibrated radiocarbon years BP": ["7001", "7002"]},
        )


@pytest.mark.parametrize("_fixture_id", ["SOURCE-002"])
def test_claim_array_order_cannot_choose_the_default_chronology(
    _fixture_id: str,
) -> None:
    row = download_row()
    sample = rows(nested(row, "site", "collectionunit", "dataset")["samples"])[0]
    original = build_neotoma_relational_snapshot(
        [row], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    ages = sample["ages"]
    chronologies = nested(row, "site", "collectionunit")["chronologies"]
    assert isinstance(ages, list) and isinstance(chronologies, list)
    ages.reverse()
    chronologies.reverse()
    reverse = build_neotoma_relational_snapshot(
        [row], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    fields = ("source_age_type", "is_default_chronology", "younger_bp", "older_bp")

    def projected(payload: dict[str, object]) -> dict[str, tuple[object, ...]]:
        return {
            str(claim["source_age_type"]): tuple(claim[field] for field in fields)
            for claim in rows(payload["age_claims"])
        }

    assert projected(original) == projected(reverse)
    assert len(rows(reverse["age_claims"])) == 2


def test_replayed_default_is_not_a_competing_model() -> None:
    from copy import deepcopy

    source = download_row()
    unit = nested(source, "site", "collectionunit")
    values = rows(unit["chronologies"])
    unit["chronologies"] = [*values, deepcopy(values[0])]
    snapshot = build_neotoma_relational_snapshot(
        [source], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    assert not any(
        row["conflict_kind"] == "default_chronology_assertions_conflict"
        for row in rows(snapshot["conflicts"])
    )
    assert len(rows(snapshot["chronologies"])) == 2
    reconciliation = mapping(snapshot["reconciliation"])
    occurrences = mapping(reconciliation["source_occurrence_accounting"])
    chronology = mapping(occurrences["chronologies"])
    assert chronology["registered_occurrences"] == 3
    assert (
        mapping(chronology["excluded_occurrence_counts"])[
            "repeated_identical_entity_record"
        ]
        == 1
    )


def test_replayed_default_cannot_conceal_missing_age_type() -> None:
    from copy import deepcopy

    source = download_row()
    unit = nested(source, "site", "collectionunit")
    values = rows(unit["chronologies"])
    duplicate = deepcopy(values[0])
    nested(duplicate, "chronology", "chronology")["modelagetype"] = None
    unit["chronologies"] = [*values, duplicate]
    snapshot = build_neotoma_relational_snapshot(
        [source], source_snapshot_id="sha256:fixture", build_id="fixture-build"
    )
    assert any(
        row["conflict_kind"] == "default_chronology_assertions_conflict"
        for row in rows(snapshot["conflicts"])
    )
