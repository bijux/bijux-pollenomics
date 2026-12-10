"""The three-taxon checker binds the reported exact shares."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    ancient_three_taxon,
)


def test_checker_receives_exact_shares(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[dict[str, Any]] = []

    def fake_run(_args: list[str], **kwargs: Any) -> SimpleNamespace:
        captured.append(json.loads(kwargs["input"]))
        return SimpleNamespace(returncode=0, stdout=b"three-taxon-accepted\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    ancient_three_taxon.check_exact_panel(
        [9, 2, 1],
        [1.0] * 3,
        [1.0] * 3,
        [Fraction(75), Fraction(50, 3), Fraction(25, 3)],
        Path("checker"),
    )
    assert [captured[0][f"share_{i}"]["num"] for i in range(3)] == [75, 50, 25]
    assert [captured[0][f"share_{i}"]["den"] for i in range(3)] == [1, 3, 3]


def test_old_checker_cannot_accept_new_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=0, stdout=b"weighted-accepted\n"
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        ancient_three_taxon.check_exact_panel(
            [9, 2, 1],
            [1.0] * 3,
            [1.0] * 3,
            [Fraction(75), Fraction(50, 3), Fraction(25, 3)],
            Path("old"),
        )


def test_actual_source_and_compiled_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copy import deepcopy
    import os

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_contributions,
        sample_weighting,
    )

    root = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    executable = os.environ.get("BIJUX_LRA_THREE_TAXON_CHECKER")
    if not root or not executable:
        if os.environ.get("BIJUX_LRA_REQUIRE_THREE_TAXON") == "1":
            pytest.fail("Bokesjon source and same-job checker are required")
        pytest.skip("Bokesjon source and compiled checker were not selected")
    checker = Path(executable)
    pinned = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return pinned(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    original = subprocess.run
    captured: list[dict[str, Any]] = []

    def capture(*args: Any, **kwargs: Any) -> Any:
        if args and args[0] == [str(checker)]:
            captured.append(json.loads(kwargs["input"]))
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", capture)
    result = sample_weighting.run(
        Path(root),
        tmp_path / "output",
        three_taxon_panel=True,
        three_taxon_checker=checker,
    )
    panel = result["ancient_three_taxon_panel"]
    assert len(captured) == 1
    witness = captured[0]
    assert [witness[key]["count"] for key in ("left", "middle", "right")] == panel[
        "counts"
    ]
    for i, share in enumerate(panel["exact_percent"]):
        assert Fraction(
            witness[f"share_{i}"]["num"], witness[f"share_{i}"]["den"]
        ) == Fraction(share)

    mutations = []
    for key in ("left", "middle", "right"):
        changed = deepcopy(witness)
        changed[key]["count"] += 1
        mutations.append(changed)
        changed = deepcopy(witness)
        changed[key]["ppe_num"] += 1
        mutations.append(changed)
    for i in range(3):
        changed = deepcopy(witness)
        changed[f"share_{i}"]["num"] += 1
        mutations.append(changed)
        changed = deepcopy(witness)
        changed[f"share_{i}"]["den"] = 0
        mutations.append(changed)
    changed = deepcopy(witness)
    changed["left"], changed["middle"] = changed["middle"], changed["left"]
    mutations.append(changed)
    changed = deepcopy(witness)
    changed["total"] += 1
    mutations.append(changed)
    changed = deepcopy(witness)
    changed["first"] = True
    mutations.append(changed)
    for changed in mutations:
        response = original(
            [str(checker)],
            input=json.dumps(changed).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert response.returncode == 1 and response.stdout == b"rejected\n"
