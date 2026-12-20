"""Exercise source-bound finite owner-overlap witnesses and refusals."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, cast

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    owner_union_incidence,
    sample_contributions,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.owner_union_incidence import (
    OwnerCounts,
    construct_witness,
    inspect_krag,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa import (
    native,
)

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "configs").is_dir()
)


def test_retained_krag_owner_incidence_with_compiled_checker() -> None:
    """Bind retained owner/category identities to actual checked witnesses."""
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    checker = Path(selected)
    for universe, multiplicity, lower in ((27, 1, 27), (14, 2, 14), (11, 4, 11)):
        result = inspect_krag(
            ROOT, universe=universe, max_owners=multiplicity, checker=checker
        )
        witness = result["witness"]
        assert result["category_taxon_ids"] == (427, 1947)
        assert len(result["source_rows"]) == 4
        assert (
            result["source_sha256"]
            == "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
        )
        assert witness["conditional_lower"] == lower == universe
        assert len(witness["columns"]) == universe
        assert all(1 <= len(column) <= multiplicity for column in witness["columns"])
        assert any(
            row.first is None or row.second is None for row in result["source_rows"]
        )
    with pytest.raises(ValueError, match="No represented incidence"):
        inspect_krag(ROOT, universe=13, max_owners=2, checker=checker)
    complete = tuple(
        row.owner
        for row in result["source_rows"]
        if row.first is not None and row.second is not None
    )
    regrouped = inspect_krag(
        ROOT,
        universe=14,
        max_owners=2,
        checker=checker,
        groups=tuple((owner,) for owner in reversed(complete)),
    )
    assert all(
        group["loss"] == 0 for group in regrouped["witness"]["complete_owner_groups"]
    )


def _possible(
    row: OwnerCounts, universe: int
) -> list[tuple[frozenset[int], frozenset[int]]]:
    subsets = [
        frozenset(i for i in range(universe) if mask & (1 << i))
        for mask in range(1 << universe)
    ]
    return [
        (a, b)
        for a in subsets
        for b in subsets
        if (row.first is None or len(a) == row.first)
        and (row.second is None or len(b) == row.second)
    ]


def _oracle(rows: tuple[OwnerCounts, ...], universe: int, maximum: int) -> bool:
    for choices in product(*(_possible(row, universe) for row in rows)):
        owners = [a | b for a, b in choices]
        if all(
            1 <= sum(grain in group for group in owners) <= maximum
            for grain in range(universe)
        ):
            return True
    return False


def test_exact_small_incidence_search_against_exhaustive_oracle() -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    checker = Path(selected)
    cases = (
        (OwnerCounts(1, 0, 0), OwnerCounts(2, 0, 0)),
        (OwnerCounts(1, 1, 1), OwnerCounts(2, 1, 0)),
        (OwnerCounts(1, 2, 1), OwnerCounts(2, 1, 1)),
        (OwnerCounts(1, None, 1), OwnerCounts(2, 1, 0)),
        (OwnerCounts(1, 0, None), OwnerCounts(2, None, 0)),
    )
    for rows, universe, maximum in product(cases, range(4), (1, 2)):
        if _oracle(rows, universe, maximum):
            result = construct_witness(
                rows, universe=universe, max_owners=maximum, checker=checker
            )
            assert len(result["columns"]) == universe
        else:
            with pytest.raises(ValueError, match="No represented incidence"):
                construct_witness(
                    rows, universe=universe, max_owners=maximum, checker=checker
                )
    empty = construct_witness((), universe=0, max_owners=1, checker=checker)
    assert empty["conditional_lower"] == 0 and empty["columns"] == []


def test_invalid_owner_and_checker_witnesses_refuse() -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    checker = Path(selected)
    for rows in (
        (OwnerCounts(1, 0, None), OwnerCounts(1, 1, 0)),
        (OwnerCounts(1, True, 0),),
        (OwnerCounts(0, 1, 0),),
    ):
        with pytest.raises(ValueError):
            construct_witness(rows, universe=1, max_owners=1, checker=checker)
    for invalid_rows, universe, cap in (
        ((), 257, 1),
        ((), 0, 257),
        (tuple(OwnerCounts(i + 1, 0, 0) for i in range(65)), 0, 1),
    ):
        with pytest.raises(ValueError, match="model limits"):
            construct_witness(
                invalid_rows, universe=universe, max_owners=cap, checker=checker
            )
    valid: dict[str, Any] = {
        "rows": [
            {
                "owner": 1,
                "first": 1,
                "second": 0,
                "firstMembers": [0],
                "secondMembers": [],
            }
        ],
        "columns": [[1]],
        "maxOwners": 1,
        "groups": [
            {
                "owners": [1],
                "firstTotal": 1,
                "secondTotal": 0,
                "ownerLower": 1,
                "pooledLower": 1,
                "loss": 0,
            }
        ],
    }
    positive = subprocess.run(
        [str(checker)],
        input=json.dumps(valid),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert (positive.returncode, positive.stdout.strip()) == (
        0,
        "owner-incidence-witness-accepted",
    )
    for change in (
        {**valid, "columns": [[2]]},
        {**valid, "columns": [[1, 1]]},
        {**valid, "columns": [[]]},
        {**valid, "rows": [{**valid["rows"][0], "firstMembers": []}]},
        {**valid, "rows": [{**valid["rows"][0], "first": 0}]},
        {**valid, "maxOwners": 0},
        {**valid, "groups": []},
        {**valid, "groups": [{**valid["groups"][0], "loss": 1}]},
        {**valid, "groups": [{**valid["groups"][0], "owners": [2]}]},
    ):
        response = subprocess.run(
            [str(checker)],
            input=json.dumps(change),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert response.returncode != 0


def test_coarsening_complete_owner_counts_reports_exact_loss() -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    checker = Path(selected)
    rows = (OwnerCounts(1, 2, 0), OwnerCounts(2, 0, 2), OwnerCounts(3, None, 0))
    combined = construct_witness(
        rows, universe=4, max_owners=1, checker=checker, groups=((1, 2),)
    )
    split = construct_witness(
        rows, universe=4, max_owners=1, checker=checker, groups=((1,), (2,))
    )
    assert combined["complete_owner_groups"][0]["loss"] == 2
    assert sum(group["loss"] for group in split["complete_owner_groups"]) == 0
    assert combined["owners"][2]["first"] is None
    same_sign = construct_witness(
        (OwnerCounts(1, 2, 1), OwnerCounts(2, 2, 0)),
        universe=4,
        max_owners=1,
        checker=checker,
        groups=((1, 2),),
    )
    assert same_sign["complete_owner_groups"][0]["loss"] == 0
    for groups in (((1,),), ((1, 2), (2,)), ((1, 2, 3),), ((1, 9),)):
        with pytest.raises(ValueError, match="partition exactly"):
            construct_witness(
                rows, universe=4, max_owners=1, checker=checker, groups=groups
            )


def test_krag_changed_owner_and_final_source_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    reader = sample_contributions.read_sedge_review
    original = reader(ROOT)
    duplicate = deepcopy(original)
    duplicate["samples"][1]["sample_id"] = duplicate["samples"][0]["sample_id"]
    monkeypatch.setattr(
        sample_contributions,
        "read_sedge_review",
        lambda _root: duplicate,
    )
    with pytest.raises(ValueError, match="Owner identity"):
        inspect_krag(ROOT, universe=27, max_owners=1, checker=Path(selected))
    reads = 0

    def changed(_root: Path) -> dict[str, object]:
        nonlocal reads
        reads += 1
        review = deepcopy(original)
        if reads > 1:
            review["source_sha256"] = "changed"
        return cast(dict[str, object], review)

    monkeypatch.setattr(sample_contributions, "read_sedge_review", changed)
    with pytest.raises(ValueError, match="changed during checking"):
        inspect_krag(ROOT, universe=27, max_owners=1, checker=Path(selected))


def test_krag_native_reader_change_refuses(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    native_file = tmp_path / "native.py"
    native_file.write_bytes(Path(native.__file__).read_bytes())
    monkeypatch.setattr(native, "__file__", str(native_file))
    construct = owner_union_incidence.construct_witness

    def changed(*args: Any, **kwargs: Any) -> dict[str, Any]:
        result = construct(*args, **kwargs)
        native_file.write_text("changed")
        return result

    monkeypatch.setattr(owner_union_incidence, "construct_witness", changed)
    with pytest.raises(ValueError, match="changed during checking"):
        inspect_krag(ROOT, universe=27, max_owners=1, checker=Path(selected))


def test_checker_path_shadow_and_mutation_refuse(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    selected = os.environ.get("BIJUX_LRA_OWNER_INCIDENCE_CHECKER")
    if selected is None:
        pytest.skip("BIJUX_LRA_OWNER_INCIDENCE_CHECKER is not configured")
    executable = tmp_path / "actual-checker"
    shutil.copy2(selected, executable)
    shadow_dir = tmp_path / "shadow"
    shadow_dir.mkdir()
    marker = tmp_path / "shadow-ran"
    shadow = shadow_dir / "path-only-checker"
    shadow.write_text(
        f"#!/bin/sh\ntouch '{marker}'\necho owner-incidence-witness-accepted\n"
    )
    shadow.chmod(0o755)
    monkeypatch.setenv("PATH", str(shadow_dir))
    with pytest.raises(FileNotFoundError):
        construct_witness(
            (), universe=0, max_owners=1, checker=Path("path-only-checker")
        )
    assert not marker.exists()
    accepted = construct_witness((), universe=0, max_owners=1, checker=executable)
    assert accepted["checker_sha256"] == sha256(executable.read_bytes()).hexdigest()
    run = subprocess.run

    def changed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        result = run(*args, **kwargs)
        executable.write_bytes(executable.read_bytes() + b"changed")
        return result

    monkeypatch.setattr(subprocess, "run", changed)
    with pytest.raises(ValueError, match="checker changed"):
        construct_witness((), universe=0, max_owners=1, checker=executable)
