"""The active Solsø owner retains its source identities and historical report."""

import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.configured_owner import (
    resolve_configured_owner,
)

ROOT = Path(__file__).resolve().parents[5]
OWNER = "countries/denmark/solsoe-source-lineage/report-products"
REPORTS = Path("docs/report/countries/denmark/solsoe-source-lineage")


def test_active_owner_and_reader_distinguish_source_epochs() -> None:
    owner = resolve_configured_owner(ROOT, OWNER)
    target = str(REPORTS / "source-correspondence.json")
    assert set(owner.expected_outputs) == {target}
    assert {
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/raw/landclim_ii_contributors.xlsx",
        "docs/report/source-relations/neotoma/pollen-screen/report.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/solsoe_local_ledger.py",
    } <= set(owner.inputs)
    old = (ROOT / REPORTS / "report.json").read_bytes()
    current = (ROOT / target).read_bytes()
    assert (
        hashlib.sha256(old).hexdigest()
        == "508c3808131dddc4f4c455a42c4f16af37fe0e01793ff7e3da9562bfda9238e6"
    )
    assert (
        hashlib.sha256(current).hexdigest()
        == "658439b5e4decf4d93084b0e4f7ab070f74dfded22649027e50a0192bf80d18f"
    )
    prior, fresh = json.loads(old), json.loads(current)
    assert {key: value for key, value in prior.items() if key != "inputs"} == {
        key: value for key, value in fresh.items() if key != "inputs"
    }
    body = (ROOT / REPORTS / "README.md").read_text()
    assert "(source-correspondence.json)" in body and "(report.json)" in body


def test_portal_refuses_a_changed_current_result(tmp_path: Path) -> None:
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
        publish_scientific_routes,
    )

    relative = Path("countries/denmark/solsoe-source-lineage")
    source = ROOT / "docs/report" / relative
    destination = tmp_path / relative
    destination.mkdir(parents=True)
    (destination / "closed-central-point-selection").mkdir()
    for name in (
        "README.md",
        "report.json",
        "source-correspondence.json",
        "closed-central-point-selection/report.json",
    ):
        shutil.copyfile(source / name, destination / name)
    assert publish_scientific_routes(tmp_path) == 1
    page = (destination / "README.md").read_bytes()
    assert b"(source-correspondence.json)" in page and b"(report.json)" in page
    (destination / "source-correspondence.json").write_text("{}")
    with pytest.raises(ValueError, match="qualification evidence changed"):
        publish_scientific_routes(tmp_path)
    assert (destination / "README.md").read_bytes() == page


def test_portal_renders_solsoe_counts_from_pinned_source(tmp_path: Path) -> None:
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal.publication import (
        publish_report_portal,
    )

    relative = Path("countries/denmark/solsoe-source-lineage")
    source = ROOT / "docs/report" / relative
    destination = tmp_path / relative
    (destination / "closed-central-point-selection").mkdir(parents=True)
    for name in (
        "README.md",
        "report.json",
        "source-correspondence.json",
        "closed-central-point-selection/report.json",
    ):
        shutil.copyfile(source / name, destination / name)

    publish_report_portal(tmp_path)
    page = destination / "README.md"
    first = page.read_bytes()
    assert b"<!-- solsoe-source-claims:begin -->" in first
    assert b"91 selected" in first
    changed = first.replace(b"91 selected", b"90 selected")
    assert changed != first
    page.write_bytes(changed)

    publish_report_portal(tmp_path)
    assert page.read_bytes() == first


@pytest.mark.parametrize("markers", ["missing", "duplicate", "reversed"])
def test_portal_refuses_invalid_solsoe_claim_markers_without_partial_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, markers: str
) -> None:
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )

    relative = Path("countries/denmark/solsoe-source-lineage")
    source = ROOT / "docs/report" / relative
    destination = tmp_path / relative
    (destination / "closed-central-point-selection").mkdir(parents=True)
    for name in (
        "README.md",
        "report.json",
        "source-correspondence.json",
        "closed-central-point-selection/report.json",
    ):
        shutil.copyfile(source / name, destination / name)

    page = destination / "README.md"
    raw = page.read_bytes()
    begin = b"<!-- solsoe-source-claims:begin -->"
    end = b"<!-- solsoe-source-claims:end -->"
    if markers == "missing":
        raw = raw.replace(begin, b"")
    elif markers == "duplicate":
        raw = raw.replace(begin, begin + begin)
    else:
        raw = (
            raw.replace(begin, b"TEMP_MARKER")
            .replace(end, begin)
            .replace(b"TEMP_MARKER", end)
        )
    page.write_bytes(raw)
    other = tmp_path / "example" / "README.md"
    other.parent.mkdir()
    other.write_bytes(b"# Another reader\n")
    route = scientific_accounts.load_routes()[
        "docs/report/countries/denmark/solsoe-source-lineage/README.md"
    ]
    other_route = scientific_accounts.Route(
        "docs/report/example/README.md",
        (scientific_accounts.Account("reports/science/solsoe-lra-input.md"),),
        "Separate reader",
    )
    monkeypatch.setattr(
        scientific_accounts,
        "load_routes",
        lambda: {other_route.reader_path: other_route, route.reader_path: route},
    )

    with pytest.raises(ValueError, match="Solsø source claims markers"):
        scientific_accounts.publish_scientific_routes(tmp_path)
    assert other.read_bytes() == b"# Another reader\n"
    assert page.read_bytes() == raw


@pytest.mark.parametrize(
    "mutation", ["count", "site", "boolean", "duplicate_core", "admission"]
)
def test_portal_refuses_invalid_pinned_solsoe_facts(
    tmp_path: Path, mutation: str
) -> None:
    import dataclasses

    from bijux_pollenomics.reporting.presentation.report_portal.scientific_accounts import (
        load_routes,
    )
    from bijux_pollenomics.reporting.presentation.report_portal.solsoe_claims import (
        READER,
        SOURCE,
        render_source_claims,
    )

    route = load_routes()[READER]
    assert route.qualification is not None
    qualification = route.qualification
    source = ROOT / SOURCE
    data = json.loads(source.read_bytes())
    if mutation == "count":
        data["neotoma"]["held_out_selected_sample_count"] = 90
    elif mutation == "site":
        data["site_id"] = "neotoma:site:1"
    elif mutation == "boolean":
        data["landclim_ii"]["reported_pollen_samples"] = True
    elif mutation == "duplicate_core":
        data["neotoma"]["cores"][1]["dataset_id"] = data["neotoma"]["cores"][0][
            "dataset_id"
        ]
    else:
        data["lra_admitted_samples"] = 1
    content = json.dumps(data).encode()
    output = (
        tmp_path / "countries/denmark/solsoe-source-lineage/source-correspondence.json"
    )
    output.parent.mkdir(parents=True)
    output.write_bytes(content)
    evidence = tuple(
        dataclasses.replace(pin, sha256=hashlib.sha256(content).hexdigest())
        if pin.path == SOURCE
        else pin
        for pin in qualification.evidence
    )
    qualification = dataclasses.replace(qualification, evidence=evidence)
    page = (ROOT / READER).read_bytes()

    with pytest.raises(ValueError, match="Solsø source claims evidence is malformed"):
        render_source_claims(tmp_path, page, qualification)


def test_portal_uses_changed_coherent_source_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A synthetic repin exercises rendering, not consistency of historical reports."""
    import dataclasses
    import shutil

    from bijux_pollenomics.reporting.presentation.report_portal import (
        scientific_accounts,
    )
    from bijux_pollenomics.reporting.presentation.report_portal.solsoe_claims import (
        READER,
        SOURCE,
    )

    relative = Path("countries/denmark/solsoe-source-lineage")
    source = ROOT / "docs/report" / relative
    destination = tmp_path / relative
    (destination / "closed-central-point-selection").mkdir(parents=True)
    for name in (
        "README.md",
        "report.json",
        "source-correspondence.json",
        "closed-central-point-selection/report.json",
    ):
        shutil.copyfile(source / name, destination / name)
    source_account = destination / "source-correspondence.json"
    data = json.loads(source_account.read_bytes())
    data["neotoma"]["held_out_selected_sample_count"] = 90
    data["neotoma"]["cores"][0]["selected_sample_count"] = 64
    content = json.dumps(data).encode()
    source_account.write_bytes(content)
    route = scientific_accounts.load_routes()[READER]
    assert route.qualification is not None
    qualification = route.qualification
    pins = tuple(
        dataclasses.replace(pin, sha256=hashlib.sha256(content).hexdigest())
        if pin.path == SOURCE
        else pin
        for pin in qualification.evidence
    )
    route = dataclasses.replace(
        route, qualification=dataclasses.replace(qualification, evidence=pins)
    )
    monkeypatch.setattr(scientific_accounts, "load_routes", lambda: {READER: route})

    assert scientific_accounts.publish_scientific_routes(tmp_path) == 1
    page = (destination / "README.md").read_bytes()
    assert b"90 selected Neotoma samples" in page
    assert b"91 selected Neotoma samples" not in page
