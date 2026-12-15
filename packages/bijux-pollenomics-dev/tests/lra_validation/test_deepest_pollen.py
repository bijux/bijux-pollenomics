"""Source-bound and exhaustive binary-completion controls."""

from itertools import product
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
    deepest_possibilities,
    retained_depth_diagnostics,
    source_depth_report,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
REPORT = ROOT / "docs/report/propagation/source-first-observed/report.json"
SHA = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"


def test_source_depth_report_exposes_the_complete_retained_cohort() -> None:
    report = source_depth_report(ROOT)
    sites = {site["site_id"]: site["variables"] for site in report["sites"]}
    assert [(site, len(sites[f"neotoma:site:{site}"])) for site in ("12", "3009")] == [
        ("12", 58),
        ("3009", 70),
    ]
    assert [
        sum(len(row["candidate_samples"]) for row in sites[f"neotoma:site:{site}"])
        for site in ("12", "3009")
    ] == [1854, 658]
    assert [
        sum(
            row["unresolved_before_reported_positive"] == 0
            for row in sites[f"neotoma:site:{site}"]
        )
        for site in ("12", "3009")
    ] == [14, 11]
    epilobium = next(
        row
        for row in sites["neotoma:site:12"]
        if row["source_reported_name"] == "Epilobium"
    )
    assert len(epilobium["candidate_samples"]) == 134
    first_candidate = epilobium["candidate_samples"][0]
    assert first_candidate["witness_positive_unknown_sample_ids"] == [
        first_candidate["sample_id"]
    ]
    assert (
        epilobium["candidate_samples"][0]["sample_id"]
        in epilobium["earlier_unknown_sample_ids"]
    )
    assert "256 source-readiness refusals remain" in report["limitations"]
    assert report["checker"] == {"status": "not requested", "variables_checked": 0}


def test_source_depth_report_refuses_a_missing_variable_and_its_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.lra_validation import neotoma_first_observed

    readiness = cast(
        dict[str, Any], neotoma_first_observed.build_neotoma_first_observed(ROOT)
    )
    site = readiness["sites"][0]
    variable = site["feature_sample_inventories"].pop()["variable_id"]
    readiness["attempts"] = [
        row
        for row in readiness["attempts"]
        if (row["site_id"], row["variable_id"]) != (site["site_id"], variable)
    ]
    monkeypatch.setattr(
        neotoma_first_observed, "build_neotoma_first_observed", lambda _root: readiness
    )
    with pytest.raises(ValueError):
        source_depth_report(ROOT)


def test_source_depth_report_refuses_a_later_checker_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.lra_validation import deepest_pollen

    checked: list[tuple[int, str]] = []

    def reject_batch(requests: list[dict[str, object]], checker: str) -> None:
        checked.append((len(requests), checker))
        raise ValueError("checker refused a later member")

    monkeypatch.setattr(deepest_pollen, "_check_deepest_batch", reject_batch)
    with pytest.raises(ValueError, match="later member"):
        source_depth_report(ROOT, checker="chosen-checker")
    assert checked == [(128, "chosen-checker")]


def test_retained_deepest_candidates_and_refusals() -> None:
    raw = REPORT.read_bytes()
    report = json.loads(raw)
    results = retained_depth_diagnostics(raw, SHA)
    assert [
        (site, len(results[f"neotoma:site:{site}"])) for site in ("12", "3009")
    ] == [("12", 58), ("3009", 70)]
    for site, expected_total, fixed in (("12", 1854, 14), ("3009", 658, 11)):
        values = list(results[f"neotoma:site:{site}"].values())
        assert sum(len(value.positions) for value in values) == expected_total
        assert (
            sum(
                len(value.positions) == 1 and not value.no_detection for value in values
            )
            == fixed
        )
    epilobium = next(
        attempt["variable_id"]
        for attempt in report["attempts"]
        if attempt["site_id"] == "neotoma:site:12"
        and attempt["source_reported_name"] == "Epilobium"
    )
    assert len(results["neotoma:site:12"][epilobium].positions) == 134
    assert len(report["attempts"]) == 256
    assert all(
        row["status"] == "refused"
        and row["event"] is None
        and row["estimator_invoked"] is False
        for row in report["attempts"]
    )
    with pytest.raises(ValueError, match="identity"):
        retained_depth_diagnostics(raw + b" ", SHA)


def test_all_small_completions_match_attainable_indices() -> None:
    for length in range(6):
        for states in product((None, False, True), repeat=length):
            unknowns = [i for i, value in enumerate(states) if value is None]
            for minimum in range(len(unknowns) + 1):
                for maximum in range(minimum, len(unknowns) + 1):
                    expected: set[int | None] = set()
                    for fills in product((False, True), repeat=len(unknowns)):
                        if not minimum <= sum(fills) <= maximum:
                            continue
                        filled = list(states)
                        for index, value in zip(unknowns, fills, strict=True):
                            filled[index] = value
                        expected.add(
                            next((i for i, value in enumerate(filled) if value), None)
                        )
                    actual = deepest_possibilities(
                        states,
                        minimum_unknown_positives=minimum,
                        maximum_unknown_positives=maximum,
                    )
                    assert (
                        set(actual.positions)
                        | ({None} if actual.no_detection else set())
                        == expected
                    )


def test_later_unknown_and_leading_resolution() -> None:
    initial = (None, False, None, True, None)
    before = deepest_possibilities(initial)
    assert before.positions == (0, 2, 3) and before.earlier_unknowns == (0, 2)
    assert deepest_possibilities((*initial[:-1], True)).positions == before.positions
    assert deepest_possibilities((True, *initial[1:])).positions == (0,)
    assert deepest_possibilities((False, False, False, True, None)).positions == (3,)
    assert deepest_possibilities((None, None), maximum_unknown_positives=0).no_detection
    assert not deepest_possibilities(
        (None, None), minimum_unknown_positives=1
    ).no_detection
    with pytest.raises(ValueError, match="cardinality"):
        deepest_possibilities((None,), minimum_unknown_positives=2)
    with pytest.raises(ValueError, match="States"):
        deepest_possibilities((0,))  # type: ignore[arg-type]


def test_checked_retained_and_adverse_completions() -> None:
    import os
    import subprocess

    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        checked_deepest_possibilities,
    )

    checker = os.environ.get("BIJUX_LRA_DEEPEST_DETECTION_CHECKER")
    if checker is None:
        pytest.skip("Compiled deepest-detection checker was not selected")
    raw = REPORT.read_bytes()
    source = json.loads(raw)
    retained = retained_depth_diagnostics(raw, SHA)
    report = source_depth_report(ROOT, checker=checker)
    assert report["checker"] == {"status": "accepted", "variables_checked": 128}
    reported = {
        site["site_id"]: {row["variable_id"]: row for row in site["variables"]}
        for site in report["sites"]
    }
    for site in source["sites"]:
        for inventory in site["feature_sample_inventories"]:
            states = tuple(
                None
                if row["observation"] is None
                else row["observation"]["source_value"] > 0
                for row in inventory["rows"]
            )
            expected = deepest_possibilities(states)
            outcome = retained[site["site_id"]][inventory["variable_id"]]
            checked = reported[site["site_id"]][inventory["variable_id"]]
            assert tuple(row["sample_id"] for row in checked["candidate_samples"]) == (
                outcome.candidate_sample_ids
            )
            assert outcome.candidate_sample_ids == tuple(
                inventory["rows"][index]["sample_id"] for index in expected.positions
            )
            for index in expected.earlier_unknowns:
                positive = list(states)
                positive[index] = True
                negative = list(states)
                negative[index] = False
                after_positive = deepest_possibilities(tuple(positive))
                after_negative = deepest_possibilities(tuple(negative))
                assert after_positive.first_reported_positive == index
                assert after_positive.positions == tuple(
                    i for i in expected.earlier_unknowns if i < index
                ) + (index,)
                assert (
                    after_negative.first_reported_positive
                    == expected.first_reported_positive
                )
                assert len(after_negative.earlier_unknowns) + 1 == len(
                    expected.earlier_unknowns
                )
            for candidate, index in zip(
                checked["candidate_samples"], expected.positions, strict=True
            ):
                assert candidate["witness_positive_unknown_sample_ids"] == (
                    [candidate["sample_id"]] if states[index] is None else []
                )
            assert checked["no_detection_witness_positive_unknown_sample_ids"] == (
                [] if expected.no_detection else None
            )
            assert checked["unresolved_before_reported_positive"] == (
                len(outcome.earlier_unknowns)
                if outcome.first_reported_positive is not None
                else None
            )
            assert checked["no_detection_possible"] == outcome.no_detection
            assert outcome.no_detection == expected.no_detection
            assert (
                checked["earlier_unknown_sample_ids"]
                == outcome.earlier_unknown_sample_ids
            )
            assert outcome.earlier_unknown_sample_ids == tuple(
                inventory["rows"][index]["sample_id"]
                for index in expected.earlier_unknowns
            )
    for states in ((None, False, None, True, None), (False, False), (None, None), ()):
        assert checked_deepest_possibilities(states, checker) == deepest_possibilities(
            states
        )
    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        _prepare_checked_deepest,
        checked_deepest_possibilities_batch,
    )

    series = ((None, True), (False, False), ())
    assert checked_deepest_possibilities_batch(series, checker) == tuple(
        deepest_possibilities(states) for states in series
    )
    _, valid = _prepare_checked_deepest((None, True))
    malformed = valid | {"resolutionIndices": []}
    missing_witnesses = {
        key: value for key, value in valid.items() if key != "witnesses"
    }
    missing_reported = valid | {"resolution": {"unknown": 1}}
    for payload in (
        [],
        [valid, malformed],
        [valid, missing_witnesses],
        [valid, missing_reported],
        [valid] * 1025,
    ):
        rejected = subprocess.run(
            [checker],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=60,
            check=False,
        )
        assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    with pytest.raises(ValueError, match="batch"):
        checked_deepest_possibilities_batch((), checker)
    request = {"values": [0, 1, 2], "expected": [2]}
    rejected = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")
    request = {"values": [3], "expected": [0]}
    rejected = subprocess.run(
        [checker],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert (rejected.returncode, rejected.stdout) == (1, b"rejected\n")


def test_rehashed_source_corruption_cannot_bypass_axis_or_refusals() -> None:
    from copy import deepcopy
    from hashlib import sha256

    report = json.loads(REPORT.read_bytes())

    def rejected(corrupt: dict[str, object], reason: str) -> None:
        raw = json.dumps(corrupt).encode()
        with pytest.raises(ValueError, match=reason):
            retained_depth_diagnostics(raw, sha256(raw).hexdigest())

    duplicate = deepcopy(report)
    duplicate["sites"][0]["sample_universe"][0]["source_depth"] = duplicate["sites"][0][
        "sample_universe"
    ][1]["source_depth"]
    rejected(duplicate, "depths must be unique")
    missing = deepcopy(report)
    missing["sites"][0]["feature_sample_inventories"][0]["rows"].pop()
    rejected(missing, "depth axis")
    dropped = deepcopy(report)
    dropped["attempts"].pop()
    rejected(dropped, "attempt roster")
    promoted = deepcopy(report)
    promoted["attempts"][0]["status"] = "accepted"
    rejected(promoted, "refusals")
    invalid = deepcopy(report)
    row = next(
        row
        for row in invalid["sites"][0]["feature_sample_inventories"][0]["rows"]
        if row["observation"] is not None
    )
    row["observation"]["source_value"] = -1
    rejected(invalid, "count ownership or value")


def test_native_source_inventory_matches_readiness() -> None:
    """Bind all observed and unreported cells to the current native files."""
    from hashlib import sha256

    raw = REPORT.read_bytes()
    assert sha256(raw).hexdigest() == SHA
    report = json.loads(raw)
    root = ROOT / "data/neotoma/relational"
    manifest_raw = (root / "manifest.json").read_bytes()
    assert (
        sha256(manifest_raw).hexdigest() == report["source_identity"]["manifest_sha256"]
    )
    manifest = json.loads(manifest_raw)
    assert manifest["build_id"] == report["source_identity"]["build_id"]
    assert (
        manifest["source_snapshot_id"]
        == report["source_identity"]["source_snapshot_id"]
    )
    sites = {site["site_id"] for site in report["sites"]}
    expected = {}
    for site in report["sites"]:
        for inventory in site["feature_sample_inventories"]:
            for row in inventory["rows"]:
                observed = row["observation"]
                if observed is not None:
                    identity = observed["observation_id"]
                    assert identity not in expected
                    expected[identity] = observed
    found = set()
    for surface in report["source_identity"]["verified_native_surfaces"]:
        name = surface["surface"]
        if name not in {"samples", "observations"}:
            continue
        parts = surface["verified_parts"]
        manifest_parts = manifest["surfaces"][name]["parts"]
        assert [
            (part["path"], part["sha256"], part["part_number"], part["row_count"])
            for part in parts
        ] == [
            (part["path"], part["sha256"], part["part_number"], part["row_count"])
            for part in manifest_parts
        ]
        for part in parts:
            data_raw = (root / part["path"]).read_bytes()
            assert sha256(data_raw).hexdigest() == part["sha256"]
            data = json.loads(data_raw)
            assert data["build_id"] == manifest["build_id"]
            assert data["source_snapshot_id"] == manifest["source_snapshot_id"]
            assert len(data["rows"]) == part["row_count"]
            if name == "samples":
                selected = [row for row in data["rows"] if row["site_id"] in sites]
                actual = {row["sample_id"]: row for row in selected}
                samples = [
                    row for site in report["sites"] for row in site["sample_universe"]
                ]
                assert len(actual) == len(selected)
                assert set(actual) == {row["sample_id"] for row in samples}
                for row in samples:
                    assert all(
                        actual[row["sample_id"]][key] == value
                        for key, value in row.items()
                    )
            else:
                for row in data["rows"]:
                    if row["site_id"] not in sites:
                        continue
                    identity = row["observation_id"]
                    assert identity in expected and identity not in found
                    assert all(
                        (
                            part["part_number"]
                            if key == "source_part_number"
                            else row[key]
                        )
                        == value
                        for key, value in expected[identity].items()
                    )
                    found.add(identity)
    assert found == set(expected)
    assert len(found) == 3103


def test_deepest_witness_protocol_rejects_changed_and_missing_rows() -> None:
    import os
    import subprocess

    checker = os.environ.get("BIJUX_LRA_DEEPEST_DETECTION_CHECKER")
    if checker is None:
        pytest.skip("Compiled deepest-detection checker was not selected")
    request = {
        "values": [0, 1, 2],
        "expected": [0, 2],
        "witnesses": [[True, False, True], [False, False, True]],
    }

    def run(payload: object) -> tuple[int, bytes]:
        result = subprocess.run(
            [checker],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"witnesses-accepted\n")
    assert run({"values": request["values"], "expected": request["expected"]}) == (
        0,
        b"accepted\n",
    )
    resolution = {"reported": 2, "unknown": 1}
    complete = request | {"resolution": resolution, "resolutionIndices": [0]}
    assert run(complete) == (0, b"complete-resolution-accepted\n")
    for indices in ([], [1], [0, 0], None):
        assert run(complete | {"resolutionIndices": indices}) == (1, b"rejected\n")
    assert run(request | {"resolution": resolution}) == (
        0,
        b"witnesses-and-resolution-accepted\n",
    )
    assert run(request | {"resolution": {"reported": 1, "unknown": 1}}) == (
        1,
        b"rejected\n",
    )
    assert run(request | {"resolution": {"reported": 2, "unknown": 0}}) == (
        1,
        b"rejected\n",
    )
    assert run(request | {"resolution": None}) == (1, b"rejected\n")
    for witnesses in (
        [[True, True, True], [False, False, True]],
        [[True, False, True]],
        [[False, False, True], [False, False, True]],
        None,
    ):
        assert run(request | {"witnesses": witnesses}) == (1, b"rejected\n")


@pytest.mark.parametrize(
    "response",
    [b"accepted\n", b"witnesses-accepted\n", b"witnesses-and-resolution-accepted\n"],
)
def test_old_checker_acceptance_cannot_claim_witness_validation(
    monkeypatch: pytest.MonkeyPatch, response: bytes
) -> None:
    import subprocess

    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        checked_deepest_possibilities,
    )

    def legacy(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess("old-checker", 0, response, b"")

    monkeypatch.setattr(subprocess, "run", legacy)
    with pytest.raises(ValueError, match="witnesses"):
        checked_deepest_possibilities((None, True), "old-checker")


@pytest.mark.parametrize("response", [b"accepted\n", b"complete-resolution-accepted\n"])
def test_single_checker_acceptance_cannot_claim_batch_validation(
    monkeypatch: pytest.MonkeyPatch, response: bytes
) -> None:
    import subprocess

    from bijux_pollenomics_dev.lra_validation.deepest_pollen import (
        checked_deepest_possibilities_batch,
    )

    def legacy(*args: object, **kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess("old-checker", 0, response, b"")

    monkeypatch.setattr(subprocess, "run", legacy)
    with pytest.raises(ValueError, match="batch checker refused"):
        checked_deepest_possibilities_batch(((None, True),), "old-checker")


def test_depth_diagnostics_refuses_a_later_batch_without_partial_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.lra_validation import deepest_pollen

    variables = [f"v{i}" for i in range(1025)]
    report = {
        "schema_version": "neotoma-source-first-observed-readiness.v1",
        "sites": [
            {
                "site_id": "site",
                "sample_universe": [{"sample_id": "sample", "source_depth": 1}],
                "feature_sample_inventories": [
                    {
                        "variable_id": value,
                        "rows": [{"sample_id": "sample", "observation": None}],
                    }
                    for value in variables
                ],
            }
        ],
        "attempts": [
            {
                "site_id": "site",
                "variable_id": value,
                "chronology_profile": profile,
                "status": "refused",
                "event": None,
                "estimator_invoked": False,
            }
            for value in variables
            for profile in ("native_default", "named_calibrated_alternative")
        ],
    }
    sizes: list[int] = []

    def reject_later(requests: list[dict[str, object]], checker: str) -> None:
        sizes.append(len(requests))
        if len(sizes) == 2:
            raise ValueError("later batch refused")

    monkeypatch.setattr(deepest_pollen, "_check_deepest_batch", reject_later)
    with pytest.raises(ValueError, match="later batch refused"):
        deepest_pollen._depth_diagnostics(report, checker="chosen-checker")
    assert sizes == [1024, 1]
