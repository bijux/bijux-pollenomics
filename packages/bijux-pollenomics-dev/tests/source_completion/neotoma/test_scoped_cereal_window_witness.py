"""Exercise the scoped cereal proof through the actual executable and consumer."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.scoped_cereal_window.checking import (
    Checker,
    _confirmed,
    check_source_request,
)
from bijux_pollenomics_dev.source_completion.neotoma.scoped_cereal_window.requests import (
    Owner,
    Request,
    canonical,
    declared_plan,
    parse_plan,
)
from bijux_pollenomics_dev.source_completion.neotoma.scoped_cereal_window.source import (
    Point,
    Profile,
    Sample,
    point_age,
)

ROOT = Path(__file__).resolve().parents[5]
REQUEST = Request(
    "literal-secale",
    Owner(28869, 39238, 53995, 38418, "LANDCLIM"),
    967,
    "Secale",
    (0, 1000),
    (1000, 3500),
)


def _configured_checker(variable: str) -> Checker:
    """Use the compiled binary installed by the formal owner gate."""
    executable = os.environ.get(variable)
    if executable is None:
        pytest.skip("Scoped cereal window checker is not configured")
    path = Path(executable)
    return Checker(path, sha256(path.read_bytes()).hexdigest())


def _cell(request: Request, count: int = 1) -> dict[str, Any]:
    return {
        "taxonid": request.taxon,
        "variablename": request.label,
        "element": "pollen",
        "elementtype": "pollen",
        "units": "NISP",
        "value": count,
    }


def _profile(request: Request) -> Profile:
    return Profile(
        "c" * 64,
        "d" * 64,
        {
            1: Sample(21, Point("eligible_point", 0), [_cell(request)]),
            2: Sample(22, Point("eligible_point", 999), [_cell(request)]),
            3: Sample(23, Point("eligible_point", 1000), [_cell(request)]),
            4: Sample(24, Point("eligible_point", 3500), [_cell(request)]),
            5: Sample(25, Point("negative_point_withheld", -1), [_cell(request)]),
            6: Sample(26, Point("unsupported_age_interval", None), [_cell(request)]),
            7: Sample(27, Point("eligible_point", 1), []),
            8: Sample(28, Point("eligible_point", 1), [_cell(request, 0)]),
        },
        {},
    )


def _raw(checker: Checker, payload: dict[str, Any] | bytes) -> tuple[int, bytes]:
    result = subprocess.run(
        [str(checker.executable)],
        input=payload if isinstance(payload, bytes) else canonical(payload),
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert not result.stderr
    return result.returncode, result.stdout


def test_compiled_scoped_cereal_windows_keep_exact_edges_and_literal_scope() -> None:
    checker = _configured_checker("BIJUX_LRA_CEREAL_WINDOW_ROSTER_CHECKER")
    requests = declared_plan(ROOT)
    assert len(requests) == 7 and len({item.owner for item in requests}) == 3
    assert len({item.taxon for item in requests}) == 4
    for request in (
        REQUEST,
        replace(
            REQUEST,
            owner=Owner(13338, 14910, 19913, 11516, "EPD 1"),
            taxon=3926,
            label="Secale cereale",
            younger=(999, 1000),
            older=(1000, 3500),
        ),
    ):
        source = _profile(request)
        report = check_source_request(checker, request, source)
        assert report["status"] == "accepted"
        assert report["roster"]["registered_samples"] == 8
        assert report["roster"]["admitted_positive_occurrences"] == 4
        assert report["roster"]["reporting"] == {
            "reported_positive": 6,
            "unreported": 1,
            "reported_zero": 1,
        }
        assert report["witnesses"] == ([1, 3] if request is REQUEST else [2, 3])
        assert [row["window"] for row in report["samples"]][2:6] == [
            "older",
            "outside",
            None,
            None,
        ]
        assert {row["point_status"] for row in report["samples"][4:6]} == {
            "negative_point_withheld",
            "unsupported_age_interval",
        }
    payload, _, _ = _confirmed(_profile(REQUEST), REQUEST)
    payload["older"] = payload["observations"][-1]
    assert _raw(checker, payload) == (1, b"rejected\n")


def test_compiled_scoped_cereal_checker_distinguishes_no_pair_empty_and_malformed() -> (
    None
):
    checker = _configured_checker("BIJUX_LRA_CEREAL_WINDOW_ROSTER_CHECKER")
    cohort = _profile(REQUEST)
    no_pair = replace(cohort, samples={1: cohort.samples[1], 4: cohort.samples[4]})
    empty = replace(
        cohort,
        samples={5: cohort.samples[5], 6: cohort.samples[6], 7: cohort.samples[7]},
    )
    assert (
        check_source_request(checker, REQUEST, no_pair)["status"] == "no_pair_in_roster"
    )
    assert (
        check_source_request(checker, REQUEST, empty)["status"]
        == "empty_positive_roster"
    )
    payload, _, _ = _confirmed(cohort, REQUEST)
    for malformed in (
        b"",
        b"[]",
        b'{"schemaVersion":1,' + canonical(payload)[1:],
        canonical({**payload, "unexpected": True}),
    ):
        assert _raw(checker, malformed) == (4, b"malformed-request\n")
    for malformed_object in ({}, {**payload, "schemaVersion": 2}):
        with pytest.raises(ValueError, match="authorized native roster"):
            check_source_request(checker, REQUEST, cohort, malformed_object)
    forged, _, _ = _confirmed(no_pair, REQUEST)
    forged["younger"] = forged["observations"][0]
    assert _raw(checker, forged) == (1, b"rejected\n")


def test_compiled_scoped_cereal_checker_refuses_substituted_owners_and_occurrences() -> (
    None
):
    checker = _configured_checker("BIJUX_LRA_CEREAL_WINDOW_ROSTER_CHECKER")
    source = _profile(REQUEST)
    payload, _, _ = _confirmed(source, REQUEST)
    controls = []
    for field, wrong in (
        ("site", 28872),
        ("collection", 39241),
        ("dataset", 54001),
        ("chronology", 38422),
        ("taxon", 3926),
        ("taxonPolicy", "unsupported"),
        ("responseSha256", "f" * 64),
    ):
        adversary = json.loads(canonical(payload))
        adversary["observations"][0]["profile"][field] = wrong
        controls.append(adversary)
    for field, wrong in (("occurrenceSample", 31), ("ageTenthsBp", -1), ("count", 0)):
        adversary = json.loads(canonical(payload))
        adversary["observations"][0][field] = wrong
        controls.append(adversary)
    controls.append(
        {
            **payload,
            "observations": [*payload["observations"], payload["observations"][0]],
        }
    )
    controls.append({**payload, "youngerUpper": 1001})
    for adversary in controls:
        assert _raw(checker, adversary) == (1, b"rejected\n")
        with pytest.raises(ValueError, match="authorized native roster"):
            check_source_request(checker, REQUEST, source, adversary)
    forged = json.loads(canonical(payload))
    new_row = {**forged["observations"][0], "sample": 91, "occurrenceSample": 91}
    forged["observations"] = [new_row, *forged["observations"][1:]]
    forged["younger"] = new_row
    assert _raw(checker, forged) == (0, b"cereal-window-pair-accepted\n")
    with pytest.raises(ValueError, match="authorized native roster"):
        check_source_request(checker, REQUEST, source, forged)


def test_source_cereal_witness_refuses_duplicate_native_occurrences_and_unpinned_binary() -> (
    None
):
    checker = _configured_checker("BIJUX_LRA_CEREAL_WINDOW_ROSTER_CHECKER")
    source = _profile(REQUEST)
    admitted = check_source_request(checker, REQUEST, source)
    assert admitted["status"] == "accepted" and admitted["witnesses"] == [1, 3]

    sample = source.samples[1]
    duplicate = replace(
        source,
        samples={
            **source.samples,
            1: replace(sample, observations=[*sample.observations, _cell(REQUEST)]),
        },
    )
    with pytest.raises(ValueError, match="occurrence is duplicated"):
        check_source_request(checker, REQUEST, duplicate)
    with pytest.raises(ValueError, match="build pin"):
        check_source_request(
            replace(checker, expected_sha256="0" * 64), REQUEST, source
        )


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"age": Decimal("110.8")}, Point("eligible_point", 1108)),
        ({"age": Decimal("110.8001")}, Point("unsupported_point_precision", None)),
        ({"age": True}, Point("unsupported_point_precision", None)),
        ({"age": Decimal("-0.1")}, Point("negative_point_withheld", -1)),
        ({"ageolder": 112}, Point("unsupported_age_interval", None)),
        ({"agetype": "Calendar years AD"}, Point("unsupported_source_date", None)),
    ],
)
def test_scoped_cereal_source_retains_exact_age_and_refusal_states(
    change: dict[str, Any],
    expected: Point,
) -> None:
    age = {
        "chronologyid": 38418,
        "chronologyname": "LANDCLIM",
        "agetype": "Calibrated radiocarbon years BP",
        "age": 110,
        "ageolder": None,
        "ageyounger": None,
    } | change
    assert point_age([age], REQUEST.owner) == expected


def test_cereal_request_census_refuses_empty_duplicate_and_inexact_windows() -> None:
    plan = json.loads(
        (
            ROOT
            / "reports/science/pollen-reconstruction/scoped-cereal-window-witness/requests.json"
        ).read_bytes()
    )
    real = plan["requests"][0]
    for rows in (
        [],
        [real, {**real, "id": "duplicate-key"}],
        [{**real, "younger": [0, 1000.1]}],
    ):
        with pytest.raises(ValueError):
            parse_plan(json.dumps({**plan, "requests": rows}).encode())
