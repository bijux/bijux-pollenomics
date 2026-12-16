"""Check the Nordic source account's represented first-failure dispositions."""

from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    direct_pollen_measure_strata as account,
)

ROOT = Path(__file__).resolve().parents[5]
REPORT = "docs/report/regions/nordic/direct-pollen/source-measures/report.json"
REPORT_SHA = "1e21777344c5adb5cdd03c7d358a9d58a833b716f158f1c79207a81d0b8b6244"
REASONS = (
    "source_element_labels_not_both_pollen",
    "source_unit_not_native_NISP",
    "source_unit_family_not_count",
    "source_value_not_reported",
    "nonnegative_integer_count_required",
    "source_reported_name_missing",
)


def test_compiled_native_measure_first_failure_on_pinned_rows() -> None:
    """Recompute and check the represented selected observations and all strata."""
    selected_checker = os.environ.get("BIJUX_LRA_NATIVE_MEASURE_DISPOSITION_CHECKER")
    if selected_checker is None:
        pytest.skip("Compiled native measure checker was not selected")
    manifest = json.loads(
        account._read(ROOT, account.MANIFEST_PATH, account.MANIFEST_SHA256)
    )
    identity = manifest["input_identity"]
    screen = json.loads(account._read(ROOT, account.SCREEN_PATH, account.SCREEN_SHA256))
    canonical_screen = json.dumps(
        screen, sort_keys=True, separators=(",", ":")
    ).encode()
    if hashlib.sha256(canonical_screen).hexdigest() != identity["pollen_screen_sha256"]:
        raise ValueError("Pinned screen identity differs")
    pins = identity["relational_file_sha256"]

    def source_rows(part: str) -> list[dict[str, Any]]:
        return account._rows(
            ROOT,
            part,
            pins,
            source_snapshot_id=identity["source_snapshot_id"],
            build_id=identity["relational_build_id"],
        )

    samples = {
        row["sample_id"]: row for row in source_rows("surfaces/samples/part-00001.json")
    }
    chronologies = {
        row["chronology_id"]: row
        for row in source_rows("surfaces/chronologies/part-00001.json")
    }
    ages: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in source_rows("surfaces/age_claims/part-00001.json"):
        if (
            claim["subject_type"] == "sample"
            and claim["comparability_status"] == "comparable"
        ):
            ages[claim["subject_id"]].append(claim)
    targets = account.chosen_target_samples(
        screen["candidate_sample_ids"],
        samples,
        ages,
        chronologies,
        identity["country_candidate_samples"],
    )
    expected_bytes = account._read(ROOT, Path(REPORT), REPORT_SHA)
    expected = json.loads(expected_bytes)
    seen: set[str] = set()
    encoded_batch: list[dict[str, Any]] = []
    categories: list[int] = []
    strata: Counter[tuple[str, str, str, str, str]] = Counter()
    counts = [0] * 7
    batch_count = 0

    def invoke(
        rows: list[dict[str, Any]], claimed: list[int], category_counts: list[int]
    ) -> bool:
        result = subprocess.run(
            [selected_checker],
            input=json.dumps(
                {"rows": rows, "categories": claimed, "counts": category_counts}
            ).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        if (result.returncode, result.stdout) not in (
            (0, b"accepted\n"),
            (1, b"rejected\n"),
        ):
            pytest.fail("Native measure checker protocol differs", pytrace=False)
        return result.returncode == 0

    def flush() -> None:
        nonlocal batch_count
        if encoded_batch:
            if not invoke(encoded_batch, categories, counts):
                pytest.fail(
                    "Native measure checker refused a represented batch", pytrace=False
                )
            batch_count += 1
            encoded_batch.clear()
            categories.clear()
            counts[:] = [0] * 7

    def observations() -> Any:
        for part in sorted(
            path for path in pins if path.startswith("surfaces/observations/")
        ):
            for row in source_rows(part):
                if row["sample_id"] in targets:
                    oid = row["observation_id"]
                    if not isinstance(oid, str) or not oid or oid in seen:
                        raise ValueError("Observation identity missing or duplicated")
                    seen.add(oid)
                    value = row.get("source_value")
                    name = row.get("source_reported_name")
                    flags = [
                        row.get("source_element") == "pollen"
                        and row.get("source_element_type") == "pollen",
                        row.get("source_unit") == "NISP",
                        row.get("unit_family") == "count",
                        row.get("detection_status") == "reported_value",
                        type(value) is int and value >= 0,
                        isinstance(name, str) and bool(name.strip()),
                    ]
                    category = next(
                        (index for index, flag in enumerate(flags) if not flag), 6
                    )
                    encoded_batch.append(
                        dict(
                            zip(
                                (
                                    "id",
                                    "element",
                                    "unit",
                                    "family",
                                    "reported",
                                    "count",
                                    "name",
                                ),
                                (len(seen) - 1, *flags),
                                strict=True,
                            )
                        )
                    )
                    categories.append(category)
                    counts[category] += 1
                    reason = REASONS[category] if category < 6 else "accepted"
                    unit = json.dumps(
                        row["source_unit"],
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    family = json.dumps(
                        row["unit_family"],
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    strata[
                        (
                            row["country_code"],
                            unit,
                            family,
                            "accepted" if category == 6 else "refused",
                            reason,
                        )
                    ] += 1
                    if len(encoded_batch) == 512:
                        flush()
                yield row
        flush()

    groups, summary = account.account_rows(observations(), targets)
    assert len(seen) == 174970 and len(strata) == len(groups) == 22 and batch_count > 1
    assert summary == expected["summary"] and groups == expected["strata"]
    actual = {
        (
            row["country_code"],
            row["source_unit_json"],
            row["unit_family_json"],
            row["decision"],
            row["decision_reason"] or "accepted",
        ): row["observation_count"]
        for row in groups
    }
    assert dict(strata) == actual
    valid = {
        "id": 1,
        "element": True,
        "unit": True,
        "family": True,
        "reported": True,
        "count": True,
        "name": True,
    }
    assert invoke([valid], [6], [0, 0, 0, 0, 0, 0, 1])
    assert not invoke([valid], [5], [0, 0, 0, 0, 0, 0, 1])
    assert not invoke([valid, valid], [6, 6], [0, 0, 0, 0, 0, 0, 2])
    assert not invoke([], [], [0] * 7)
    fields = ("element", "unit", "family", "reported", "count", "name")
    for index, field in enumerate(fields):
        altered = {**valid, **dict.fromkeys(fields[index:], False)}
        bucket_counts = [0] * 7
        bucket_counts[index] = 1
        assert invoke([altered], [index], bucket_counts), field
        assert not invoke([altered], [6], [0, 0, 0, 0, 0, 0, 1]), field
    assert not invoke([valid], [6], [0, 0, 0, 0, 0, 1, 0])
    assert not invoke(
        [dict(valid, id=2), dict(valid, id=1)], [6, 6], [0, 0, 0, 0, 0, 0, 2]
    )
    oversized = [dict(valid, id=index) for index in range(513)]
    assert not invoke(oversized, [6] * 513, [0, 0, 0, 0, 0, 0, 513])
