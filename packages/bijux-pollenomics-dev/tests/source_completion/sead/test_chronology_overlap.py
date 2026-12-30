"""Exercise the distinction between endpoint compatibility and source identity."""

from copy import deepcopy
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Any
import unittest
from unittest.mock import patch

from bijux_pollenomics_dev.source_completion.sead.chronology_overlap import (
    claim_overlap,
    laboratory_groups,
    retained_account,
    validate_native_owners,
    withdrawal_overlap,
)


def example(
    kind: str, number: int, site: str, start: int | None, end: int | None
) -> tuple[dict[str, Any], dict[str, Any]]:
    table = (
        "tbl_dendro_dates"
        if kind == "dendrochronology"
        else "tbl_analysis_dating_ranges"
    )
    claim_id = f"sead:{site}:{kind}:{number}"
    source = {"time_start_bp": start, "time_end_bp": end}
    claim = {
        "chronology_claim_id": claim_id,
        "claim_type": kind,
        "site_uuid": site,
        "source_table": table,
        "source_record_id": str(number),
        "chronology_eligibility": "eligible",
        "propagation_eligibility": "refused",
        "analysis_entity_id": number,
        "physical_sample_id": number + 100,
        "source_age_value": source,
    }
    review = {
        "chronology_claim_id": claim_id,
        "claim_type": kind,
        "source_table": table,
        "source_record_id": str(number),
        "chronology_eligibility": "eligible",
        "propagation_eligibility": "refused",
        "captured_bp_endpoints": f"{start};{end}"
        if start is not None and end is not None
        else "",
    }
    return review, claim


class ChronologyOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        rows = [
            example("dendrochronology", 1, "a", 10, 10),
            example("dendrochronology", 2, "a", 10, 10),
            example("dating_range", 3, "a", 10, 10),
            example("dating_range", 4, "a", 10, 10),
            example("dating_range", 5, "b", 10, 10),
            example("dendrochronology", 6, "a", None, 10),
        ]
        self.reviews = [row[0] for row in rows]
        self.claims = [row[1] for row in rows]

    def test_preserves_multiplicity_site_and_missing_support(self) -> None:
        account = claim_overlap(self.reviews, self.claims)
        self.assertEqual(account["maximum_possible_pairings"], 2)
        self.assertEqual(account["dendro_with_candidate"], 2)
        self.assertEqual(account["dendro_with_multiple_candidates"], 2)
        self.assertEqual(account["missing_endpoints"], {"dendrochronology": 1})
        missing = account["excluded_missing_endpoints"]
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["claim_id"], "sead:a:dendrochronology:6")
        self.assertEqual(missing[0]["physical_sample_id"], 106)
        self.assertEqual(missing[0]["reason"], "missing_endpoint")
        self.assertEqual(
            withdrawal_overlap(account, claim_id="sead:a:dendrochronology:6"),
            {
                "removed_claims": 1,
                "dendrochronology": 2,
                "dating_range": 3,
                "maximum_possible_pairings": 2,
            },
        )
        group = account["groups"][0]
        self.assertEqual(
            [row["physical_sample_id"] for row in group["dendrochronology"]], [101, 102]
        )
        self.assertEqual(
            withdrawal_overlap(account, claim_id="sead:a:dating_range:3")[
                "maximum_possible_pairings"
            ],
            1,
        )
        self.assertEqual(
            withdrawal_overlap(account, source_table="tbl_analysis_dating_ranges")[
                "maximum_possible_pairings"
            ],
            0,
        )
        self.assertEqual(
            withdrawal_overlap(account, source_table="tbl_dendro_dates")[
                "removed_claims"
            ],
            3,
        )
        with self.assertRaises(ValueError):
            withdrawal_overlap(account, claim_id="missing")

    def test_rejects_source_drift_and_duplicate_claims(self) -> None:
        altered = deepcopy(self.claims)
        altered[0]["source_age_value"]["time_end_bp"] = 11
        with self.assertRaises(ValueError):
            claim_overlap(self.reviews, altered)
        with self.assertRaises(ValueError):
            claim_overlap(self.reviews + self.reviews[:1], self.claims)
        false_review = deepcopy(self.reviews)
        false_review[-1]["captured_bp_endpoints"] = "10;10"
        with self.assertRaises(ValueError):
            claim_overlap(false_review, self.claims)

    def test_same_length_source_substitution_is_refused(self) -> None:
        artifacts = Path(__file__).resolve().parents[5] / "artifacts"
        artifacts.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=artifacts) as temp:
            root = Path(temp)
            (root / "input").write_bytes(b"other")
            expected = hashlib.sha256(b"valid").hexdigest()
            with (
                patch(
                    "bijux_pollenomics_dev.source_completion.sead.chronology_overlap._SOURCES",
                    {"input": expected},
                ),
                self.assertRaisesRegex(ValueError, "source identity"),
            ):
                retained_account(root)

    def test_lab_number_does_not_deduplicate_sample_owners(self) -> None:
        rows: list[dict[str, Any]] = [
            {"geochron_id": 1, "analysis_entity_id": 1, "lab_number": "A", "age": 100},
            {"geochron_id": 2, "analysis_entity_id": 2, "lab_number": "A", "age": 110},
            {"geochron_id": 3, "analysis_entity_id": 3, "lab_number": "B", "age": 100},
            {"geochron_id": 4, "analysis_entity_id": 4, "lab_number": None, "age": 100},
        ]
        entities = [
            {"analysis_entity_id": i, "physical_sample_id": i + 100}
            for i in range(1, 5)
        ]
        samples = [{"physical_sample_id": i + 100} for i in range(1, 5)]
        groups = {
            group["lab_number"]: group["rows"]
            for group in laboratory_groups(rows, entities, samples)
        }
        self.assertEqual([row["physical_sample_id"] for row in groups["A"]], [101, 102])
        self.assertEqual([row["age"] for row in groups["A"]], [100, 110])
        self.assertEqual(groups["B"][0]["age"], groups[None][0]["age"])
        with self.assertRaisesRegex(ValueError, "physical sample owner is absent"):
            laboratory_groups(rows, entities, samples[:-1])

    def test_native_owner_mutation_is_refused(self) -> None:
        review, claim = example("dendrochronology", 1, "a", 10, 10)
        claim["source_age_value"].update(
            {
                "age_type_id": 1,
                "age_older": 10,
                "age_younger": None,
                "age_range": "[10,11)",
            }
        )
        account = claim_overlap([review], [claim])
        native = {
            "dendro_date_id": 1,
            "analysis_entity_id": 1,
            "age_type_id": 1,
            "age_older": 10,
            "age_younger": None,
            "age_range": "[10,11)",
        }
        tables: dict[str, list[dict[str, Any]]] = {
            "tbl_dendro_dates": [native],
            "tbl_analysis_dating_ranges": [],
            "tbl_analysis_values": [],
            "tbl_physical_samples": [
                {"physical_sample_id": 101, "sample_group_id": 10}
            ],
            "tbl_sample_groups": [{"sample_group_id": 10, "site_id": 20}],
            "tbl_sites": [{"site_id": 20, "site_uuid": "a"}],
        }
        entities = [{"analysis_entity_id": 1, "physical_sample_id": 101}]
        validate_native_owners(account, entities, tables)
        entities[0]["physical_sample_id"] = 999
        with self.assertRaises(ValueError):
            validate_native_owners(account, entities, tables)
        entities[0]["physical_sample_id"] = 101
        tables["tbl_sites"][0]["site_uuid"] = "other"
        with self.assertRaises(ValueError):
            validate_native_owners(account, entities, tables)
        tables["tbl_sites"][0]["site_uuid"] = "a"
        missing_review, missing_claim = example("dendrochronology", 1, "a", None, 10)
        missing_claim["source_age_value"].update(claim["source_age_value"])
        missing_claim["source_age_value"]["time_start_bp"] = None
        missing_account = claim_overlap([missing_review], [missing_claim])
        validate_native_owners(missing_account, entities, tables)
        entities[0]["physical_sample_id"] = 999
        with self.assertRaises(ValueError):
            validate_native_owners(missing_account, entities, tables)

    @unittest.skipUnless(
        os.environ.get("BIJUX_SEAD_OVERLAP_SOURCE"), "Retained source not selected"
    )
    def test_retained_claims_and_lab_owners(self) -> None:
        account = retained_account(Path(os.environ["BIJUX_SEAD_OVERLAP_SOURCE"]))
        self.assertEqual(account["dendro_rows"], 5825)
        self.assertEqual(account["dating_range_rows"], 7345)
        self.assertEqual(account["dendro_with_candidate"], 5825)
        self.assertEqual(account["dendro_with_multiple_candidates"], 3978)
        self.assertEqual(account["maximum_possible_pairings"], 5825)
        labs = {
            group["lab_number"]: group["rows"] for group in account["laboratory_groups"]
        }
        for number, count in (("AAR-1511", 43), ("St-5703", 6)):
            self.assertEqual(len(labs[number]), count)
            self.assertEqual(
                len({row["physical_sample_id"] for row in labs[number]}), count
            )
            self.assertNotIn(None, {row["physical_sample_id"] for row in labs[number]})


if __name__ == "__main__":
    unittest.main()
