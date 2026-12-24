"""Check the source-bound conditional BUS binomial calculation."""

from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    bussjosjon_binomial,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bussjosjon_binomial import (
    SOURCE,
    binomial_law,
    certify_law,
    compare_current_host,
    forward_probability,
    inverse_share,
    source_calibration,
    source_panel,
    wald_contains,
)
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_native_panel_and_exact_conditional_null() -> None:
    panel, samples = source_panel(ROOT)
    assert samples == ((20, 5), (32, 3))
    assert panel.counts == (52, 8)
    p = forward_probability(F(1, 2), panel.response)
    assert float(p) == pytest.approx(0.8331727818741823)
    law = binomial_law(60, p)
    assert len(law) == 61 and sum(law) == 1
    assert all(x >= 0 for x in law)
    assert float(sum(law[52:])) == pytest.approx(0.3108835113760583)
    assert sum(law[55:]) > F(1, 20) >= sum(law[56:])
    assert sum(law[53:]) != sum(law[52:])
    assert sum(binomial_law(60, F(1, 2))[52:]) != sum(law[52:])
    # A single homogeneous ring with no regional background represents the
    # same fixed responses, rather than a fitted lake-scale forward model.
    forward = forward_deposition(
        [0.5, 0.5], [0, 0], [[float(x) for x in panel.response]], [1], [1, 1]
    )
    assert forward.pollen_fraction[0] == pytest.approx(float(p), abs=1e-15)


def test_finite_law_bias_and_named_interval_event() -> None:
    panel, _ = source_panel(ROOT)
    p = forward_probability(F(1, 2), panel.response)
    law = binomial_law(60, p)
    expected = sum(
        (mass * inverse_share(k, 60, panel.response) for k, mass in enumerate(law)), F()
    )
    coverage = sum((mass for k, mass in enumerate(law) if wald_contains(k, 60, p)), F())
    assert expected != F(1, 2)
    assert float(expected) == pytest.approx(0.5101134903886061)
    assert float(coverage) == pytest.approx(0.9325256951364491)
    assert 0 < coverage < 1
    for k in range(61):
        actual = reveals_cover(
            [k, 60 - k], [float(x) for x in panel.response], [1, 1], round_digits=None
        )
        assert actual[0] / 100 == pytest.approx(
            float(inverse_share(k, 60, panel.response)), abs=1e-14
        )
    assert not wald_contains(0, 60, p)
    assert not wald_contains(60, 60, p)
    assert binomial_law(3, F(0)) == (F(1), F(0), F(0), F(0))
    assert binomial_law(3, F(1)) == (F(0), F(0), F(0), F(1))
    assert binomial_law(4, F(1, 3)) == tuple(
        F(comb(4, k) * 2 ** (4 - k), 3**4) for k in range(5)
    )
    with pytest.raises(ValueError):
        inverse_share(0, 0, panel.response)


def test_compiled_checker_accepts_source_law_and_refuses_tampering(
    tmp_path: Path,
) -> None:
    checker = os.environ.get("BIJUX_LRA_BUS_BINOMIAL_CHECKER")
    if not checker:
        pytest.skip("Compiled BUS binomial checker not supplied")
    panel, _ = source_panel(ROOT)
    probability = forward_probability(F(1, 2), panel.response)
    law = certify_law(60, probability, 52, Path(checker))
    assert sum(law) == 1 and float(sum(law[52:])) == pytest.approx(0.3108835113760583)
    account = source_calibration(ROOT, Path(checker))
    assert account.samples == ((20, 5), (32, 3))
    assert len(account.checker_sha256) == 64 and account.runtime_sha256
    assert account.masses == law
    assert float(account.observed_cover) == pytest.approx(0.5655013364149002)
    assert float(account.bias) == pytest.approx(0.010113490388606042)
    assert float(account.wald_coverage) == pytest.approx(0.9325256951364491)
    denominator = probability.denominator**60
    masses = [int(item * denominator) for item in law]
    request = {
        "effort": 60,
        "success": probability.numerator,
        "denominator": probability.denominator,
        "masses": masses,
        "observed": 52,
        "inclusiveTail": sum(masses[52:]),
        "strictTail": sum(masses[53:]),
    }
    for bad in (
        {**request, "masses": [masses[0] + 1, *masses[1:]]},
        {**request, "inclusiveTail": sum(masses[52:]) + 1},
        {**request, "strictTail": sum(masses[53:]) + 1},
        {**request, "success": probability.denominator + 1},
        {**request, "observed": 61},
    ):
        result = subprocess.run(
            [checker],
            input=json.dumps(bad),
            text=True,
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert result.returncode != 0 and result.stdout.strip() == "rejected"
    wrong = tmp_path / "wrong-checker"
    wrong.write_text("#!/bin/sh\nprintf 'accepted\\n'\n")
    wrong.chmod(0o700)
    with pytest.raises(ValueError, match="checker refused"):
        certify_law(60, probability, 52, wrong)


def test_relative_checker_identity_cannot_be_redirected_by_path(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Hash and execute the same resolved file when PATH contains a namesake."""
    from hashlib import sha256

    chosen = tmp_path / "checker"
    chosen.write_text("#!/bin/sh\nprintf 'bus-binomial-accepted\\n'\n")
    chosen.chmod(0o700)
    shadow_dir = tmp_path / "shadow"
    shadow_dir.mkdir()
    shadow = shadow_dir / "checker"
    shadow.write_text("#!/bin/sh\nprintf 'rejected\\n'\nexit 1\n")
    shadow.chmod(0o700)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", str(shadow_dir))

    account = source_calibration(ROOT, Path("checker"))
    assert account.checker_sha256 == sha256(chosen.read_bytes()).hexdigest()


def test_changed_native_source_refuses(tmp_path: Path) -> None:
    destination = tmp_path / SOURCE
    destination.parent.mkdir(parents=True)
    destination.write_bytes((ROOT / SOURCE).read_bytes() + b" ")
    with pytest.raises(ValueError, match="native source identity"):
        source_panel(tmp_path)


def test_current_host_factors_are_compared_with_retained_product(
    tmp_path: Path,
) -> None:
    result = compare_current_host(ROOT, tmp_path / "current-host")
    assert result.manifest_sha256
    assert result.runtime_sha256
    assert result.lock_custody.historical_lock_sha256 == (
        "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b"
    )
    assert (
        result.lock_custody.current_lock_sha256
        == sha256((ROOT / "uv.lock").read_bytes()).hexdigest()
    )
    assert all(
        abs(a - b) <= F(1, 10**15)
        for a, b in zip(result.current, result.retained, strict=True)
    )


def test_changed_runtime_receipt_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = bussjosjon_binomial._runtime_receipt
    calls = 0

    def changed(root: Path) -> tuple[tuple[str, str], ...]:
        nonlocal calls
        calls += 1
        receipt = original(root)
        return receipt if calls == 1 else (*receipt, ("changed-owner", "different"))

    monkeypatch.setattr(bussjosjon_binomial, "_runtime_receipt", changed)
    with pytest.raises(ValueError, match="changed during"):
        compare_current_host(ROOT, tmp_path / "changed-host")


def test_formal_gate_routes_bus_source_and_checker() -> None:
    """Keep the native packet and its compiled witness in the governed gate."""
    from fnmatch import fnmatchcase

    import yaml

    from bijux_pollenomics_dev.ci.formal import gate

    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_bussjosjon_binomial.py"
    assert selected in gate.CONSUMER_ARGS
    assert any(
        checker.env == "BIJUX_LRA_BUS_BINOMIAL_CHECKER" for checker in gate.CHECKERS
    )
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    for source in (
        str(SOURCE),
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bussjosjon_binomial.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bussjosjon_inflow.py",
        "reports/science/pollen-reconstruction/bussjosjon-point-reveals/product/request.json",
        "formal/Pollenomics/Methods/REVEALS/BusBinomial.lean",
        "docs/development/bussjosjon-binomial-calibration.md",
        selected,
    ):
        assert any(fnmatchcase(source, pattern) for pattern in paths), source
