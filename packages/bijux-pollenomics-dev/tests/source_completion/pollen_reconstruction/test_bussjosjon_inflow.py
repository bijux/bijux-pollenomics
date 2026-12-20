"""Check conditional BUS inflow removals against the retained product."""

from fractions import Fraction
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    bussjosjon_inflow as subject,
)

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/bijux-pollenomics-dev/pyproject.toml").is_file()
)


def test_retained_panel_tipping_and_opposing_bias() -> None:
    """Replay source factors and bracket the exact count tipping point."""
    panel = subject.read_panel(ROOT)
    result = subject.assess(panel)
    assert panel.counts == (52, 8)
    assert result["allowed_integer_removals"] == 476
    assert result["betula_share_lower"] == "0"
    assert result["betula_share_upper"] == "1"
    assert result["strict_betula_only_crossing"] == 13
    assert subject.share(panel, (0, 0)) == subject.share(panel, (26, 4))
    assert (
        subject.share(panel, (12, 0)) > Fraction(1, 2) > subject.share(panel, (13, 0))
    )
    assert subject.share(panel, (0, 4)) > subject.share(panel, (0, 0))
    assert abs(float(subject.share(panel, (0, 0))) * 100 - 56.55) < 0.005


def test_all_integer_removals_obey_exact_direct_formula() -> None:
    """Independently compare every permitted pair with the two-response ratio."""
    panel = subject.Panel((8, 4), (Fraction(3, 2), Fraction(2, 3)))
    for removed_b in range(9):
        for removed_u in range(5):
            b, u = 8 - removed_b, 4 - removed_u
            if not b + u:
                with pytest.raises(ValueError, match="no positive panel mass"):
                    subject.share(panel, (removed_b, removed_u))
                continue
            direct = Fraction(b * 2, 3) / (Fraction(b * 2, 3) + Fraction(u * 3, 2))
            assert subject.share(panel, (removed_b, removed_u)) == direct
    for bad in ((True, 0), (-1, 0), (9, 0), (0, 5)):
        with pytest.raises(ValueError):
            subject.share(panel, bad)


def test_changed_product_files_and_manifest_are_refused(tmp_path: Path) -> None:
    """Changed source identities cannot silently become this retained panel."""
    target = tmp_path / subject.PRODUCT
    target.parent.mkdir(parents=True)
    shutil.copytree(ROOT / subject.PRODUCT, target)
    assert subject.read_panel(tmp_path).counts == (52, 8)
    request = target / "request.json"
    request.write_bytes(request.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Product identity differs"):
        subject.read_panel(tmp_path)
    shutil.copy2(ROOT / subject.PRODUCT / "request.json", request)
    factors = target / "numerical/deposition_factors.csv"
    factors.write_bytes(factors.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Product identity differs"):
        subject.read_panel(tmp_path)
    shutil.copy2(ROOT / subject.PRODUCT / "numerical/deposition_factors.csv", factors)
    manifest = target / "manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Product identity differs"):
        subject.read_panel(tmp_path)


def test_exact_tie_is_not_a_strict_crossing() -> None:
    """An exact half share is not reported as a strict ordering reversal."""
    panel = subject.Panel((4, 2), (Fraction(1), Fraction(1)))
    assert subject.share(panel, (2, 0)) == Fraction(1, 2)
    assert subject.assess(panel)["strict_betula_only_crossing"] == 3
