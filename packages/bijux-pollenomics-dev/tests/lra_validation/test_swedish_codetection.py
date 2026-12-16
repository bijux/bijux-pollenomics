"""Check source-owned pollen witnesses and the pooled-only distinction."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    swedish_codetection as source,
)

ROOT = Path(__file__).resolve().parents[4]


def checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled co-detection checker was not selected")
    return Path(selected)


def test_missing_zero_and_distinct_sample_witnesses() -> None:
    result = source.classify_bin(((1, ((10, 1), (20, 0))), (2, ((20, 2),))))
    assert result["rows"] == [{"left": 10, "right": 20, "witnesses": []}]
    assert result["observations"][0]["reported_cells"] == [
        {"taxon_id": 10, "count": 1},
        {"taxon_id": 20, "count": 0},
    ]
    assert result["observations"][1]["reported_cells"] == [{"taxon_id": 20, "count": 2}]
    same = source.classify_bin(((1, ((10, 1), (20, 2))),))
    assert same["rows"][0]["witnesses"] == [1]
    assert source.classify_bin(((1, ((10, 0),)),))["rows"] == []
    with pytest.raises(ValueError, match="sample identities"):
        source.classify_bin(((1, ((10, 1),)), (1, ((20, 1),))))
    with pytest.raises(ValueError, match="taxon IDs"):
        source.classify_bin(((1, ((10, 1), (10, 2))),))
    with pytest.raises(ValueError, match="taxon IDs"):
        source.classify_bin(((1, ((10, True),)),))
    names: dict[int, str] = {}
    aliases: dict[str, int] = {}
    source._register_taxon(names, aliases, 10, "A")
    with pytest.raises(ValueError, match="Ambiguous"):
        source._register_taxon(names, aliases, 10, "B")
    with pytest.raises(ValueError, match="Ambiguous"):
        source._register_taxon(names, aliases, 20, "A")
    assert names == {10: "A"} and aliases == {"A": 10}


def test_checker_refuses_forged_witness_roster_and_sample() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    bin_ = source.classify_bin(((1, ((10, 1),)), (2, ((20, 1),))))
    request: dict[str, Any] = {
        "bins": [{k: bin_[k] for k in ("taxa", "samples", "rows")}]
    }

    def run(value: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )

    accepted = run(request)
    assert (accepted.returncode, accepted.stdout) == (0, b"codetection-accepted\n")
    for mutation in ("witness", "roster", "sample", "taxon"):
        changed = deepcopy(request)
        bin_value = changed["bins"][0]
        if mutation == "witness":
            bin_value["rows"][0]["witnesses"] = [1]
        elif mutation == "roster":
            bin_value["rows"] = []
        elif mutation == "sample":
            bin_value["samples"][1]["id"] = 1
        else:
            bin_value["taxa"].append(999)
        rejected = run(changed)
        assert rejected.returncode != 0 and rejected.stdout == b"rejected\n"


def test_retained_swedish_source_witnesses_and_bin_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    report = source.source_report(ROOT, binary)
    assert (
        report["sample_count"],
        report["bin_count"],
        len(report["taxon_names"]),
    ) == (228, 54, 221)
    assert (report["same_sample_pairs"], report["pooled_without_reported_witness"]) == (
        35352,
        7018,
    )
    boke = next(
        row
        for row in report["bins"]
        if row["dataset_id"] == "54001" and row["bin_id"] == 1
    )
    assert len(boke["samples"]) == 5
    assert (
        sum(
            row["disposition"] == "pooled-without-reported-witness"
            for row in boke["rows"]
        )
        == 884
    )
    pair = next(
        row for row in boke["rows"] if (row["left"], row["right"]) == (391, 3727)
    )
    assert pair["witnesses"] == []
    assert report["taxon_names"][391] == "Amaranthaceae"
    assert report["taxon_names"][3727] == "Acer campestre-type"
    triple = tuple(boke["taxa"][:3])
    joint = source.checked_joint_witnesses(
        report, dataset="54001", bin_id=1, taxa=triple, checker=binary
    )
    assert joint["witnesses"] == [
        sample["id"]
        for sample in boke["samples"]
        if all(taxon in sample["taxa"] for taxon in triple)
    ]
    assert joint["dataset_id"] == "54001" and joint["bin_id"] == 1
    import sys

    cli = subprocess.run(
        [
            sys.executable,
            "-m",
            source.__name__,
            str(ROOT),
            "--checker",
            str(binary),
            "--dataset",
            "54001",
            "--bin",
            "1",
            "--joint-taxa",
            *(str(t) for t in triple),
        ],
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert cli.returncode == 0, cli.stderr.decode()
    assert json.loads(cli.stdout)["joint_query"] == joint
    selected = source.select_report(report, dataset="54001", bin_id=1)
    assert (selected["sample_count"], selected["bin_count"]) == (5, 1)
    assert selected["pooled_without_reported_witness"] == 884
    assert selected["source_totals"]["sample_count"] == 228
    assert selected["source_totals"]["bin_count"] == 54
    from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
        _swedish_training,
    )

    original = _swedish_training

    def wrong_bin(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        profiles, hashes = original(path)
        bins = profiles["54001"]["bins"]
        sample = bins["1"]["sample_ids"].pop()
        bins["2"]["sample_ids"].append(sample)
        return profiles, hashes

    monkeypatch.setattr(source, "_swedish_training", wrong_bin)
    with pytest.raises(ValueError, match="bin identity"):
        source.source_report(ROOT, binary)


def test_filtered_totals_use_selected_sample_and_bin_pair_identities() -> None:
    def bin_(
        dataset: str, number: int, samples: tuple[source.Sample, ...]
    ) -> dict[str, Any]:
        return {"dataset_id": dataset, "bin_id": number, **source.classify_bin(samples)}

    bins = [
        bin_("a", 1, ((1, ((10, 1), (20, 1))), (2, ((10, 1),)))),
        bin_("a", 2, ((1, ((10, 1),)), (3, ((20, 1),)))),
        bin_("b", 1, ((1, ((10, 1), (20, 1))),)),
    ]
    report: dict[str, Any] = {
        "bins": bins,
        "sample_count": 4,
        "bin_count": 3,
        "same_sample_pairs": 2,
        "pooled_without_reported_witness": 1,
        "source_hashes": {"source": "digest"},
    }
    all_rows = source.select_report(report)
    assert (all_rows["sample_count"], all_rows["bin_count"]) == (4, 3)
    assert all_rows["source_totals"]["sample_count"] == 4
    dataset = source.select_report(report, dataset="a")
    assert (dataset["sample_count"], dataset["bin_count"]) == (3, 2)
    assert (
        dataset["same_sample_pairs"],
        dataset["pooled_without_reported_witness"],
    ) == (1, 1)
    single_bin = source.select_report(report, bin_id=1)
    assert (single_bin["sample_count"], single_bin["bin_count"]) == (3, 2)
    combined = source.select_report(report, dataset="a", bin_id=2)
    assert (combined["sample_count"], combined["bin_count"]) == (2, 1)
    empty = source.select_report(report, dataset="missing")
    assert (empty["sample_count"], empty["bin_count"], empty["bins"]) == (0, 0, [])
    assert empty["source_totals"]["bin_count"] == 3
    assert "full source" in combined["formal_scope"]
    assert report["bins"] == bins
    invalid = deepcopy(report)
    invalid["bins"].append(deepcopy(bins[0]))
    with pytest.raises(ValueError, match="Duplicate"):
        source.select_report(invalid)
    invalid = deepcopy(report)
    invalid["sample_count"] = 9
    with pytest.raises(ValueError, match="totals"):
        source.select_report(invalid)


def test_cli_emits_selected_totals_and_source_scope(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import sys

    one = source.classify_bin(((1, ((10, 1), (20, 1))),))
    two = source.classify_bin(((2, ((10, 1),)), (3, ((20, 1),))))
    report: dict[str, Any] = {
        "bins": [
            {"dataset_id": "a", "bin_id": 1, **one},
            {"dataset_id": "b", "bin_id": 2, **two},
        ],
        "sample_count": 3,
        "bin_count": 2,
        "same_sample_pairs": 1,
        "pooled_without_reported_witness": 1,
    }
    monkeypatch.setattr(
        source, "source_report", lambda _repository, _checker, **_kwargs: report
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "swedish_codetection",
            ".",
            "--checker",
            "checker",
            "--dataset",
            "a",
            "--bin",
            "1",
        ],
    )
    source.main()
    output = json.loads(capsys.readouterr().out)
    assert (output["sample_count"], output["bin_count"]) == (1, 1)
    assert output["source_totals"]["sample_count"] == 3
    assert output["selection"] == {"dataset_id": "a", "bin_id": 1}


def test_missing_completion_checker_controls() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER"))
    bin_ = source.classify_bin(
        ((1, ((10, 1), (20, 0))), (2, ((10, 0), (20, 2))), (3, ((10, 1),)))
    )
    source._check_missing_completions([bin_], binary)
    pair = bin_["rows"][0]
    assert pair["witnesses"] == []
    assert pair["possible_witnesses"] == [3]
    assert pair["completion_status"] == "possible"
    ruled_out = source.classify_bin(((1, ((10, 1), (20, 0))), (2, ((10, 0), (20, 1)))))
    source._check_missing_completions([ruled_out], binary)
    assert ruled_out["rows"][0]["possible_witnesses"] == []
    assert ruled_out["rows"][0]["completion_status"] == "ruled-out"
    observed = source.classify_bin(((1, ((10, 1), (20, 2))),))
    source._check_missing_completions([observed], binary)
    assert observed["rows"][0]["completion_status"] == "reported"
    assert observed["rows"][0]["possible_witnesses"] == [1]

    request: dict[str, Any] = {
        "bins": [
            {
                "samples": [{"id": 1, "cells": [{"taxon": 10, "positive": True}]}],
                "rows": [{"left": 10, "right": 20, "possibleWitnesses": [1]}],
            }
        ]
    }

    def run(value: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )

    accepted = run(request)
    assert (accepted.returncode, accepted.stdout) == (0, b"completion-accepted\n")
    for mutation in (
        "omit",
        "invent",
        "zero",
        "duplicate-sample",
        "duplicate-cell",
        "oversized",
    ):
        changed = deepcopy(request)
        bin_value = changed["bins"][0]
        if mutation == "omit":
            bin_value["rows"][0]["possibleWitnesses"] = []
        elif mutation == "invent":
            bin_value["rows"][0]["possibleWitnesses"] = [1, 2]
        elif mutation == "zero":
            bin_value["samples"][0]["cells"].append({"taxon": 20, "positive": False})
        elif mutation == "duplicate-sample":
            bin_value["samples"].append(deepcopy(bin_value["samples"][0]))
        elif mutation == "duplicate-cell":
            bin_value["samples"][0]["cells"].append({"taxon": 10, "positive": True})
        else:
            changed["bins"] = changed["bins"] * 129
        rejected = run(changed)
        assert rejected.returncode != 0 and rejected.stdout == b"rejected\n"
    malformed = subprocess.run(
        [str(binary)], input=b"not json", capture_output=True, check=False, timeout=60
    )
    assert malformed.returncode != 0 and malformed.stdout == b"rejected\n"


def test_retained_missing_completion_support() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    completion = checker(os.environ.get("BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER"))
    report = source.source_report(ROOT, binary, completion_checker=completion)
    pooled_only = [
        row for bin_ in report["bins"] for row in bin_["rows"] if not row["witnesses"]
    ]
    assert len(pooled_only) == 7018
    assert sum(row["completion_status"] == "possible" for row in pooled_only) == 7018
    assert all(row["possible_witnesses"] for row in pooled_only)
    assert report["completion_check"] == "checked-represented-samples"
    selected = source.select_report(report, dataset="54001", bin_id=1)
    frequency = source.checked_frequency_bounds(
        selected, dataset="54001", bin_id=1, taxa=(391, 3727), checker=completion
    )
    assert frequency["denominator"] == 5
    assert frequency["minimum"] == 0
    assert frequency["maximum"] >= frequency["minimum"]
    import sys

    cli = subprocess.run(
        [
            sys.executable,
            "-m",
            source.__name__,
            str(ROOT),
            "--checker",
            str(binary),
            "--completion-checker",
            str(completion),
            "--dataset",
            "54001",
            "--bin",
            "1",
            "--frequency-taxa",
            "391",
            "3727",
        ],
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert cli.returncode == 0, cli.stderr.decode()
    assert json.loads(cli.stdout)["frequency_query"] == frequency
    assert (
        source.select_report(report, dataset="54001", bin_id=1)["completion_check"]
        == "checked-represented-samples"
    )


def test_pairwise_witnesses_do_not_imply_a_three_taxon_witness() -> None:
    samples: tuple[source.Sample, ...] = (
        (1, ((10, 1), (20, 1))),
        (2, ((10, 1), (30, 1))),
        (3, ((20, 1), (30, 1))),
    )
    result = source.classify_bin(samples)
    assert all(row["witnesses"] for row in result["rows"])
    assert not any(
        {10, 20, 30}.issubset({taxon for taxon, count in cells if count > 0})
        for _, cells in samples
    )


@pytest.mark.parametrize(
    ("returncode", "stdout"),
    [(1, b"completion-accepted\n"), (0, b"completion-accepted"), (0, b"other\n")],
)
def test_completion_receipt_must_be_exact(
    monkeypatch: pytest.MonkeyPatch, returncode: int, stdout: bytes
) -> None:
    bin_ = source.classify_bin(((1, ((10, 1), (20, 1))),))
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], returncode, stdout=stdout
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        source._check_missing_completions([bin_], Path("checker"))


def test_cli_forwards_optional_completion_checker(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import sys

    received: dict[str, Any] = {}
    empty: dict[str, Any] = {
        "bins": [],
        "sample_count": 0,
        "bin_count": 0,
        "same_sample_pairs": 0,
        "pooled_without_reported_witness": 0,
    }

    def report(
        _repository: Path, _checker: Path, *, completion_checker: Path | None
    ) -> dict[str, Any]:
        received["checker"] = completion_checker
        return empty

    monkeypatch.setattr(source, "source_report", report)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "swedish_codetection",
            ".",
            "--checker",
            "co",
            "--completion-checker",
            "completion",
        ],
    )
    source.main()
    assert received["checker"] == Path("completion").resolve()
    assert json.loads(capsys.readouterr().out)["bins"] == []


def test_three_pair_witnesses_do_not_imply_a_common_sample() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    observed = source.classify_bin(
        (
            (1, ((10, 1), (20, 1))),
            (2, ((10, 1), (30, 1))),
            (3, ((20, 1), (30, 1))),
        )
    )
    assert all(row["witnesses"] for row in observed["rows"])
    report = {"bins": [{"dataset_id": "a", "bin_id": 7, **observed}]}
    joint = source.checked_joint_witnesses(
        report, dataset="a", bin_id=7, taxa=(10, 20, 30), checker=binary
    )
    assert joint["witnesses"] == []
    with_same = source.classify_bin(
        (
            (1, ((10, 1), (20, 1))),
            (2, ((10, 1), (20, 1), (30, 1))),
            (3, ((10, 1), (20, 1), (30, 0))),
        )
    )
    report["bins"][0] = {"dataset_id": "a", "bin_id": 7, **with_same}
    assert source.checked_joint_witnesses(
        report, dataset="a", bin_id=7, taxa=(10, 20, 30), checker=binary
    )["witnesses"] == [2]
    for bad in ((10, 10, 30), (10, 20, 999), (True, 20, 30)):
        with pytest.raises(ValueError):
            source.checked_joint_witnesses(
                report, dataset="a", bin_id=7, taxa=bad, checker=binary
            )
    with pytest.raises(ValueError, match="dataset and bin"):
        source.checked_joint_witnesses(
            report, dataset="a", bin_id=8, taxa=(10, 20, 30), checker=binary
        )
    for invalid_bin in (True, 7.0):
        with pytest.raises(ValueError, match="identities"):
            source.checked_joint_witnesses(
                report,
                dataset="a",
                bin_id=cast(Any, invalid_bin),
                taxa=(10, 20, 30),
                checker=binary,
            )
    for invalid_dataset in ("", " a "):
        with pytest.raises(ValueError, match="identities"):
            source.checked_joint_witnesses(
                report,
                dataset=invalid_dataset,
                bin_id=7,
                taxa=(10, 20, 30),
                checker=binary,
            )
    aliased = deepcopy(report)
    aliased["bins"][0]["bin_id"] = True
    with pytest.raises(ValueError, match="dataset and bin"):
        source.checked_joint_witnesses(
            aliased, dataset="a", bin_id=1, taxa=(10, 20, 30), checker=binary
        )
    duplicate = deepcopy(report)
    duplicate["bins"].append(deepcopy(duplicate["bins"][0]))
    with pytest.raises(ValueError, match="dataset and bin"):
        source.checked_joint_witnesses(
            duplicate, dataset="a", bin_id=7, taxa=(10, 20, 30), checker=binary
        )


def test_joint_checker_rejects_forgery_and_keeps_legacy_protocol() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    bin_ = source.classify_bin(((1, ((10, 1), (20, 1), (30, 1))),))
    request: dict[str, Any] = {
        "bins": [{k: bin_[k] for k in ("taxa", "samples", "rows")}],
        "joint_queries": [{"bin": 0, "taxa": [10, 20, 30], "witnesses": [1]}],
    }

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"codetection-joint-accepted\n")
    legacy = deepcopy(request)
    del legacy["joint_queries"]
    assert run(legacy) == (0, b"codetection-accepted\n")
    for field, value in (
        ("witnesses", []),
        ("taxa", [10, 10, 30]),
        ("taxa", [10, 20, 999]),
        ("bin", 1),
    ):
        changed = deepcopy(request)
        changed["joint_queries"][0][field] = value
        assert run(changed) == (1, b"rejected\n")
    changed = deepcopy(request)
    changed["bins"][0]["samples"].append(deepcopy(changed["bins"][0]["samples"][0]))
    assert run(changed) == (1, b"rejected\n")
    malformed_values: tuple[Any, ...] = (None, [], "bad")
    for malformed in malformed_values:
        changed = deepcopy(request)
        changed["joint_queries"] = malformed
        assert run(changed) == (1, b"rejected\n")


def test_frequency_bounds_cover_the_complete_reported_sample_roster() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER"))
    observed = source.classify_bin(
        ((1, ((10, 1), (20, 2))), (2, ((10, 1), (20, 0))), (3, ((10, 1),)), (4, ()))
    )
    report = {"bins": [{"dataset_id": "a", "bin_id": 1, **observed}]}
    result = source.checked_frequency_bounds(
        report, dataset="a", bin_id=1, taxa=(10, 20), checker=binary
    )
    assert (result["denominator"], result["minimum"], result["maximum"]) == (4, 1, 3)
    assert [row["id"] for row in result["lower_completion"]] == [1, 2, 3, 4]
    assert [row["id"] for row in result["upper_completion"]] == [1, 2, 3, 4]
    assert result["lower_completion"][2]["right"] is False
    assert result["upper_completion"][2]["right"] is True
    assert result["upper_completion"][1]["right"] is False
    from itertools import product

    compatible_counts = {
        1 + int(right3) + int(left4 and right4)
        for right3, left4, right4 in product((False, True), repeat=3)
    }
    assert (min(compatible_counts), max(compatible_counts)) == (
        result["minimum"],
        result["maximum"],
    )
    for taxa in ((10, 10), (20, 10), (10, 999)):
        with pytest.raises(ValueError):
            source.checked_frequency_bounds(
                report, dataset="a", bin_id=1, taxa=taxa, checker=binary
            )
    altered = deepcopy(report)
    altered["bins"][0]["samples"][0]["id"] = True
    with pytest.raises(ValueError, match="identities"):
        source.checked_frequency_bounds(
            altered, dataset="a", bin_id=1, taxa=(10, 20), checker=binary
        )
    altered = deepcopy(report)
    altered["bins"][0]["observations"].pop()
    with pytest.raises(ValueError, match="rosters differ"):
        source.checked_frequency_bounds(
            altered, dataset="a", bin_id=1, taxa=(10, 20), checker=binary
        )
    altered = deepcopy(report)
    altered["bins"][0]["observations"][0]["reported_cells"][0]["count"] = 0
    with pytest.raises(ValueError, match="cells differ"):
        source.checked_frequency_bounds(
            altered, dataset="a", bin_id=1, taxa=(10, 20), checker=binary
        )


def test_frequency_checker_refuses_forged_denominator_and_completions() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_MISSING_COMPLETION_CHECKER"))
    request: dict[str, Any] = {
        "bins": [
            {
                "samples": [{"id": 1, "cells": [{"taxon": 10, "positive": True}]}],
                "rows": [{"left": 10, "right": 20, "possibleWitnesses": [1]}],
            }
        ],
        "frequency": {
            "bin": 0,
            "row": 0,
            "denominator": 1,
            "minimum": 0,
            "maximum": 1,
            "lowerCompletion": [{"id": 1, "left": True, "right": False}],
            "upperCompletion": [{"id": 1, "left": True, "right": True}],
        },
    }

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"frequency-accepted\n")
    for field, value in (
        ("denominator", 2),
        ("minimum", 1),
        ("maximum", 0),
        ("bin", 1),
        ("row", 1),
        ("lowerCompletion", []),
    ):
        changed = deepcopy(request)
        changed["frequency"][field] = value
        assert run(changed) == (1, b"rejected\n")
    changed = deepcopy(request)
    changed["frequency"]["upperCompletion"][0]["left"] = False
    assert run(changed) == (1, b"rejected\n")
    for malformed in (None, dict[str, object](), "bad"):
        changed = deepcopy(request)
        changed["frequency"] = malformed
        assert run(changed) == (1, b"rejected\n")
    legacy = deepcopy(request)
    del legacy["frequency"]
    assert run(legacy) == (0, b"completion-accepted\n")


def test_frequency_host_refuses_legacy_checker_acknowledgment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed = source.classify_bin(((1, ((10, 1), (20, 1))),))
    report = {"bins": [{"dataset_id": "a", "bin_id": 1, **observed}]}
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(
            args, 0, b"completion-accepted\n", b""
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        source.checked_frequency_bounds(
            report, dataset="a", bin_id=1, taxa=(10, 20), checker=Path("legacy")
        )
