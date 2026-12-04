"""Check matched modeled cover and source/support refusals."""

from __future__ import annotations

from copy import deepcopy
import csv
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.indicators.inputs import (
    BaseRow,
    read_base_rows,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    CellWindow,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity import analyze

Sources = tuple[tuple[CellWindow, ...], list[BaseRow], list[dict[str, str]]]


@pytest.fixture(scope="module")
def sources() -> Sources:
    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    cells = load_cells(root)
    rows = read_base_rows(
        root / "reports/science/swedish-landscape-history/trajectories.csv"
    )
    with (
        root / "reports/science/swedish-landscape-history/cell-dispositions.csv"
    ).open(newline="") as stream:
        dispositions = list(csv.DictReader(stream))
    return cells, rows, dispositions


def test_matched_and_changing_support_keep_fixed_gap(sources: Sources) -> None:
    results = analyze(*sources)
    south = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 0)
    north = next(r for r in results if r["band_count"] == 5 and r["band_index"] == 3)
    assert south["matched_grid_ids"] == [
        "779",
        "829",
        "830",
        "831",
        "832",
        "878",
        "880",
        "882",
    ]
    assert south["fixed_recent_grid_ids"] == south["matched_grid_ids"]
    assert south["metrics"]["source_OL"]["matched_change_pp"] == pytest.approx(
        -11.3156570213
    )
    assert south["metrics"]["cereals"]["matched_change_pp"] == pytest.approx(
        -3.1178531211
    )
    assert south["metrics"]["source_OL"]["sign_counts"] == {
        "negative": 6,
        "zero": 0,
        "positive": 2,
    }
    assert south["metrics"]["source_OL"]["leave_one_out_range_pp"] == pytest.approx(
        [-13.8299317117, -8.9903990986]
    )
    assert north["matched_grid_ids"] == ["1235", "1336"]
    assert north["fixed_recent_grid_ids"] == []
    assert north["fixed_recent_status"] == "unavailable"
    assert north["matched_quality"] == {"high": 0, "low": 2}
    assert north["metrics"]["source_OL"]["matched_change_pp"] == pytest.approx(
        0.0122765827
    )
    assert north["metrics"]["source_OL"]["available_change_pp"] == pytest.approx(
        -2.7145608168
    )
    assert north["metrics"]["cereals"]["matched_change_pp"] == pytest.approx(
        0.2724612979
    )


@pytest.mark.parametrize("drift", ["duplicate", "missing", "mask", "value", "support"])
def test_changed_cell_identity_or_support_is_refused(
    sources: Sources, drift: str
) -> None:
    cells, rows, dispositions = sources
    rows, dispositions = deepcopy(rows), deepcopy(dispositions)
    if drift == "duplicate":
        dispositions.append(dict(dispositions[0]))
    elif drift == "missing":
        dispositions.pop()
    elif drift == "mask":
        dispositions[0]["status"] = "invalid"
    elif drift == "value":
        dispositions[0]["source_OL"] = "1"
    else:
        selected = next(r for r in rows if r["count"] > 0)
        selected["grid_ids"][0] = "unexpected"
    with pytest.raises(ValueError):
        analyze(cells, rows, dispositions)


def test_input_pin_change_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    monkeypatch.setattr(paired_sensitivity, "_pins", lambda _: {"changed": "digest"})
    with pytest.raises(ValueError, match="identity changed"):
        paired_sensitivity.diagnostic(tmp_path)


def test_cli_prints_verified_json_without_writing(
    sources: Sources, tmp_path: Path
) -> None:
    import json
    import subprocess
    import sys

    import bijux_pollenomics
    from bijux_pollenomics_dev.landscape_history.landclim import paired_sensitivity

    root = Path(
        os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path(__file__).resolve().parents[5])
    )
    source_root = Path(paired_sensitivity.__file__).resolve().parents[3]
    host_root = Path(bijux_pollenomics.__file__).resolve().parents[1]
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join(map(str, (source_root, host_root))),
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.landscape_history.landclim.paired_sensitivity",
            "--repository",
            str(root),
        ],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )
    value = json.loads(result.stdout)
    assert len(value["bands"]) == 15
    assert value["input_sha256"] == paired_sensitivity.PINS
    assert "937075" in value["source_attribution"]
    assert list(tmp_path.iterdir()) == []
