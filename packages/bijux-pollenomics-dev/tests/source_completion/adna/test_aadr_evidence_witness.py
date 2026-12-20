"""Bind the formal AADR checker to decoded records and report decisions."""

from __future__ import annotations

import csv
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[5]
REPORT = ROOT / "reports/science/aadr-nordic-entities"


def _module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def _checker(key: str) -> Path:
    value = os.environ.get(key)
    if not value:
        pytest.skip("The pinned AADR evidence checker is not configured")
    return Path(value).resolve(strict=True)


def test_checked_aadr_report_claims_and_source_witnesses(tmp_path: Path) -> None:
    checker = _checker("BIJUX_LRA_AADR_EVIDENCE_CHECKER")
    fixture = _module("aadr_report_fixtures", REPORT / "test_replay.py")
    observer = _module("aadr_claim_observer", REPORT / "verify_claims.py")
    for index, (pair, expected) in enumerate(
        [
            (
                (("59", "18", "100", "10"), ("59.0", "18.0000", "100.0", "10.00")),
                "review_required",
            ),
            ((("59", "18", "100", "10"), ("", "", "", "")), "review_required"),
            (
                (
                    ("59", "18", "100", "10"),
                    ("59", "18", "100.000000000000000001", "10"),
                ),
                "conflict",
            ),
            ((("59", "18", "bad", ""), ("59", "18", "", "")), "refused"),
        ]
    ):
        for reverse in (False, True):
            root = tmp_path / f"source-{index}-{reverse}"
            version = fixture._release(root, pair[::-1] if reverse else pair)
            fixture._country_products(root, version)
            output = tmp_path / f"report-{index}-{reverse}"
            fixture.replay.run(root, output)
            assert observer.verify(root, output, checker) == 1
            if index == 0 and not reverse:
                source = root / "data/aadr/v66/ho/v66.HO.aadr.PUB.anno"
                original = source.read_bytes()
                source.write_bytes(original + b" ")
                with pytest.raises(ValueError, match="filesize mismatch"):
                    observer.verify(root, output, checker)
                source.write_bytes(original)
                assert sha256(source.read_bytes()).digest() == sha256(original).digest()
            with (output / "decisions.csv").open(
                newline="", encoding="utf-8"
            ) as stream:
                reader = csv.DictReader(stream)
                fieldnames = reader.fieldnames
                rows = list(reader)
            assert rows[0]["chronology_status"] == expected
            rows[0]["chronology_status"] = (
                "conflict" if expected != "conflict" else "review_required"
            )
            buffer = io.StringIO(newline="")
            assert fieldnames is not None
            writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            data = buffer.getvalue().encode("utf-8")
            (output / "decisions.csv").write_bytes(data)
            report = json.loads((output / "report.json").read_bytes())
            report["decision_file"]["bytes"] = len(data)
            report["decision_file"]["sha256"] = sha256(data).hexdigest()
            (output / "report.json").write_text(json.dumps(report))
            with pytest.raises(
                ValueError, match="serialized evidence decision differs"
            ):
                observer.verify(root, output, checker)


def test_checked_aadr_retained_population(tmp_path: Path) -> None:
    del tmp_path
    observer = _module("aadr_retained_observer", REPORT / "verify_claims.py")
    assert (
        observer.verify(ROOT, REPORT, _checker("BIJUX_LRA_AADR_EVIDENCE_CHECKER"))
        == 1325
    )


def test_checker_rejects_contradictory_claims() -> None:
    checker = _checker("BIJUX_LRA_AADR_EVIDENCE_CHECKER")
    row = {
        "coordinates": ["a", "b"],
        "methods": [None, None],
        "means": [None, None],
        "deviations": [None, None],
        "fullDates": [None, None],
        "coordinateConflict": False,
        "chronologyConflict": False,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps({"rows": [row]}).encode(),
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert result.stdout == b"rejected\n"


def _rewrite_report_decisions(output: Path, changes: dict[str, str]) -> None:
    with (output / "decisions.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fieldnames = reader.fieldnames
        rows = list(reader)
    assert fieldnames is not None and len(rows) == 1
    rows[0].update(changes)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buffer.getvalue().encode()
    (output / "decisions.csv").write_bytes(data)
    report = json.loads((output / "report.json").read_bytes())
    report["decision_file"]["bytes"] = len(data)
    report["decision_file"]["sha256"] = sha256(data).hexdigest()
    (output / "report.json").write_text(json.dumps(report))


def _rebind_country_csv(root: Path, output: Path, data: bytes) -> None:
    relative = "docs/report/countries/sweden/sweden_aadr_v66_samples.csv"
    (root / relative).write_bytes(data)
    report = json.loads((output / "report.json").read_bytes())
    entry = next(
        item for item in report["country_sample_products"] if item["path"] == relative
    )
    entry["bytes"] = len(data)
    entry["sha256"] = sha256(data).hexdigest()
    (output / "report.json").write_text(json.dumps(report))


@pytest.mark.parametrize("missing", [False, True])
def test_reidentified_report_refuses_country_coordinate_mismatch(
    tmp_path: Path, missing: bool
) -> None:
    checker = _checker("BIJUX_LRA_AADR_EVIDENCE_CHECKER")
    fixture = _module("aadr_admission_fixture", REPORT / "test_replay.py")
    observer = _module("aadr_admission_observer", REPORT / "verify_claims.py")
    valid = ("59", "18", "100", "10")
    source = ("", "", "100", "10") if missing else valid
    root = tmp_path / "source"
    version = fixture._release(root, (source, source))
    fixture._country_products(root, version)
    output = tmp_path / "report"
    fixture.replay.run(root, output)
    assert observer.verify(root, output, checker) == 1
    csv_path = root / "docs/report/countries/sweden/sweden_aadr_v66_samples.csv"
    if missing:
        donor = tmp_path / "donor"
        donor_version = fixture._release(donor, (valid, valid))
        fixture._country_products(donor, donor_version)
        data = (
            donor / "docs/report/countries/sweden/sweden_aadr_v66_samples.csv"
        ).read_bytes()
        changes = {"decision": "published", "reason": "country_sample_product"}
    else:
        data = csv_path.read_bytes().splitlines(keepends=True)[0]
        changes = {"decision": "excluded", "reason": "coordinate_missing"}
    _rebind_country_csv(root, output, data)
    _rewrite_report_decisions(output, changes)
    with pytest.raises(ValueError, match="coordinate admission differs"):
        observer.verify(root, output, checker)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("coordinate_groups", "3"),
        ("coordinate_group_statuses", "missing"),
        ("coordinate_reconciliation_status", "conflict"),
    ],
)
def test_reidentified_spatial_group_claim_refuses(
    tmp_path: Path, field: str, value: str
) -> None:
    checker = _checker("BIJUX_LRA_AADR_EVIDENCE_CHECKER")
    fixture = _module("aadr_spatial_fixture", REPORT / "test_replay.py")
    observer = _module("aadr_spatial_observer", REPORT / "verify_claims.py")
    root = tmp_path / "source"
    pair = (("59", "18", "100", "10"), ("", "", "", ""))
    version = fixture._release(root, pair)
    fixture._country_products(root, version)
    shutil.copytree(ROOT / "data/boundaries", root / "data/boundaries")
    output = tmp_path / "report"
    fixture.replay.run(root, output, country_support=True)
    assert observer.verify(root, output, checker) == 1
    _rewrite_report_decisions(output, {field: value})
    with pytest.raises(ValueError, match="serialized coordinate groups differ"):
        observer.verify(root, output, checker)
