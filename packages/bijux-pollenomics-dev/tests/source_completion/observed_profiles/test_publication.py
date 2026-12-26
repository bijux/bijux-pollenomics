"""Private site peers preserve input provenance and validated parent ownership."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any
from xml.etree import ElementTree as ET

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    publication,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.profiles import (
    build_profiles,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.render import (
    svg_bytes,
)

from .test_profiles import counts


def test_figure_separates_zero_and_missing_without_connected_series() -> None:
    product = build_profiles(counts())
    root = ET.fromstring(
        svg_bytes(
            product["sites"][0],
            product["observations"][:3],
            {"command": ["source-command"]},
        )
    )
    ns = {"svg": "http://www.w3.org/2000/svg"}
    circles = root.findall(".//svg:circle", ns)
    assert len(circles) == 2
    assert {circle.attrib["fill"] for circle in circles} == {"none", "#146b8c"}
    assert "Crosses are unreported" in " ".join(root.itertext())
    assert not root.findall(".//svg:polyline", ns)
    assert not root.findall(".//svg:line", ns)


def test_private_peers_hash_modes_and_all_site_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "artifacts").mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    out = tmp_path / "artifacts" / "site-profiles"
    manifest = publication.publish(
        tmp_path, out, build_profiles(counts()), ["source-command"]
    )
    for name, expected in manifest["product_sha256"].items():
        assert sha256((out / name).read_bytes()).hexdigest() == expected
        assert (out / name).stat().st_mode & 0o077 == 0
    assert out.stat().st_mode & 0o077 == 0
    assert (out / "sites/1/observations.csv").is_file()
    assert (out / "sites/2/observed.svg").is_file()
    assert (out / "sites/2/cereal-episodes.csv").is_file()
    assert "sites/1/observed.svg" in (out / "index.html").read_text()
    assert "sites/2/observed.svg" in (out / "index.html").read_text()
    assert manifest["percent_or_cover_values_computed"] is False
    assert (
        json.loads((out / "manifest.json").read_bytes())["repository_revision"]
        == "b" * 40
    )
    with pytest.raises(ValueError):
        publication.publish(tmp_path, out, build_profiles(counts()), ["source-command"])


@pytest.mark.parametrize("redirected", [False, True])
def test_parent_swap_refuses_before_any_site_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, redirected: bool
) -> None:
    parent = tmp_path / "artifacts" / "profiles"
    parent.mkdir(parents=True)
    (parent / "essential").write_text("preserve")
    original = parent.with_name("original-profile-parent")
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: "b" * 40 + "\n"
    )
    encode = publication.csv_bytes
    swapped = False

    def swap(rows: list[dict[str, Any]]) -> bytes:
        nonlocal swapped
        if not swapped:
            parent.rename(original)
            if redirected:
                parent.symlink_to(outside, target_is_directory=True)
            else:
                parent.mkdir()
            swapped = True
        return encode(rows)

    monkeypatch.setattr(publication, "csv_bytes", swap)
    with pytest.raises(ValueError, match="parent changed|redirected"):
        publication.publish(
            tmp_path,
            parent / "native-profiles",
            build_profiles(counts()),
            ["source-command"],
        )
    assert (original / "essential").read_text() == "preserve"
    assert not (original / "native-profiles").exists()
    assert not (parent / "native-profiles").exists()
    assert not (outside / "native-profiles").exists()
