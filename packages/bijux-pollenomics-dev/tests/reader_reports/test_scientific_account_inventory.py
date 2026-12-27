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


def test_census_reports_every_invalid_page_in_one_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )
    from bijux_pollenomics_dev.reader_reports.scientific_limits import (
        FIELDS,
        render_report,
    )

    monkeypatch.setattr(scientific_accounts, "load_routes", dict)
    claim = {key: "declared value" for _, key in FIELDS}
    claim.update(
        report_path="reports/science/valid.md",
        resolver_role="source owner",
        reopening_trigger="source reviewed",
        retained_evidence_paths="reports/science/evidence.json",
    )
    valid = render_report(b"# Report\n", claim)
    cases = {
        "reports/science/a-absent.md": b"# An unlisted scientific page\n",
        "reports/science/b-duplicate.md": valid + valid,
        "reports/science/c-empty.md": valid.replace(
            b"**Matched denominator.** declared value", b"**Matched denominator.** "
        ),
        "reports/science/d-nonterminal.md": valid + b"Unowned prose\n",
        "docs/report/e-marked.md": valid.replace(
            b"**Supported claim.**", b"**Unowned claim.**"
        ),
    }
    for relative, raw in cases.items():
        page = tmp_path / relative
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_bytes(raw)
    for relative in verifier().SOFTWARE_NOTICE_PAGES:
        page = tmp_path / relative
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Software notice\n")
    with pytest.raises(ValueError) as caught:
        verifier().verify_scientific_accounts(tmp_path)
    messages = str(caught.value).splitlines()
    assert len(messages) == len(cases)
    assert all(
        sum(relative in message for message in messages) == 1 for relative in cases
    )
    assert all("notices/README.md" not in message for message in messages)
    assert isinstance(caught.value.__cause__, ValueError)


def test_census_keeps_page_failures_when_route_inventory_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    def broken_routes() -> None:
        raise ValueError("route inventory unavailable")

    monkeypatch.setattr(scientific_accounts, "load_routes", broken_routes)
    page = tmp_path / "reports/science/unlisted.md"
    page.parent.mkdir(parents=True)
    page.write_text("# Missing limits\n")
    with pytest.raises(ValueError) as caught:
        verifier().verify_scientific_accounts(tmp_path)
    assert "reports/science/unlisted.md" in str(caught.value)
    assert "route inventory unavailable" in str(caught.value)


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


def test_verifier_refuses_tampered_solsoe_source_claims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    reader = "docs/report/countries/denmark/solsoe-source-lineage/README.md"
    route = scientific_accounts.load_routes()[reader]
    assert route.qualification is not None
    files = {
        reader,
        *(record.path for record in route.qualification.evidence),
        *(account.report_path for account in route.accounts),
    }
    for relative in files:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    monkeypatch.setattr(scientific_accounts, "load_routes", lambda: {reader: route})
    verifier().verify_scientific_accounts(tmp_path)
    page = tmp_path / reader
    old = page.read_bytes()
    changed = old.replace(
        b"91 selected Neotoma samples", b"90 selected Neotoma samples"
    )
    assert changed != old
    page.write_bytes(changed)

    with pytest.raises(ValueError, match="Scientific route is absent or unqualified"):
        verifier().verify_scientific_accounts(tmp_path)
    assert page.read_bytes() == changed


@pytest.mark.parametrize("damage", ["missing", "duplicate", "partial", "nonterminal"])
def test_invalid_scientific_account_reports_its_relative_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    monkeypatch.setattr(scientific_accounts, "load_routes", dict)
    relative = "reports/science/context/invalid-account.md"
    page = tmp_path / relative
    page.parent.mkdir(parents=True)
    valid = (
        ROOT / "reports/science/chronology/abborrtjarnen-bacon/intcal-bracketing.md"
    ).read_bytes()
    page.write_bytes(valid)
    assert verifier().verify_scientific_accounts(tmp_path) == (1, 0)
    if damage == "missing":
        changed = b"# Source account without a limits block\n"
    elif damage == "duplicate":
        changed = valid + valid
    elif damage == "partial":
        changed = valid.replace(b"**Matched denominator.**", b"**Other field.**")
    else:
        changed = valid + b"Unowned trailing prose\n"
    assert changed != valid
    page.write_bytes(changed)
    with pytest.raises(ValueError) as caught:
        verifier().verify_scientific_accounts(tmp_path)
    assert str(caught.value).startswith(f"Scientific account {relative}: ")
    assert isinstance(caught.value.__cause__, ValueError)
    assert page.read_bytes() == changed
