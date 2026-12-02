"""Keep scientific accounts complete without treating software notices as accounts."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[4]


def verifier() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "scientific_account_verifier", ROOT / "reports/verify.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_current_scientific_accounts_include_valid_limits() -> None:
    accounts, _routes = verifier().verify_scientific_accounts(ROOT)
    assert accounts > 0


def test_unregistered_notice_path_cannot_bypass_account_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    monkeypatch.setattr(scientific_accounts, "load_routes", dict)
    page = tmp_path / "reports/science/example/notices/README.md"
    page.parent.mkdir(parents=True)
    page.write_text("# A scientific account without limits\n")
    with pytest.raises(ValueError, match="Scientific limits block is absent"):
        verifier().verify_scientific_accounts(tmp_path)


def test_only_recorded_software_notice_pages_are_excluded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    monkeypatch.setattr(scientific_accounts, "load_routes", dict)
    for relative in (
        "reports/science/source-integrity/neotoma/recorded-source-atlas/notices/README.md",
        "reports/science/source-integrity/raa/native-registry-cells/notices/README.md",
    ):
        page = tmp_path / relative
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Map software notices\n")
    assert verifier().verify_scientific_accounts(tmp_path) == (0, 0)


def test_malformed_limits_on_notice_are_not_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    monkeypatch.setattr(scientific_accounts, "load_routes", dict)
    page = (
        tmp_path
        / "reports/science/source-integrity/neotoma/recorded-source-atlas/notices/README.md"
    )
    page.parent.mkdir(parents=True)
    page.write_text(
        "# Map software notices\n<!-- scientific-verification-and-limits:begin -->\n"
    )
    with pytest.raises(ValueError, match="markers"):
        verifier().verify_scientific_accounts(tmp_path)


def test_current_source_lock_inventories_are_sorted_and_disjoint() -> None:
    import json

    lock = json.loads((ROOT / "reports/source-lock.json").read_bytes())
    for key in ("reports", "maintained_paths"):
        assert lock[key] == sorted(set(lock[key]))
    assert not set(lock["maintained_paths"]) & set(lock["sources"])


def test_current_source_lock_covers_all_report_pages() -> None:
    import json

    lock = json.loads((ROOT / "reports/source-lock.json").read_bytes())
    actual = sorted(
        path.relative_to(ROOT).as_posix() for path in (ROOT / "reports").rglob("*.md")
    )
    assert lock["reports"] == actual
