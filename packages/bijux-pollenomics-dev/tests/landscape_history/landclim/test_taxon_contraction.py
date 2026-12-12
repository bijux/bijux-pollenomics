"""Check exact taxon-to-group cancellation against retained Swedish cells."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction as F
import csv
import hashlib
import io
import json
from math import lcm, ulp
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.classification import (
    GROUPS,
    TAXA,
    classify_means,
)
from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
    SOURCE_PATHS,
    WINDOWS,
    load_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.source_correspondence import (
    PREDECESSOR_RECEIPT,
    reconcile_published_cells,
)
from bijux_pollenomics_dev.landscape_history.landclim.taxon_contraction import (
    Contraction,
    contract_taxa,
)


def covers(**values: int) -> dict[str, F]:
    """Create exact synthetic inputs with the declared full taxon axis."""
    return {name: F(values.get(name, 0)) for name in TAXA}


def test_group_contraction_equality_and_opposing_changes() -> None:
    before = covers(Pinus=10, Picea=10, Betula=10)
    one_sided = covers(Pinus=12, Picea=11, Betula=8)
    equal = contract_taxa(before, one_sided, GROUPS)
    assert equal["taxon_l1"] == equal["group_l1"] == 5
    assert equal["cancellation"] == 0
    opposing = covers(Pinus=12, Picea=9, Betula=8)
    result = contract_taxa(before, opposing, GROUPS)
    assert result["taxon_l1"] == 5 and result["group_l1"] == 3
    assert result["cancellation"] == 1
    assert result["taxon_l1"] - result["group_l1"] == 2 * result["cancellation"]
    assert result["closure_residual"] == -1
    assert contract_taxa(before, before, GROUPS)["taxon_l1"] == 0


def test_missing_axes_and_changed_partition_are_refused() -> None:
    valid = covers(Pinus=1)
    missing = dict(valid)
    del missing["Pinus"]
    with pytest.raises(ValueError, match="complete source taxon axis"):
        contract_taxa(valid, missing, GROUPS)
    with pytest.raises(ValueError, match="nonnegative exact"):
        contract_taxa(valid, {**valid, "Pinus": F(-1)}, GROUPS)
    duplicate = dict(GROUPS)
    duplicate["conifers"] += ("Betula",)
    with pytest.raises(ValueError, match="partition_taxa_invalid"):
        contract_taxa(valid, valid, duplicate)
    omitted = dict(GROUPS)
    omitted["conifers"] = omitted["conifers"][1:]
    with pytest.raises(ValueError, match="partition_taxa_invalid"):
        contract_taxa(valid, valid, omitted)


@pytest.fixture(scope="module")
def source_result() -> tuple[Contraction, list[dict[str, int]]]:
    """Reconcile one complete identified source transition without normalization."""
    root = Path(os.environ.get("BIJUX_LANDCLIM_REPOSITORY", Path.cwd())).resolve()
    paths = (*SOURCE_PATHS, PREDECESSOR_RECEIPT)

    def pins() -> dict[str, str]:
        return {p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in paths}

    before_pins = pins()
    cells = load_cells(root)
    assert len(cells) == 650
    reconcile_published_cells(root, cells)
    lookup = {(c.grid_id, (c.younger_bp, c.older_bp)): c for c in cells}
    old, new = lookup[("779", WINDOWS[1])], lookup[("779", WINDOWS[0])]
    assert old.status == new.status == "eligible"
    assert (old.longitude, old.latitude) == (new.longitude, new.latitude)
    modified = replace(
        old, estimates={**old.estimates, "Pinus": old.estimates["Pinus"] + 1}
    )
    with pytest.raises(ValueError, match="published source values differ"):
        reconcile_published_cells(
            root, tuple(modified if c is old else c for c in cells)
        )
    archive_path = root / "data/landclim/raw/landclim_ii_reveals_results.zip"
    with ZipFile(archive_path) as archive:
        for window_number, cell in ((2, old), (1, new)):
            member = (
                f"LANDCLIMII.RV.means.JUN2021/TW{window_number}.RV.estimates.jun21.csv"
            )
            with archive.open(member) as stream:
                rows = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig"))
                native = [row for row in rows if row["LCGRID_ID"] == "779"]
            assert len(native) == 1
            assert all(
                float(native[0][taxon]) == cell.estimates[taxon] for taxon in TAXA
            )
    a = {key: F.from_float(old.estimates[key]) for key in TAXA}
    b = {key: F.from_float(new.estimates[key]) for key in TAXA}
    result = contract_taxa(a, b, GROUPS)
    assert result["taxon_l1"] - result["group_l1"] == 2 * result["cancellation"]
    assert result["closure_residual"] == sum(b.values(), F()) - sum(a.values(), F())
    assert result["cancellation"] > 0
    old_groups, new_groups = (
        classify_means(old.estimates),
        classify_means(new.estimates),
    )
    error_bound = F()
    represented_l1 = F()
    requests = []
    for group, values in result["groups"].items():
        left, right = old_groups[group], new_groups[group]
        assert left is not None and right is not None
        rounded_change = F.from_float(right) - F.from_float(left)
        error_bound += (F.from_float(ulp(left)) + F.from_float(ulp(right))) / 2
        represented_l1 += abs(rounded_change)
        assert (
            abs(rounded_change - values["signed"])
            <= (F.from_float(ulp(left)) + F.from_float(ulp(right))) / 2
        )
        p, n = values["positive"], values["negative"]
        scale = lcm(p.denominator, n.denominator)
        requests.append(
            {
                "positive": int(p * scale),
                "negative": int(n * scale),
                "signed": int((p - n) * scale),
                "absolute": int(abs(p - n) * scale),
                "cancellation": int(min(p, n) * scale),
            }
        )
    assert abs(represented_l1 - result["group_l1"]) <= error_bound
    assert before_pins == pins()
    return result, requests


def test_source_transition_preserves_exact_cancellation(
    source_result: tuple[Contraction, list[dict[str, int]]],
) -> None:
    result, requests = source_result
    assert len(requests) == len(GROUPS)
    assert result["taxon_l1"] >= result["group_l1"]


def test_source_group_cancellation_with_compiled_checker(
    source_result: tuple[Contraction, list[dict[str, int]]],
) -> None:
    checker = os.environ.get("BIJUX_LRA_DIRECTIONAL_CHECKER")
    if checker is None:
        pytest.skip("Compiled directional checker not supplied")
    _, requests = source_result
    changed = {**requests[0], "cancellation": requests[0]["cancellation"] + 1}
    result = subprocess.run(
        [checker],
        input=json.dumps(requests + [changed]),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    assert json.loads(result.stdout) == [True] * len(requests) + [False]
