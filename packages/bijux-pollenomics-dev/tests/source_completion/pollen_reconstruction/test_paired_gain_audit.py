"""Check finite attempted-population accounting without new simulations."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    paired_gain_audit as audit,
)


def test_win_loss_tie_and_missing_are_distinct() -> None:
    assert audit.win_counts([1.0, -1.0, 0.0, None]) == {
        "attempted": 4,
        "defined": 3,
        "wins": 1,
        "losses": 1,
        "ties": 1,
        "missing": 1,
        "attempted_win_lower": 0.25,
        "attempted_win_upper": 0.5,
    }
    with pytest.raises(ValueError, match="nonempty"):
        audit.win_counts([])
    for invalid in (True, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="finite"):
            audit.win_counts([invalid])


def _synthetic() -> dict[str, dict[str, Any]]:
    info = {
        name: {"sha256": name, "bytes": 1, "path": name}
        for name in ("inputs", "draws", "predictions", "summary")
    }
    methods = {
        method: {
            "pollen": [[0.5, 0.5]] * 1024,
            "direct_pollen": [[1.0, 0.0]] * 1024,
            "valid_mask": [False] + [True] * 1023,
            "refusals": ["missing"] + [None] * 1023,
        }
        for method in audit.METHODS
    }
    cases = [
        {
            "case_id": str(i),
            "target_id": str(i),
            "axis": ["Betula", "Ulmus"],
            "replicates": 1024,
            "methods": deepcopy(methods),
        }
        for i in range(3)
    ]
    observations = [
        {
            "case_id": str(i),
            "target_id": str(i),
            "counts": [1, 0],
            "pollen_fraction": [1.0, 0.0],
        }
        for i in range(3)
    ]
    saved = {
        "case_ids": ["0", "1", "2"],
        "physical_minus_direct": {
            "defined_replicates": 1023,
            "quantile_method": "linear",
            "conditional": {
                "mean": [0.5],
                "empirical_quantiles": {str(q): [0.5] for q in (0.025, 0.5, 0.975)},
            },
        },
    }
    return {
        audit.RECEIPTS["signed"]: {
            "products": info,
            "prediction_manifest": {"sha256": "manifest", "bytes": 1},
        },
        "manifest": {
            "schema_version": "coupled-pollen-bootstrap-freeze.v1",
            "files": {
                name: deepcopy(info[name])
                for name in ("inputs", "draws", "predictions")
            },
        },
        "inputs": {
            "owners": [{"owner_id": str(i), "counts": [1, 0]} for i in range(3)],
            "cases": [{"case_id": str(i), "target_id": str(i)} for i in range(3)],
        },
        "draws": {"replicates": 1024},
        "predictions": {"cases": cases},
        "summary": {
            "outcome_access": {
                "prediction_manifest_sha256": "manifest",
                "readback_verified": True,
            },
            "score_diagnostics": {
                "observed": observations,
                "aggregate": {method: deepcopy(saved) for method in audit.METHODS},
            },
        },
    }


def test_synthetic_paired_population_keeps_missing_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    packets = _synthetic()
    monkeypatch.setattr(
        audit, "_read_object", lambda root, digest, size=None: packets[digest]
    )
    result = audit.audit(Path("unused"), "signed")
    for method in audit.METHODS:
        counts = result["methods"][method]
        assert (
            counts["wins"],
            counts["losses"],
            counts["ties"],
            counts["missing"],
        ) == (0, 1023, 0, 1)
        assert counts["attempted_win_lower"] == 0
        assert counts["attempted_win_upper"] == 1 / 1024


@pytest.mark.parametrize(
    "mutation",
    ["case", "target", "axis", "mask", "refusal", "score", "quantile", "freeze"],
)
def test_altered_pairing_and_freeze_are_refused(
    monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    packets = _synthetic()
    if mutation == "case":
        packets["predictions"]["cases"][1]["case_id"] = "0"
    elif mutation == "target":
        packets["predictions"]["cases"][0]["target_id"] = "1"
    elif mutation == "axis":
        packets["predictions"]["cases"][0]["axis"].reverse()
    elif mutation == "mask":
        packets["predictions"]["cases"][0]["methods"]["training_mean"]["valid_mask"][
            1
        ] = 1
    elif mutation == "refusal":
        packets["predictions"]["cases"][0]["methods"]["training_mean"]["refusals"][
            1
        ] = "missing"
    elif mutation == "score":
        packets["predictions"]["cases"][0]["methods"]["training_mean"]["pollen"][1] = [
            0.4,
            0.6,
        ]
    elif mutation == "quantile":
        packets["summary"]["score_diagnostics"]["aggregate"]["training_mean"][
            "physical_minus_direct"
        ]["quantile_method"] = "nearest"
    else:
        packets["manifest"]["files"]["predictions"]["sha256"] = "wrong"
    monkeypatch.setattr(
        audit, "_read_object", lambda root, digest, size=None: packets[digest]
    )
    with pytest.raises(ValueError):
        audit.audit(Path("unused"), "signed")


def test_swapped_replicates_break_pinned_prediction_identity(tmp_path: Path) -> None:
    packet = {
        "cases": [
            {
                "methods": {
                    "training_mean": {
                        "pollen": [[0.2, 0.8], [0.8, 0.2]],
                        "direct_pollen": [[0.4, 0.6], [0.4, 0.6]],
                    }
                }
            }
        ]
    }
    rows = packet["cases"][0]["methods"]["training_mean"]["pollen"]
    # Against observed [1, 0], the two positional physical-versus-direct gains differ.
    assert abs(rows[0][0] - 1.0) != abs(rows[1][0] - 1.0)
    original = json.dumps(packet, separators=(",", ":")).encode()
    digest = hashlib.sha256(original).hexdigest()
    target = tmp_path / digest[:2] / digest
    target.parent.mkdir()
    target.write_bytes(original)
    assert audit._read_object(tmp_path, digest) == packet
    rows.reverse()  # Change only the physical replicate order for one method and target.
    target.write_bytes(json.dumps(packet, separators=(",", ":")).encode())
    with pytest.raises(ValueError, match="identity differs"):
        audit._read_object(tmp_path, digest)


def test_retained_profiles_when_selected() -> None:
    selected = os.environ.get("BIJUX_POLLENOMICS_OBJECT_STORE")
    if selected is None:
        pytest.skip("Retained object store not selected")
    root = Path(selected)
    for profile, cases, defined in (("signed", 3, 525), ("conditioned", 18, 1024)):
        result = audit.audit(root, profile)
        assert result["case_count"] == cases
        for method in audit.METHODS:
            counts = result["methods"][method]
            assert counts["defined"] == counts["wins"] == defined
            assert counts["attempted"] == 1024
            assert counts["missing"] == 1024 - defined
            assert counts["losses"] == counts["ties"] == 0


def test_compiled_paired_outcome_bounds_and_retained_profiles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check represented outcomes; retained profiles are separately optional."""
    import subprocess

    checker = os.environ.get("BIJUX_LRA_PAIRED_OUTCOME_CHECKER")
    if not checker:
        pytest.skip("paired outcome checker not selected")
    result = audit.win_counts([1.0, -1.0, 0.0, None], checker=checker)
    assert (result["wins"], result["losses"], result["ties"], result["missing"]) == (
        1,
        1,
        1,
        1,
    )
    assert result["attempted_win_lower"] == 0.25
    assert result["attempted_win_upper"] == 0.5
    assert audit.win_counts([None, None], checker=checker)["attempted_win_upper"] == 1
    assert audit.win_counts([0.0, -0.0], checker=checker)["ties"] == 2
    assert audit.win_counts([None] * 2048, checker=checker)["missing"] == 2048

    valid = {"codes": [1, 2, 3, 0], "wins": 1, "losses": 1, "ties": 1, "missing": 1}
    for bad in (
        {**valid, "wins": 2},
        {**valid, "losses": 0, "ties": 2},
        {**valid, "codes": [1, 2, 4, 0]},
        {**valid, "codes": []},
        {"codes": [1] * 2049, "wins": 2049, "losses": 0, "ties": 0, "missing": 0},
        {**valid, "codes": [True, 2, 3, 0]},
        {**valid, "codes": [-1, 2, 3, 0]},
        {**valid, "missing": None},
        {"codes": [1, 2, 3, 0], "wins": 1, "losses": 1, "ties": 1},
    ):
        process = subprocess.run(
            [checker], input=json.dumps(bad).encode(), capture_output=True, check=False
        )
        assert process.returncode != 0

    packets = _synthetic()
    with monkeypatch.context() as context:
        context.setattr(
            audit, "_read_object", lambda root, digest, size=None: packets[digest]
        )
        checked = audit.audit(Path("unused"), "signed", checker=checker)
        assert checked == audit.audit(Path("unused"), "signed")
    selected = os.environ.get("BIJUX_POLLENOMICS_OBJECT_STORE")
    if selected is not None:
        root = Path(selected)
        for profile in ("signed", "conditioned"):
            assert audit.audit(root, profile, checker=checker) == audit.audit(
                root, profile
            )
