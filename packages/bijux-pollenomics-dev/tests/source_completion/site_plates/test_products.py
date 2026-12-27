"""Exercise the real vector/PDF peers and publication custody boundaries."""

import csv
from dataclasses import replace
from hashlib import sha256
import io
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates import (
    layout,
    products,
    records,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_plates.printing import (
    Printer,
    capture_browser,
)

from .test_records import fixture

ROOT = Path(__file__).resolve().parents[5]


@pytest.fixture(scope="module", autouse=True)
def pdf_runtime() -> None:
    pytest.importorskip(
        "pypdf", reason="The declared site-plates extra owns PDF runtime custody"
    )


def test_real_private_peers_link_pdf_csv_and_accessible_rows(tmp_path: Path) -> None:
    binary = os.environ.get("SITE_PLATE_BROWSER")
    if binary is None:
        pytest.skip("Owned browser route supplies SITE_PLATE_BROWSER")
    (tmp_path / "artifacts").mkdir()
    d, obs, samples = fixture()
    owners = products.capture_owners(ROOT)
    with Printer(
        tmp_path, tmp_path / "artifacts/print-cache", capture_browser(Path(binary))
    ) as printer:
        peers, account = products.site_peers(d, obs, samples, printer, owners, ROOT)
    rows = list(csv.DictReader(io.StringIO(peers["figure-data.csv"].decode())))
    assert len(rows) == account["row_count"]
    assert len({r["figure_row_id"] for r in rows}) == len(rows)
    assert any(r["status"] == "reported_zero" for r in rows)
    assert (
        b"Early observation" in peers["plate.html"] or b"early" in peers["plate.html"]
    )
    assert peers["plates.pdf"].startswith(b"%PDF-")
    for name, expected in account["peer_sha256"].items():
        assert sha256(peers[name]).hexdigest() == expected
    assert (
        account["scope"]
        == "private_early_native_observations_not_complete_measured_or_modelled_site"
    )


def test_changed_helper_alias_refuses_before_render(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owners = products.capture_owners(ROOT)
    monkeypatch.setattr(layout, "depth_axis", lambda values: values)
    with pytest.raises(ValueError, match="helper callable"):
        owners.assert_unchanged()


def test_changed_source_snapshot_refuses(tmp_path: Path) -> None:
    owners = products.capture_owners(ROOT)
    path = tmp_path / "producer.py"
    path.write_bytes(b"captured")
    owners = replace(owners, snapshots=((path, b"captured"),))
    path.write_bytes(b"replaced")
    with pytest.raises(ValueError, match="producer or runtime"):
        owners.assert_unchanged()


def test_foreign_same_directory_owner_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        records, "__file__", str(Path(records.__file__).with_name("layout.py"))
    )
    with pytest.raises(ValueError, match="checkout owner"):
        products.capture_owners(ROOT)


def test_substituted_callable_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    owners = products.capture_owners(ROOT)
    monkeypatch.setattr(records, "plate_records", lambda *args: None)
    with pytest.raises(ValueError, match="callable changed"):
        owners.assert_unchanged()


def test_changed_runtime_contract_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    owners = products.capture_owners(ROOT)
    monkeypatch.setattr(records, "FIELDS", (*records.FIELDS, "unowned"))
    with pytest.raises(ValueError, match="runtime contract"):
        owners.assert_unchanged()


def test_observed_publisher_requires_source_guard_for_plates(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
        publication,
    )

    with pytest.raises(ValueError, match="guarded source dossiers"):
        publication.publish(
            tmp_path,
            tmp_path / "artifacts/release",
            {},
            [],
            plates=(None, None),  # type: ignore[arg-type]
        )
    assert not (tmp_path / "artifacts/release").exists()


def test_source_mutation_refuses_before_plate_or_final_output(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
        publication,
    )

    class Guard:
        def assert_unchanged(self) -> None:
            pass

    class Runtime:
        browser = Guard()

    def changed() -> None:
        raise ValueError("authority bytes changed")

    with pytest.raises(ValueError, match="authority bytes changed"):
        publication.publish(
            tmp_path,
            tmp_path / "artifacts/release",
            {},
            [],
            dossiers=[],
            source_check=changed,
            plates=(Runtime(), Guard()),  # type: ignore[arg-type]
        )
    assert not (tmp_path / "artifacts/release").exists()


@pytest.mark.parametrize("before_capture", [False, True])
def test_private_numeric_helper_substitution_refuses(
    monkeypatch: pytest.MonkeyPatch, before_capture: bool
) -> None:
    owners = None if before_capture else products.capture_owners(ROOT)
    monkeypatch.setattr(records, "_number", lambda value: "0")
    with pytest.raises(ValueError, match="selected owner|callable changed"):
        if owners is None:
            products.capture_owners(ROOT)
        else:
            owners.assert_unchanged()


def test_printer_method_substitution_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    owners = products.capture_owners(ROOT)
    monkeypatch.setattr(Printer, "pdf", lambda *args, **kwargs: b"foreign")
    with pytest.raises(ValueError, match="callable changed"):
        owners.assert_unchanged()
