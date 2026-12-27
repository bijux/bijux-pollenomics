"""Private dossier pages preserve the full register and missingness."""

from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    publication,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.profiles import (
    build_profiles,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.site_dossiers.records import (
    build_dossiers,
)

from ..observed_profiles.test_profiles import counts
from .test_records import inputs


def test_private_dossier_routes_include_zero_sample_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    table, profile, historical, access, comparisons = inputs()
    historical["window_witnesses"][0]["window"] = 1
    dossiers = build_dossiers(table, profile, historical, access, comparisons)
    output = tmp_path / "artifacts/profiles"
    product = build_profiles(counts())
    product["source_count_account"]["native_decimal"] = Decimal("0.1234567890123456789")
    manifest = publication.publish(
        tmp_path,
        output,
        product,
        ["synthetic-command"],
        dossiers=dossiers,
    )
    assert manifest["dossier_site_count"] == 3
    assert json.loads((output / "manifest.json").read_bytes(), parse_float=Decimal)[
        "source_count_account"
    ]["native_decimal"] == Decimal("0.1234567890123456789")
    assert (output / "sites/1/index.html").is_file()
    assert "neotoma:sample:1" in (output / "sites/1/index.html").read_text()
    assert (
        "Older-window source-positive occurrence"
        in (output / "sites/1/index.html").read_text()
    )
    assert (
        "View all 1 endpoint witness rows"
        in (output / "sites/1/index.html").read_text()
    )
    assert "unreviewed historical lookup" in (output / "sites/1/index.html").read_text()
    assert "<li>" in (output / "sites/1/index.html").read_text()
    assert (
        "unavailable_no_approved_chronology"
        not in (output / "sites/1/index.html").read_text()
    )
    assert (output / "sites/3/index.html").is_file()
    assert "sites/3/index.html" in (output / "index.html").read_text()
    parent = json.loads((output / "sites/3/dossier.json").read_bytes())
    assert parent["registered_samples"] == 0
    assert (
        parent["dataset_timeline"][0]["count_source_status"]
        == "unavailable_no_registered_samples"
    )
    assert 'href="observed.svg"' not in (output / "sites/3/index.html").read_text()
    for name in manifest["product_sha256"]:
        assert (output / name).stat().st_mode & 0o077 == 0


def test_changed_source_refuses_before_private_attachment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    table, profile, historical, access, comparisons = inputs()
    dossiers = build_dossiers(table, profile, historical, access, comparisons)
    output = tmp_path / "artifacts/profiles"

    def changed_source() -> None:
        raise ValueError("Dossier source changed during preparation")

    with pytest.raises(ValueError, match="source changed"):
        publication.publish(
            tmp_path,
            output,
            build_profiles(counts()),
            ["synthetic-command"],
            dossiers=dossiers,
            source_check=changed_source,
        )
    assert not output.exists()


def test_source_change_during_private_writes_leaves_no_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    table, profile, historical, access, comparisons = inputs()
    dossiers = build_dossiers(table, profile, historical, access, comparisons)
    output = tmp_path / "artifacts/profiles"
    calls = 0

    def changed_source() -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ValueError("Dossier source changed during preparation")

    with pytest.raises(ValueError, match="source changed"):
        publication.publish(
            tmp_path,
            output,
            build_profiles(counts()),
            ["synthetic-command"],
            dossiers=dossiers,
            source_check=changed_source,
        )
    assert output.stat().st_mode & 0o077 == 0
    assert not (output / "manifest.json").exists()


def test_default_publication_does_not_require_optional_arrow(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    script = """
import builtins
from pathlib import Path
import subprocess
import sys
original_import = builtins.__import__
def reject_arrow(name, *args, **kwargs):
    if name == 'pyarrow' or name.startswith('pyarrow.'):
        raise ImportError('Arrow deliberately unavailable')
    return original_import(name, *args, **kwargs)
builtins.__import__ = reject_arrow
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import publication
subprocess.check_output = lambda *args, **kwargs: 'b' * 40 + '\\n'
root = Path(sys.argv[1])
product = {'sites': [], 'samples': [], 'observations': [], 'source_count_account': {}}
publication.publish(root, root / 'artifacts' / 'default', product, ['test'])
assert (root / 'artifacts' / 'default' / 'manifest.json').is_file()
"""
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], check=True)
