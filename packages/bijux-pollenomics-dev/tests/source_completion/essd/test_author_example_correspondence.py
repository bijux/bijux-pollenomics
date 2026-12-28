"""Route retained two-grid correspondence through qualified source custody."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import importlib.util
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import (
    QualifiedReportSources,
)
from bijux_pollenomics_dev.source_completion.essd import (
    author_example_correspondence as subject,
)
from bijux_pollenomics_dev.source_completion.essd import (
    replay_support,
)


@dataclass(frozen=True)
class Case:
    repository: Path
    source_root: Path
    output: Path
    core: Path
    candidate: Path
    author: Path
    repository_input: Path


@pytest.fixture
def case(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Case:
    repository = tmp_path / "repository"
    (repository / "artifacts/output").mkdir(parents=True)
    core = repository / "core.py"
    core.write_bytes(b"retained correspondence writer")
    inputs = [repository / path for path in subject.REPOSITORY_INPUTS]
    for path in inputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(path.name.encode())
    source_root = tmp_path / "source"
    candidate = source_root / subject.RUN / "report.json"
    author = source_root / subject.REFERENCE / "receipt.json"
    for path in (candidate, author):
        path.parent.mkdir(parents=True)
        path.write_bytes(path.name.encode())
    source_inputs = {
        "external/landclim/two-grid-process/run/run001/report.json": candidate,
        "external/landclim/author-reference/reference/receipt.json": author,
        **{f"external/source-{n:03d}": candidate for n in range(263)},
    }
    qualified = QualifiedReportSources(
        source_root, source_inputs, subject.DESCRIPTOR_SHA256
    )
    monkeypatch.setattr(
        subject, "validated_external_report_sources", lambda *_: qualified
    )
    monkeypatch.setattr(subject, "CORE_PATH", Path("core.py"))
    monkeypatch.setattr(
        subject, "CORE_SHA256", hashlib.sha256(core.read_bytes()).hexdigest()
    )
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda _: SimpleNamespace(origin=str(core))
    )

    def writer(module: str, *, run_name: str) -> None:
        assert module == subject.CORE and run_name == "__main__"
        assert sys.argv[1:3] == ["--run", str(source_root / subject.RUN)]
        assert sys.argv[3:5] == ["--reference", str(source_root / subject.REFERENCE)]
        produced = Path(sys.argv[-1])
        produced.mkdir()
        for name in subject.OUTPUTS:
            (produced / name).write_bytes(name.encode())

    monkeypatch.setattr(runpy, "run_module", writer)

    def support(
        source_repository: Path,
        source_author: Path,
        source_reference: Path,
        products: Path,
    ) -> None:
        assert source_repository == repository
        assert source_author == source_root / subject.REFERENCE.parent / "author"
        assert source_reference == author.parent
        assert {peer.name for peer in products.iterdir()} == set(subject.OUTPUTS)

    monkeypatch.setattr(subject, "verify_support", support)
    return Case(
        repository,
        source_root,
        repository / "artifacts/output/source-products",
        core,
        candidate,
        author,
        inputs[0],
    )


def invoke(case: Case, *, output: Path | None = None, verify: bool = False) -> None:
    subject.run(
        case.repository,
        case.source_root,
        subject.DESCRIPTOR,
        case.output if output is None else output,
        verify=verify,
    )


def test_exact_outputs_and_restored_argv(case: Case) -> None:
    original_argv = sys.argv
    invoke(case)
    assert {path.name for path in case.output.iterdir()} == set(subject.OUTPUTS)
    invoke(case, verify=True)
    assert sys.argv is original_argv


@pytest.mark.parametrize(
    "relative",
    [
        "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        "data/landclim/raw/landclim_sources.json",
        "data/landclim/raw/landclim_ii_contributors.xlsx",
        "docs/report/publication-replay/landclim-published-window-provenance/manifest.json",
    ],
)
def test_changed_public_dependency_after_support_check_refuses_publication(
    case: Case, relative: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def replace_after_check(
        repository: Path, _author: Path, _reference: Path, products: Path
    ) -> None:
        assert {peer.name for peer in products.iterdir()} == set(subject.OUTPUTS)
        path = repository / relative
        path.write_bytes(path.read_bytes() + b"changed after support check")

    monkeypatch.setattr(subject, "verify_support", replace_after_check)
    with pytest.raises(ValueError, match="inputs changed during publication"):
        invoke(case)
    assert not case.output.exists()


@pytest.mark.parametrize("peer", subject.OUTPUTS)
def test_readback_refuses_a_changed_peer(case: Case, peer: str) -> None:
    invoke(case)
    (case.output / peer).write_bytes(b"changed peer")
    with pytest.raises(ValueError, match="correspondence peer differs"):
        invoke(case, verify=True)


def test_actual_retained_replay_reopens_all_qualified_products(tmp_path: Path) -> None:
    """Rebuild and reopen the paired values from the actual retained effort and masks."""
    location = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not location:
        pytest.skip("author-reference capsule not provided")
    root = Path(__file__).resolve().parents[5]
    source_root = Path(location).resolve(strict=True).parents[1]
    output = tmp_path / "replay-products"
    subject.run(root, source_root, subject.DESCRIPTOR, output)
    subject.run(root, source_root, subject.DESCRIPTOR, output, verify=True)
    csv = output / "paper-correspondence.csv"
    body = csv.read_bytes()
    assert len(body.splitlines()) == 14075
    csv.write_bytes(body + body.splitlines(keepends=True)[1])
    with pytest.raises(ValueError, match="correspondence peer differs"):
        subject.run(root, source_root, subject.DESCRIPTOR, output, verify=True)


@pytest.mark.parametrize(
    ("drift", "message"),
    [
        ("window_width", "recorded time-window correspondence differs"),
        ("archive_values", "archive correspondence values differ"),
        ("archive_units", "archive correspondence identity differs"),
        ("archive_edition", "published archive edition differs"),
    ],
)
def test_actual_support_refuses_stale_public_companions(
    drift: str, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep the original public archive independent of altered companion data."""
    location = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not location:
        pytest.skip("author-reference capsule not provided")
    root = Path(__file__).resolve().parents[5]
    source = Path(location).resolve(strict=True)
    original_rows = replay_support._rows
    original_bytes = Path.read_bytes

    def altered_rows(path: Path) -> list[dict[str, str]]:
        rows = original_rows(path)
        if drift == "window_width" and path == root / replay_support._ALIGNMENT:
            rows[1]["author_end_bp"] = "351"
        if path == root / replay_support._PROVENANCE / "paper-correspondence.csv":
            if drift == "archive_values":
                rows[0]["archive"], rows[2]["archive"] = (
                    rows[2]["archive"],
                    rows[0]["archive"],
                )
            if drift == "archive_units":
                rows[0]["unit"] = "fraction"
        return rows

    def altered_bytes(path: Path) -> bytes:
        body = original_bytes(path)
        return body + b"!" if path == root / replay_support._ARCHIVE else body

    monkeypatch.setattr(replay_support, "_rows", altered_rows)
    if drift == "archive_edition":
        monkeypatch.setattr(Path, "read_bytes", altered_bytes)
    with pytest.raises(ValueError, match=message):
        replay_support.verify_support(
            root,
            source / "author",
            source / "reference",
            root
            / "docs/report/publication-replay/landclim-author-example-correspondence",
        )


def test_wrong_descriptor_refused(case: Case) -> None:
    with pytest.raises(ValueError, match="descriptor differs"):
        subject.run(
            case.repository,
            case.source_root,
            Path("configs/ci/other.json"),
            case.output,
        )
    assert not case.output.exists()


def test_outside_artifact_destination_refused(case: Case) -> None:
    with pytest.raises(ReportRebuildError, match="artifact"):
        invoke(case, output=case.repository / "docs/report/result")
    assert not case.output.exists()


def test_changed_writer_refused(case: Case) -> None:
    case.core.write_bytes(b"changed writer")
    with pytest.raises(ValueError, match="writer identity differs"):
        invoke(case)
    assert not case.output.exists()


def test_changed_candidate_during_writer_refused(
    case: Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = runpy.run_module

    def writer(module: str, *, run_name: str) -> None:
        original(module, run_name=run_name)
        case.candidate.write_bytes(b"changed candidate")

    monkeypatch.setattr(runpy, "run_module", writer)
    with pytest.raises(ValueError, match="inputs changed"):
        invoke(case)
    assert not case.output.exists()


def test_extra_output_refused(case: Case, monkeypatch: pytest.MonkeyPatch) -> None:
    original = runpy.run_module

    def writer(module: str, *, run_name: str) -> None:
        original(module, run_name=run_name)
        (Path(sys.argv[-1]) / "extra.json").write_bytes(b"extra")

    monkeypatch.setattr(runpy, "run_module", writer)
    with pytest.raises(ValueError, match="output population differs"):
        invoke(case)
    assert not case.output.exists()
