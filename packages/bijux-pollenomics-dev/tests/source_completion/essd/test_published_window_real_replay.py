"""Exercise the real numerical writer with an optional qualified source snapshot.

The synthetic manifest pins a current-input witness; it is not a historical
production replay and does not authorize redistribution of source material.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.essd import (
    published_window_provenance as subject,
)

CURRENT_INPUTS = {
    "paper-correspondence.csv": "1380633da596cfa0a51ec94ef885a7e94eecc617e37d78d0ed7c4f22121f5029",
    "report.json": "efcfce2e75ea4c98367e22bd8f0d4d28e123776b52436bef2e966f615f4b16bc",
}
CURRENT_OUTPUTS = {
    "REPORT.md": (
        2002,
        "2a19ff9e6c146b29654a90c4713160f0d9113225db92dd57766317ef5bb70040",
    ),
    "paper-correspondence.csv": (
        18251,
        "4e94395f4aca4ba7888b7a5ffb6b6e076af3da6e52e5497eb25490843c9e9257",
    ),
    "report.json": (
        3957,
        "4148c883e2cd354be61ea3094d6e21611eead5647f450e45596dcadde15f6bd1",
    ),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def real_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, Path]:
    repository = os.environ.get("BIJUX_LANDCLIM_REPOSITORY")
    source_root = os.environ.get("BIJUX_LANDCLIM_SOURCE_ROOT")
    if not repository or not source_root:
        pytest.skip("qualified LandClim source and repository were not configured")
    root = Path(repository).resolve()
    source = Path(source_root).resolve()
    if not tmp_path.resolve().is_relative_to(root / "artifacts"):
        pytest.fail("integration basetemp must be inside the repository artifacts")
    import bijux_pollenomics_dev.essd_reproduction as owner

    monkeypatch.setattr(
        owner,
        "__path__",
        [
            str(
                root
                / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction"
            )
        ],
    )
    monkeypatch.delitem(sys.modules, subject.CORE, raising=False)
    return root, source, tmp_path


def test_exact_policy_with_real_writer_and_synthetic_current_manifest(
    real_case: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, scratch = real_case
    manifest_path = root / subject.MANIFEST
    assert digest(manifest_path) == subject.MANIFEST_SHA256
    manifest = json.loads(manifest_path.read_bytes())
    for path in subject.INPUTS[:2]:
        actual = root / path
        expected = CURRENT_INPUTS[path.name]
        assert digest(actual) == expected
        manifest["repository_inputs"][path.as_posix()] = {
            "bytes": actual.stat().st_size,
            "sha256": expected,
        }
    manifest["outputs"] = {
        name: {"bytes": size, "sha256": sha}
        for name, (size, sha) in CURRENT_OUTPUTS.items()
    }
    synthetic = scratch / "current-input-manifest.json"
    synthetic.write_text(json.dumps(manifest, sort_keys=True) + "\n")
    monkeypatch.setattr(subject, "MANIFEST", synthetic.relative_to(root))
    monkeypatch.setattr(subject, "MANIFEST_SHA256", digest(synthetic))
    output = scratch / "exact-result"
    subject.run(root, source, subject.DESCRIPTOR, output, mode="exact-pinned")
    assert {p.name for p in output.iterdir()} == set(CURRENT_OUTPUTS)
    for name, (size, sha) in CURRENT_OUTPUTS.items():
        assert (output / name).stat().st_size == size
        assert digest(output / name) == sha


def test_qualified_writer_refuses_changed_window(
    real_case: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, scratch = real_case
    original_loads = json.loads
    mutated = 0

    def changed_window(
        payload: str | bytes | bytearray, *args: Any, **kwargs: Any
    ) -> Any:
        nonlocal mutated
        value = original_loads(payload, *args, **kwargs)
        if (
            isinstance(value, dict)
            and value.get("schema_version")
            == "landclimii-published-window-correspondence.v1"
        ):
            value["author_bin_bounds_bp"] = [100, 351]
            mutated += 1
        return value

    monkeypatch.setattr(json, "loads", changed_window)
    output = scratch / "wrong-window-result"
    with pytest.raises(ValueError, match="declared scope"):
        subject.run(root, source, subject.DESCRIPTOR, output, mode="current")
    assert mutated == 1
    assert not output.exists()
