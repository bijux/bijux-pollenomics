"""Exercise the source and refusal boundaries of the private review."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    biskopstorp_correspondence as review,
)
from bijux_pollenomics_dev.source_completion.swedish_site_identity import sheet_rows

ROOT = Path(__file__).resolve().parents[5]


def test_pinned_source_and_materialized_readback(tmp_path: Path) -> None:
    expected = review.inspect(ROOT)
    assert [row["sequence"] for row in expected["positional_leads"]] == [
        "HOLK",
        "KALV",
        "TRAL",
    ]
    assert expected["archive_handle_correspondence"] == "TRAL"
    assert expected["physical_core_identity"] == "not_established"
    assert expected["radius_transfer"] == "refused"
    assert expected["fit_eligibility"] == "not_established"
    # The writer requires a repository-owned artifacts destination.
    source_root = tmp_path / "repository"
    for name in review.SOURCES:
        target = source_root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    (source_root / "artifacts").mkdir()
    target = source_root / "artifacts" / "review"
    digest = review.publish(source_root, target)
    assert digest == sha256((target / "correspondence.json").read_bytes()).hexdigest()
    assert review.read_review(source_root, target) == expected
    with pytest.raises(ReportRebuildError, match="must be absent"):
        review.publish(source_root, target)


@pytest.mark.parametrize("changed", tuple(review.SOURCES))
def test_changed_source_is_refused(tmp_path: Path, changed: str) -> None:
    for name in review.SOURCES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        value = (ROOT / name).read_bytes()
        target.write_bytes(value + b" " if name == changed else value)
    with pytest.raises(ValueError):
        review.inspect(tmp_path)


@pytest.mark.parametrize(
    "field,value",
    [
        ("physical_core_identity", "established"),
        ("radius_transfer", "allowed"),
        ("fit_eligibility", "eligible"),
        ("geometry_time_validity", "established"),
        ("positional_leads", [{"sequence": "TRAL", "source_row": 1044}]),
    ],
)
def test_readback_refuses_altered_scope(
    tmp_path: Path, field: str, value: object
) -> None:
    result = deepcopy(review.inspect(ROOT))
    result[field] = value
    (tmp_path / "correspondence.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )
    (tmp_path / "correspondence.json").chmod(0o600)
    with pytest.raises(ValueError, match="invariants"):
        review.read_review(ROOT, tmp_path)


@pytest.mark.parametrize("kind", ["owner", "unit", "handle", "nested_dataset", "lead"])
def test_changed_owner_or_tie_is_refused_even_with_revised_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    for name in review.SOURCES:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    name = review.TIES if kind == "lead" else review.NEOTOMA
    path = tmp_path / name
    data = json.loads(path.read_bytes())
    if kind == "lead":
        row = next(
            r
            for r in data["tied_sites"]
            if r["neotoma_site_id"] == "neotoma:site:28857"
        )
        row["candidates"].pop()
    else:
        site = next(r["site"] for r in data["rows"] if r["site"]["siteid"] == 28857)
        if kind == "owner":
            site["dataset"]["datasetpi"][0]["contactid"] = 1
        elif kind == "unit":
            site["collectionunit"]["collectionunitid"] = 1
        elif kind == "nested_dataset":
            site["collectionunit"]["dataset"]["datasetid"] = 1
        else:
            site["collectionunit"]["handle"] = "OTHER"
    value = json.dumps(data).encode()
    path.write_bytes(value)
    monkeypatch.setitem(review.SOURCES, name, sha256(value).hexdigest())
    monkeypatch.setitem(review.SOURCE_SIZES, name, len(value))
    with pytest.raises(ValueError):
        review.inspect(tmp_path)


@pytest.mark.parametrize("kind", ["duplicate", "collector", "site"])
def test_workbook_identity_and_collector_are_required(
    monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    def altered(archive: ZipFile, member: str) -> list[tuple[int, dict[str, str]]]:
        rows = sheet_rows(archive, member)
        if kind == "duplicate":
            rows.append(next(row for row in rows if row[0] == 1044))
        else:
            row = next(row for number, row in rows if number == 1044)
            row["J" if kind == "collector" else "A"] = "unrelated"
        return rows

    monkeypatch.setattr(review, "sheet_rows", altered)
    with pytest.raises(ValueError):
        review.inspect(ROOT)


@pytest.mark.parametrize(
    "kind", ["extra", "symlink", "oversized", "malformed", "public"]
)
def test_readback_refuses_nonprivate_or_unowned_products(
    tmp_path: Path, kind: str
) -> None:
    result = review.inspect(ROOT)
    payload = (
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()
    member = tmp_path / "correspondence.json"
    if kind == "symlink":
        member.symlink_to(ROOT / review.TIES)
    else:
        member.write_bytes(
            b"x" * (review.REVIEW_LIMIT + 1)
            if kind == "oversized"
            else b"{"
            if kind == "malformed"
            else payload
        )
        member.chmod(0o644 if kind == "public" else 0o600)
    if kind == "extra":
        (tmp_path / "extra").write_text("unexpected")
    with pytest.raises(ValueError):
        review.read_review(ROOT, tmp_path)
