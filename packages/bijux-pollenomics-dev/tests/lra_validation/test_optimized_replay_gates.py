"""Keep actual scientific acceptance separate from interpreter optimization."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[4]
TRANSFER = "docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios"
NUMERICAL = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/"


@pytest.fixture(scope="module")
def replay_repository(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Use declared source bytes without promoting old inputs to current execution."""
    target = tmp_path_factory.mktemp("scientific-replay-gates")
    packet = "data/synthetic-validation/finite-count-coverage"
    shutil.copytree(ROOT / packet, target / packet)
    declaration = TRANSFER + "/inputs/source-identities.json"
    descriptor = json.loads((ROOT / declaration).read_bytes())
    witnesses = {
        NUMERICAL + "dispersal/kernels.py": "kernels.py.txt",
        NUMERICAL + "dispersal/receiver_annulus.py": "receiver_annulus.py.txt",
        NUMERICAL
        + "reconstruction/fixed_site_covariance.py": "fixed_site_covariance.py.txt",
    }
    fixtures = (
        Path(__file__).parents[1]
        / "source_completion/pollen_reconstruction/fixtures/parameter_transfer"
    )
    for relative in [declaration, *descriptor["source_files"]]:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        source = (
            fixtures / witnesses[relative] if relative in witnesses else ROOT / relative
        )
        body = source.read_bytes()
        if relative in descriptor["source_files"]:
            expected = descriptor["source_files"][relative]
            assert len(body) == expected["bytes"]
            assert hashlib.sha256(body).hexdigest() == expected["sha256"]
        destination.write_bytes(body)
    return target


def _run(root: Path, family: str, control: str, optimized: bool) -> dict[str, Any]:
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = os.pathsep.join(
        str(ROOT / "packages" / package / "src")
        for package in (
            "bijux-pollenomics-dev",
            "bijux-pollenomics",
            "bijux-pollenomics-lra",
        )
    )
    command = [
        sys.executable,
        *(["-O"] if optimized else []),
        str(Path(__file__).with_name("replay_gate_process.py")),
        family,
        control,
        str(root),
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
        check=True,
    )
    record: dict[str, Any] = json.loads(result.stdout)
    assert record["optimization"] == int(optimized)
    assert record["protocol_unchanged"] is True
    return record


@pytest.mark.parametrize("family", ["counting", "transfer"])
def test_unchanged_actual_replay_is_identical_in_both_modes(
    replay_repository: Path, family: str
) -> None:
    ordinary = _run(replay_repository, family, "unchanged", False)
    optimized = _run(replay_repository, family, "unchanged", True)
    assert ordinary["outcome"] == optimized["outcome"] == "accepted"
    ordinary.pop("optimization")
    optimized.pop("optimization")
    assert ordinary == optimized
    if family == "counting":
        assert (
            ordinary["attempts"],
            ordinary["accepted"],
            ordinary["refusals"],
            ordinary["checks"],
        ) == (3000, 3000, [], 75)
    else:
        assert ordinary["cases"] == 16
        assert ordinary["populations"] == [107] * 4 + [52] * 4 + [69] * 4 + [45] * 4
        assert ordinary["included"] == [106] * 4 + [50] * 4 + [66] * 4 + [45] * 4


@pytest.mark.parametrize("optimized", [False, True])
@pytest.mark.parametrize(
    ("family", "control", "message"),
    [
        ("counting", "reference", "Counting independent reference differs"),
        ("counting", "closure", "Counting cover closure differs"),
        ("transfer", "reference", "Transfer zero-PPE counting reference differs"),
        ("transfer", "cover-reference", "Transfer independent cover differs"),
        ("transfer", "components", "Transfer covariance components differ"),
        ("transfer", "finite", "Transfer finite covariance or cover closure differs"),
        ("transfer", "closure", "Transfer finite covariance or cover closure differs"),
        ("transfer", "receptor", "Transfer receptor is not lake"),
        ("transfer", "native-count", "Transfer native pollen total differs"),
        ("transfer", "sample-identity", "Transfer native sample population differs"),
        ("transfer", "empty-axis", "Transfer parameter axis is empty"),
        ("transfer", "conservation", "Transfer count conservation differs"),
    ],
)
def test_actual_acceptance_gate_rejects_controlled_fault_in_both_modes(
    replay_repository: Path, family: str, control: str, message: str, optimized: bool
) -> None:
    record = _run(replay_repository, family, control, optimized)
    assert record["outcome"] == "rejected"
    assert record["error"] == "ValueError"
    assert record["reason"].startswith(message)
    assert record["report_written"] is False


@pytest.mark.parametrize("optimized", [False, True])
def test_numerical_refusal_remains_an_attempted_outcome(
    replay_repository: Path, optimized: bool
) -> None:
    record = _run(replay_repository, "counting", "numerical-refusal", optimized)
    assert record["outcome"] == "accepted"
    assert (record["attempts"], record["accepted"], record["checks"]) == (
        3000,
        2999,
        74,
    )
    assert record["refusals"] == [
        {
            "replicate": 0,
            "type": "ValueError",
            "message": "controlled numerical refusal",
        }
    ]


@pytest.mark.parametrize("optimized", [False, True])
def test_occupied_counting_output_still_refuses_without_replacement(
    replay_repository: Path, optimized: bool
) -> None:
    record = _run(replay_repository, "counting", "occupied", optimized)
    assert record["outcome"] == "rejected"
    assert record["error"] == "ValueError"
    assert "absent owned artifacts directory" in record["reason"]
    assert record["marker_unchanged"] is True
