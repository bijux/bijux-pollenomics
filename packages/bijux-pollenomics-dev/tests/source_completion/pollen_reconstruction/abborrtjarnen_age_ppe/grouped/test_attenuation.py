"""Source-bound grouping, cancellation and attenuation controls."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.grouped import (
    attenuation as subject,
)

REPOSITORY = Path(__file__).resolve().parents[7]


def source_bytes() -> dict[str, bytes]:
    """Read the seven tracked identities without changing retained outputs."""
    return {
        name: (REPOSITORY / subject.ROOT / name).read_bytes()
        for name in subject.IDENTITIES
    }


def test_retained_tables_bind_all_six_contrasts_and_unique_maximum() -> None:
    rows, requests, maximum = subject._prepare(source_bytes())
    assert len(rows) == 6
    assert len(requests) == 18
    assert maximum["window"] == (4, 5)
    assert Fraction(4930342938, 10**10) < maximum["lower"]
    assert maximum["upper"] < Fraction(4930342941, 10**10)
    assert all(row is maximum or row["upper"] < maximum["lower"] for row in rows)


def test_duplicate_omitted_and_wrong_groupings_are_refused() -> None:
    data = source_bytes()
    protocol = json.loads(data["protocol.json"])
    report = json.loads(data["grouped/report.json"])
    groups = report["groups"]
    for changed in ("duplicate", "omission", "wrong"):
        edited = deepcopy(groups)
        if changed == "duplicate":
            edited[0]["members"].append("Poaceae")
        elif changed == "omission":
            edited[1]["members"].clear()
        else:
            edited[0]["members"].remove("Betula")
            edited[1]["members"].append("Betula")
        with pytest.raises(ValueError):
            subject._partition(protocol["taxon_axis"], edited)


def test_zero_change_and_uncertain_denominator_are_not_ratios() -> None:
    groups = {"g": ("a", "b"), "h": ("c",)}
    zero = {"a": Fraction(), "b": Fraction(), "c": Fraction()}
    assert (
        subject._interval(zero, groups, Fraction())["status"] == "undefined_zero_change"
    )
    assert (
        subject._interval(zero, groups, subject.ALLOWANCE)["status"]
        == "refused_uncertain_denominator"
    )
    unchanged = {"a": Fraction(2), "b": Fraction(3), "c": Fraction(1)}
    bounded = subject._interval(unchanged, groups, Fraction())
    assert bounded["lower"] == bounded["upper"] == 0
    cancelling = {"a": Fraction(2), "b": Fraction(-1), "c": Fraction(1)}
    bounded = subject._interval(cancelling, groups, Fraction())
    assert bounded["lower"] == bounded["upper"] == Fraction(1, 2)


def test_grouped_table_value_substitution_is_refused() -> None:
    data = source_bytes()
    lines = data["grouped/contrasts.csv"].decode().splitlines(keepends=True)
    fields = lines[1].split(",")
    fields[3] = "99"
    lines[1] = ",".join(fields)
    data["grouped/contrasts.csv"] = "".join(lines).encode()
    with pytest.raises(ValueError, match="Grouped table value differs"):
        subject._prepare(data)


def test_native_mean_or_population_substitution_is_refused() -> None:
    data = source_bytes()
    result = json.loads(data["result.json"])
    result["conditional_on_complete"]["mean"][0] += 0.01
    body = json.dumps(result).encode()
    data["result.json"] = data["grouped/source-result.json"] = body
    with pytest.raises(ValueError, match="Native contrast differs from means"):
        subject._prepare(data)
    data = source_bytes()
    report = json.loads(data["grouped/report.json"])
    report["complete_draws"] -= 1
    data["grouped/report.json"] = json.dumps(report).encode()
    with pytest.raises(ValueError, match="Conditional population differs"):
        subject._prepare(data)


def test_reported_maximum_uses_both_tables_not_binary64_roundoff() -> None:
    data = source_bytes()
    report = json.loads(data["grouped/report.json"], parse_float=Decimal)
    rows, _requests, _maximum = subject._prepare(data)
    assert len(report["contrasts"]) == 18
    for row in rows:
        assert 0 <= row["lower"] <= row["upper"] <= 1


def test_retained_directional_checker_and_identity() -> None:
    checker_name = os.environ.get("BIJUX_LRA_DIRECTIONAL_CHECKER")
    if checker_name is None:
        pytest.skip("compiled directional checker not supplied")
    result = subject.verify(REPOSITORY, Path(checker_name))
    assert result["maximum"]["window"] == (4, 5)
    assert result["source_sha256"] == subject.IDENTITIES
    assert len(result["checker_sha256"]) == len(result["python_sha256"]) == 64
    _rows, requests, _maximum = subject._prepare(source_bytes())
    requests[0]["cancellation"] += 1
    changed = subprocess.run(
        [checker_name],
        input=json.dumps(requests),
        text=True,
        capture_output=True,
        check=False,
    )
    assert changed.returncode == 0
    assert json.loads(changed.stdout) != [True] * len(requests)


@pytest.mark.parametrize("changed", ["source", "checker", "runtime"])
def test_mutation_during_checker_is_refused(
    changed: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, body in source_bytes().items():
        path = tmp_path / subject.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    checker, runtime = tmp_path / "checker", tmp_path / "runtime"
    checker.write_bytes(b"controlled checker")
    runtime.write_bytes(b"controlled runtime")
    monkeypatch.setattr(sys, "executable", str(runtime))

    def mutate(_args: list[str], **_kwargs: object) -> SimpleNamespace:
        path = {
            "source": tmp_path / subject.ROOT / "result.json",
            "checker": checker,
            "runtime": runtime,
        }[changed]
        path.write_bytes(path.read_bytes() + b"changed")
        return SimpleNamespace(returncode=0, stdout=json.dumps([True] * 18))

    monkeypatch.setattr(subprocess, "run", mutate)
    with pytest.raises(ValueError, match="changed during checking"):
        subject.verify(tmp_path, checker)


def test_matching_grouped_report_and_csv_tamper_is_refused() -> None:
    """Matching edited grouped tables must still reconcile to native members."""
    import csv
    import io

    data = source_bytes()
    report = json.loads(data["grouped/report.json"])
    report["contrasts"][0]["mean_difference_percentage_points"] = 99
    data["grouped/report.json"] = json.dumps(report).encode()
    text = io.StringIO(data["grouped/contrasts.csv"].decode(), newline="")
    reader = csv.DictReader(text)
    assert reader.fieldnames is not None
    fields = reader.fieldnames
    rows = list(reader)
    rows[0]["mean_difference_percentage_points"] = "99"
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data["grouped/contrasts.csv"] = output.getvalue().encode()
    with pytest.raises(ValueError, match="disagrees with native members"):
        subject._prepare(data)


def test_checker_path_and_boolean_responses_are_strict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The identified checker is executed and integers are not Boolean proof results."""
    for name, body in source_bytes().items():
        path = tmp_path / subject.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    checker, runtime = tmp_path / "checker", tmp_path / "runtime"
    checker.write_bytes(b"controlled checker")
    runtime.write_bytes(b"controlled runtime")
    monkeypatch.setattr(sys, "executable", str(runtime))
    monkeypatch.chdir(tmp_path)
    invoked: list[str] = []

    def wrong_type(args: list[str], **_kwargs: object) -> SimpleNamespace:
        invoked.extend(args)
        return SimpleNamespace(returncode=0, stdout=json.dumps([1] * 18))

    monkeypatch.setattr(subprocess, "run", wrong_type)
    with pytest.raises(ValueError, match="Cancellation checker refused"):
        subject.verify(tmp_path, Path("checker"))
    assert invoked == [str(checker.resolve())]


def test_overlapping_or_unbounded_maximum_is_refused() -> None:
    """Ties or overlapping enclosures do not establish a unique winner."""
    first = {"status": "bounded", "lower": Fraction(1, 4), "upper": Fraction(1, 2)}
    overlap = {"status": "bounded", "lower": Fraction(1, 3), "upper": Fraction(2, 3)}
    with pytest.raises(ValueError, match="Maximum attenuation is unresolved"):
        subject._unique_maximum([first, overlap])
    with pytest.raises(ValueError, match="denominator is unresolved"):
        subject._unique_maximum([first, {"status": "refused_uncertain_denominator"}])
    separated = {"status": "bounded", "lower": Fraction(3, 4), "upper": Fraction(1)}
    assert subject._unique_maximum([first, separated]) is separated


def test_all_retained_box_corners_fit_the_reported_ranges() -> None:
    """An independent exact corner calculation checks all six source boxes."""
    import itertools

    data = source_bytes()
    result = json.loads(data["result.json"], parse_float=Decimal)
    native = {
        (row["younger_window_id"], row["older_window_id"], row["taxon"]): Fraction(
            row["mean_difference"]
        )
        for row in result["conditional_on_complete"]["contrasts"]
    }
    rows, _requests, _maximum = subject._prepare(data)
    taxa = ["Betula", "Pinus sylvestris", "Cyperaceae", "Poaceae", "Juniperus communis"]
    for row in rows:
        younger, older = row["window"]
        values = [native[(younger, older, taxon)] for taxon in taxa]
        for signs in itertools.product((-1, 1), repeat=5):
            perturbed = [
                value + sign * subject.ALLOWANCE
                for value, sign in zip(values, signs, strict=True)
            ]
            denominator = sum(abs(value) for value in perturbed)
            grouped = (
                abs(perturbed[0] + perturbed[1])
                + abs(perturbed[2] + perturbed[3])
                + abs(perturbed[4])
            )
            ratio = 1 - grouped / denominator
            assert row["lower"] <= ratio <= row["upper"]
