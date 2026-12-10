"""Current-owner replay of retained synthetic joint-site draw arrays."""

from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.paired_uncertainty import joint_site as replay

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "docs/report/method-certification/joint-site-draws"


def test_current_owner_consumes_retained_draws() -> None:
    result = replay.calculate(ROOT, (SOURCE / "draws.json").read_bytes())
    assert result["draw_count"] == 2048
    assert set(result["scenarios"]) == {
        "joint",
        "fixed_sites_count_and_ppe",
        "site_only",
        "count_only",
        "ppe_only",
    }
    assert result["site_ids"] == ["small_peatland", "larger_lake"]
    for scenario in result["scenarios"].values():
        np.testing.assert_allclose(sum(scenario["mean_cover"]), 1, atol=1e-12)
    retained = json.loads((SOURCE / "report.json").read_bytes())
    for original in retained["scenarios"]:
        actual = result["scenarios"][original["name"]]
        for field in ("mean_cover", "standard_error", "covariance"):
            np.testing.assert_allclose(
                actual[field], original[field], rtol=1e-12, atol=1e-14
            )
    assert not result["historical_implementation_equivalence_claimed"]


def test_changed_retained_draw_bytes_refuse() -> None:
    data = (SOURCE / "draws.json").read_bytes()
    with pytest.raises(ValueError, match="draw identity"):
        replay.calculate(ROOT, data + b" ")


@pytest.mark.parametrize("axis", ["site_ids", "taxon_ids"])
def test_changed_axis_is_refused_after_identity_admission(
    monkeypatch: pytest.MonkeyPatch,
    axis: str,
) -> None:
    draws = json.loads((SOURCE / "draws.json").read_bytes())
    draws[axis].reverse()
    changed = json.dumps(draws).encode()
    monkeypatch.setattr(replay, "DRAW_SHA256", sha256(changed).hexdigest())
    with pytest.raises(ValueError, match="axes differ"):
        replay.calculate(ROOT, changed)


def test_changed_owner_during_replay_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    original = replay._identity
    calls = 0

    def changed(path: Path, root: Path) -> dict[str, str]:
        nonlocal calls
        calls += 1
        result: dict[str, str] = original(path, root)
        if calls == 5:
            result["sha256"] = "changed"
        return result

    monkeypatch.setattr(replay, "_identity", changed)
    with pytest.raises(ValueError, match="source changed"):
        replay.calculate(ROOT, (SOURCE / "draws.json").read_bytes())
