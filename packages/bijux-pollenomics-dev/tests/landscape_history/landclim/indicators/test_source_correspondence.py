"""Published component admission at the actual indicator workflow boundary."""

from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.indicators import workflow
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    CellWindow,
    load_cells,
)

from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
)

ROOT = next(
    parent
    for parent in Path(__file__).resolve().parents
    if (parent / "configs").is_dir()
)


@pytest.fixture(scope="module")
def source_cells() -> tuple[CellWindow, ...]:
    """Load the retained normalized cells used by the real source verifier."""
    return load_cells(ROOT)


def test_real_retained_product_binds_published_components() -> None:
    """Verify the unchanged 2,250-row calculation and predecessor receipt."""
    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="indicator-published-source-", dir=ROOT / "artifacts"
    ) as directory:
        output = workflow.run(ROOT, Path(directory) / "product")
        result = json.loads((output / "summary.json").read_bytes())
        assert result["status"] == "complete"
        assert result["trajectory_row_count"] == 2250
        retained = (
            ROOT
            / "reports/science/swedish-landscape-history/agricultural-indicators/trajectories.csv"
        )
        if (output / "trajectories.csv").read_bytes() != retained.read_bytes():
            pytest.fail("retained indicator trajectory replay differs", pytrace=False)
        assert result["baseline_statistics_verified"] == 20250
        assert PREDECESSOR_RECEIPT in {row["path"] for row in result["input_pins"]}


@pytest.mark.parametrize(
    "alteration", ["component_swap", "standard_error", "grid", "window"]
)
def test_indicator_rejects_inconsistent_source_before_output(
    alteration: str,
    source_cells: tuple[CellWindow, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A changed represented component cannot inherit the published identity."""
    selected = next(
        i
        for i, cell in enumerate(source_cells)
        if cell.status == "eligible"
        and cell.estimates["Secale"] != cell.estimates["Cerealia.t"]
    )
    cell = source_cells[selected]
    if alteration == "component_swap":
        means = dict(cell.estimates)
        means["Secale"], means["Cerealia.t"] = means["Cerealia.t"], means["Secale"]
        changed = replace(cell, estimates=means)
    elif alteration == "standard_error":
        errors = dict(cell.standard_errors)
        errors["Secale"] += 1.0
        changed = replace(cell, standard_errors=errors)
    elif alteration == "grid":
        changed = replace(cell, grid_id="not-a-published-grid")
    else:
        changed = replace(cell, older_bp=cell.older_bp + 1)
    modified = source_cells[:selected] + (changed,) + source_cells[selected + 1 :]
    monkeypatch.setattr(workflow, "load_cells", lambda _: modified)
    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="indicator-invalid-source-", dir=ROOT / "artifacts"
    ) as directory:
        output = Path(directory) / "product"
        with pytest.raises(ValueError, match="published source"):
            workflow.run(ROOT, output)
        assert not output.exists()


def test_missing_predecessor_refuses_before_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The predecessor receipt is required before published status is claimed."""
    monkeypatch.setattr(
        workflow, "PREDECESSOR_RECEIPT", "data/landclim/provenance/absent-receipt.json"
    )
    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="indicator-missing-receipt-", dir=ROOT / "artifacts"
    ) as directory:
        output = Path(directory) / "product"
        with pytest.raises(FileNotFoundError):
            workflow.run(ROOT, output)
        assert not output.exists()


def test_compensating_swap_in_normalized_file_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise actual load and reconciliation with a consistent altered read."""
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import SOURCE

    target = ROOT / SOURCE
    original = json.loads(target.read_bytes())
    feature = next(
        item["properties"]
        for item in original["features"]
        if item["properties"].get("dataset_id") == "937075"
        and item["properties"].get("country") == "Sweden"
        and item["properties"].get("parent_grid_record_id") == "829"
        and item["properties"].get("time_start_bp") == 100
    )
    values = feature["reconstruction_values"]
    values["Secale"], values["Cerealia.t"] = values["Cerealia.t"], values["Secale"]
    changed = json.dumps(original).encode()
    read_bytes = Path.read_bytes
    read_text = Path.read_text

    def substituted_bytes(path: Path) -> bytes:
        return changed if path == target else read_bytes(path)

    def substituted_text(
        path: Path, encoding: str | None = None, errors: str | None = None
    ) -> str:
        return (
            changed.decode(encoding or "utf-8", errors=errors or "strict")
            if path == target
            else read_text(path, encoding=encoding, errors=errors)
        )

    monkeypatch.setattr(Path, "read_bytes", substituted_bytes)
    monkeypatch.setattr(Path, "read_text", substituted_text)
    (ROOT / "artifacts").mkdir(exist_ok=True)
    with TemporaryDirectory(
        prefix="indicator-changed-file-", dir=ROOT / "artifacts"
    ) as directory:
        output = Path(directory) / "product"
        with pytest.raises(ValueError, match="published source values differ"):
            workflow.run(ROOT, output)
        assert not output.exists()
