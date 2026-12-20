"""Exercise the attributed cereal source and first-passing checker."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, cast

import pytest

from bijux_pollenomics.reporting.modeled_context.publication_projection import (
    project_modeled_context_layers,
)
from bijux_pollenomics_dev.source_completion.landclim_cereal_screen import source

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "configs").is_dir()
)


def _checker() -> Path:
    value = os.environ.get("BIJUX_LRA_CEREAL_SCREEN_CHECKER")
    if not value:
        pytest.skip("BIJUX_LRA_CEREAL_SCREEN_CHECKER is not configured")
    return Path(value)


def _run(checker: Path, request: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    payload = deepcopy(request)
    grids = payload.get("grids", [])
    rows = [row for grid in grids for row in grid["rows"]]

    def bounds(row: dict[str, int]) -> tuple[int, int, int]:
        return (
            (row["seA"] - row["seB"]) ** 2,
            (row["seA"] + row["seB"]) ** 2,
            (row["meanA"] + row["meanB"]) ** 2,
        )

    payload.setdefault("always", sum(bounds(row)[2] > bounds(row)[1] for row in rows))
    payload.setdefault("never", sum(bounds(row)[2] <= bounds(row)[0] for row in rows))
    payload.setdefault(
        "uncertain",
        sum(bounds(row)[0] < bounds(row)[2] <= bounds(row)[1] for row in rows),
    )
    payload.setdefault(
        "groupingDifferences",
        sum(
            (row["groupSe"] < row["mean"])
            != (row["seA"] < row["meanA"] or row["seB"] < row["meanB"])
            for row in rows
        ),
    )
    payload.setdefault("oldestHits", sum(grid["oldest"] != 0 for grid in grids))
    return subprocess.run(
        [str(checker)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
    )


def _row(
    window: int, a: int, b: int, ea: int, eb: int, mean: int, error: int
) -> dict[str, int]:
    return {
        "window": window,
        "meanA": a,
        "meanB": b,
        "mean": mean,
        "seA": ea,
        "seB": eb,
        "groupSe": error,
    }


def test_native_map_and_archive_with_compiled_cereal_checker() -> None:
    if not os.environ.get("BIJUX_LRA_CEREAL_SCREEN_CHECKER"):
        pytest.skip("BIJUX_LRA_CEREAL_SCREEN_CHECKER is not configured")
    result = source.inspect_source(ROOT, _checker())
    assert result["outcomes"] == {"admitted": 1563, "no_pollen_data": 307, "empty": 5}
    assert result["variance_dispositions"] == {
        "always": 254,
        "never": 1296,
        "variable": 13,
    }
    assert result["different_grouping_windows"] == 12
    assert result["oldest_hits"] == 50 and result["oldest_no_hit"] == 25
    assert len(result["grids"]) == 75
    assert len({grid["owner"] for grid in result["grids"]}) == 75
    assert (
        result["checker_sha256"]
        == sha256(_checker().resolve().read_bytes()).hexdigest()
    )


def test_on_demand_source_account_cli() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.landclim_cereal_screen.source",
            str(ROOT),
            "--checker",
            str(_checker().resolve()),
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    account = json.loads(result.stdout)
    assert account["oldest_hits"] == 50 and account["oldest_no_hit"] == 25
    assert account["variance_mean"] == "sum_of_two_exact_native_component_means"
    assert (
        account["group_mean"] == "separately_reported_AL_mean_with_1e-10_reconciliation"
    )


def test_first_passing_strict_equality_missing_and_variance_bounds() -> None:
    checker = _checker()
    # Equality is a refusal: zero mean or mean equal to its SE does not pass.
    nohit = _row(4, 1, 0, 1, 0, 1, 1)
    assert (
        _run(
            checker, {"grids": [{"owner": 1, "oldest": 0, "rows": [nohit]}]}
        ).returncode
        == 0
    )
    lower_equality = _row(4, 1, 1, 3, 1, 2, 4)
    assert (
        _run(
            checker, {"grids": [{"owner": 1, "oldest": 0, "rows": [lower_equality]}]}
        ).returncode
        == 0
    )
    upper_equality = _row(4, 1, 1, 1, 1, 2, 1)
    assert (
        _run(
            checker, {"grids": [{"owner": 1, "oldest": 4, "rows": [upper_equality]}]}
        ).returncode
        != 0
    )
    zero_group = _row(4, 0, 0, 0, 0, 0, 0)
    assert (
        _run(
            checker, {"grids": [{"owner": 1, "oldest": 0, "rows": [zero_group]}]}
        ).returncode
        == 0
    )
    # The absent window 2 remains absent. A younger ambiguous row cannot change
    # the already forced oldest result; dependence between rows is irrelevant.
    forced = _row(3, 3, 0, 1, 0, 3, 1)
    ambiguous = _row(1, 1, 0, 1, 1, 1, 2)
    request: dict[str, Any] = {
        "grids": [{"owner": 1, "oldest": 3, "rows": [forced, ambiguous]}]
    }
    assert _run(checker, request).returncode == 0
    grouping_difference = _row(1, 1, 1, 1, 1, 2, 1)
    assert (
        _run(
            checker,
            {
                "grids": [
                    {"owner": 1, "oldest": 3, "rows": [forced, grouping_difference]}
                ]
            },
        ).returncode
        == 0
    )
    # If the ambiguous row is older, endpoint choices can change first hit.
    changed = deepcopy(request)
    changed["grids"][0]["rows"][0]["window"] = 1
    changed["grids"][0]["rows"][1]["window"] = 3
    changed["grids"][0]["rows"].reverse()
    assert _run(checker, changed).returncode != 0
    assert (
        _run(checker, {"grids": [{"owner": 1, "oldest": 0, "rows": []}]}).returncode
        != 0
    )


def test_checker_refuses_changed_order_masks_owners_and_roster() -> None:
    checker = _checker()
    request: dict[str, Any] = {
        "grids": [
            {
                "owner": 9,
                "oldest": 4,
                "rows": [_row(4, 3, 0, 1, 0, 3, 1), _row(1, 1, 0, 1, 0, 1, 1)],
            }
        ]
    }
    assert _run(checker, request).returncode == 0
    changes = []
    changed = deepcopy(request)
    changed["always"] = 999
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"][0]["rows"].reverse()
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"][0]["rows"][0]["groupSe"] = 9
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"][0]["oldest"] = 1
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"].append(deepcopy(changed["grids"][0]))
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"][0]["rows"][0]["window"] = 26
    changes.append(changed)
    changed = deepcopy(request)
    changed["grids"][0]["independent_windows"] = True
    changes.append(changed)
    assert all(_run(checker, value).returncode != 0 for value in changes)


def test_source_digest_mutation_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    read = Path.read_bytes
    selected = ROOT / source.QUALITY

    def altered(path: Path) -> bytes:
        value = read(path)
        return value + b"x" if path == selected else value

    monkeypatch.setattr(Path, "read_bytes", altered)
    with pytest.raises(ValueError, match="Cereal source identity changed"):
        source.inspect_source(ROOT, _checker())


def test_loaded_source_owner_must_belong_to_selected_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Do not bind one checkout's inputs to another checkout's consumer code."""
    with pytest.raises(ValueError, match="differs from the selected repository"):
        source._runtime_sources(tmp_path.resolve())
    monkeypatch.setattr(source, "_snapshot", lambda _root: {})
    with pytest.raises(ValueError, match="differs from the selected repository"):
        source.inspect_source(tmp_path, _checker())


def test_wrong_owner_inside_repository_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A different repository file cannot stand in for the projection owner."""
    module = sys.modules[project_modeled_context_layers.__module__]
    monkeypatch.setattr(module, "__file__", str(Path(source.__file__).resolve()))
    with pytest.raises(ValueError, match="differs from the selected repository"):
        source.inspect_source(ROOT, _checker())


def test_checker_path_is_resolved_and_rechecked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checker = _checker().resolve(strict=True)
    owned = tmp_path / "checker"
    shutil.copy2(checker, owned)
    shadow = tmp_path / "path-only"
    shadow.mkdir()
    shutil.copy2(checker, shadow / "missing-checker")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", str(shadow) + os.pathsep + os.environ.get("PATH", ""))
    # A bare relative path binds this file itself, not another executable in PATH.
    with pytest.raises(FileNotFoundError):
        source.inspect_source(ROOT, Path("missing-checker"))
    original = subprocess.run

    def changed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        result = original(*args, **kwargs)
        owned.write_bytes(owned.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(subprocess, "run", changed)
    with pytest.raises(ValueError, match="source or checker changed"):
        source.inspect_source(ROOT, Path("checker"))


def test_changed_keyed_publication_projection_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = project_modeled_context_layers

    def altered(layers: Any) -> Any:
        result = project(layers)
        geojson = cast(dict[str, Any], result[0]["geojson"])
        for feature in geojson["features"]:
            row = feature["properties"]
            if (
                row.get("dataset_id") == "937075"
                and row["reconstruction_values"]["AL"] is not None
            ):
                row["reconstruction_values"]["AL"] += 1
                return result
        raise AssertionError("No available represented cell")

    altered.__module__ = project.__module__
    monkeypatch.setattr(source, "project_modeled_context_layers", altered)
    with pytest.raises(ValueError, match="projection differs"):
        source.inspect_source(ROOT, _checker())


def test_changed_native_no_pollen_flag_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = source._snapshot(ROOT)
    altered = dict(original)
    payload = json.loads(altered[source.SOURCE])
    candidates = [
        feature["properties"]
        for feature in payload["features"]
        if feature["properties"].get("dataset_id") == "937075"
        and feature["properties"].get("quality_class") == "no_pollen_data"
    ]
    assert candidates
    candidates[0]["quality_class"] = "high"
    altered[source.SOURCE] = json.dumps(payload, separators=(",", ":")).encode()
    monkeypatch.setattr(source, "_snapshot", lambda _root: altered)
    with pytest.raises(ValueError):
        source.inspect_source(ROOT, _checker())
