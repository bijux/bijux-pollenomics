"""Check KRAG marginal interval dispositions against a compiled Lean checker."""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
    summarize_age_membership,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.source_reading import (
    read_dataset,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.window_checks import (
    check_marginal_windows,
    marginal_request,
)

_SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json")
_SHA256 = "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"


def _check(executable: Path, request: dict[str, object]) -> bool:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (result.returncode, result.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Exact marginal checker failed or returned an invalid response")
    return result.returncode == 0


def _request(young: int | float, old: int | float, overlap: bool) -> dict[str, Any]:
    return marginal_request(Fraction(young), Fraction(old), (2700, 3200), overlap)


def test_krag_native_marginal_membership() -> None:
    selected_checker = os.environ.get("BIJUX_LRA_MARGINAL_CHECKER")
    if selected_checker is None:
        pytest.skip("Compiled Lean marginal checker was not selected")
    executable = Path(selected_checker)
    if hashlib.sha256(_SOURCE.read_bytes()).hexdigest() != _SHA256:
        pytest.fail("Pinned KRAG public source part differs")
    raw = read_dataset(_SOURCE, 23013)
    samples: list[dict[str, Any]] = raw["rows"][0]["site"]["collectionunit"]["dataset"][
        "samples"
    ]
    audit = audit_native_window(
        raw,
        dataset_id=23013,
        collection_unit_id=16622,
        chronology_id=13366,
        window=(2700, 3200),
    )
    checked = read_contributions(
        Path.cwd(),
        sites=("KRAG",),
        include_krageholm_chronology=True,
        krageholm_marginal_checker=executable,
    )["sites"]["KRAG"]["chronology_membership"]
    assert checked["exact_checks"]["marginal_owner_decisions"] == 96
    assert len({row["analysis_unit_id"] for row in checked["owners"]}) == 96
    membership = summarize_age_membership(audit)
    if (
        len(samples),
        len(membership["point_selected_sample_ids"]),
        len(membership["marginal_overlap_sample_ids"]),
        len(membership["marginal_outside_sample_ids"]),
        len(membership["marginal_unknown_sample_ids"]),
    ) != (96, 4, 12, 84, 0):
        pytest.fail("KRAG source roster or membership counts differ")
    source = {row["sampleid"]: row for row in samples}
    assert {row["sample_id"]: row["marginal_status"] for row in checked["owners"]} == {
        row["sample_id"]: row["marginal_status"]
        for row in membership["sample_dispositions"]
    }
    dispositions = {
        row["sample_id"]: row["marginal_status"]
        for row in membership["sample_dispositions"]
    }
    records = audit["age_accounting"]
    if len(source) != 96 or len(records) != 96 or set(source) != set(dispositions):
        pytest.fail("KRAG owner accounting differs")
    requests: list[dict[str, object]] = []
    expected: list[bool] = []
    for record in records:
        sample = source[record["sample_id"]]
        matches = [age for age in sample["ages"] if age.get("chronologyid") == 13366]
        if len(matches) != 1 or record["selected_age_matches"] != matches:
            pytest.fail("KRAG source-to-audit chronology correspondence differs")
        age = matches[0]
        young, old = age["ageyounger"], age["ageolder"]
        if type(young) not in (int, float) or type(old) not in (int, float):
            pytest.fail("KRAG selected bounds are not numeric")
        status = dispositions[record["sample_id"]]
        if status not in ("overlap", "outside"):
            pytest.fail("KRAG marginal disposition is unsupported")
        request = _request(young, old, status == "overlap")
        requests.append(request)
        expected.append(True)
        requests.append({**request, "overlap": not request["overlap"]})
        expected.append(False)
    for young, old, overlap in (
        (2699, 2700, True),
        (3200, 3201, False),
        (3199.5, 3200, True),
    ):
        requests.append(_request(young, old, overlap))
        expected.append(True)
    for request in (
        _request(2701, 2700, False),
        {**_request(2700, 2700, True), "denominator": 0},
    ):
        requests.append(request)
        expected.append(False)
    assert check_marginal_windows(executable, requests) == tuple(expected)
    assert _check(executable, requests[0])
    assert not _check(executable, requests[1])
    for invalid in ([], [requests[0]] * 257, [requests[0], {"young": 1}]):
        result = subprocess.run(
            [str(executable)],
            input=json.dumps(invalid).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (result.returncode, result.stdout) == (1, b"rejected\n")


@pytest.mark.parametrize(
    "receipt",
    [
        b"accepted\n",
        b'{"kind":"marginal-window-verdicts","verdicts":[true]}',
        b'{"kind":"marginal-window-verdicts","verdicts":[true,1]}',
        b'{"kind":"marginal-window-verdicts","verdicts":[true,false],"verdicts":[true,false]}',
        b'{"kind":"other","verdicts":[true,false]}',
        b'{"kind":"marginal-window-verdicts","verdicts":[true,false],"extra":1}',
    ],
)
def test_marginal_batch_refuses_ambiguous_receipts(
    monkeypatch: pytest.MonkeyPatch, receipt: bytes
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=receipt, stderr=b""),
    )
    with pytest.raises(ValueError, match="[Mm]arginal|Duplicate"):
        check_marginal_windows(Path("checker"), [{}, {}])
    with pytest.raises(ValueError, match="batch"):
        check_marginal_windows(Path("checker"), [])
    with pytest.raises(ValueError, match="batch"):
        check_marginal_windows(Path("checker"), [{}] * 257)
