"""Check the SVAR numeric role against independent historical Git bytes."""

from hashlib import sha256
from pathlib import Path
import subprocess
from types import SimpleNamespace
from typing import cast

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import (
    JsonObject,
    ReportRebuildError,
)
from bijux_pollenomics_dev.ci.report_rebuild.retained_source import SourceCapsule
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_correspondence import (
    validated_current_scientific_source,
)
from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles.svar_numeric_admission import (
    SVAR_COLLECTION_SOURCE,
)

ROOT = Path(__file__).resolve().parents[7]
LOGICAL = f"source/{SVAR_COLLECTION_SOURCE}"


@pytest.fixture
def actors(tmp_path: Path) -> tuple[SimpleNamespace, JsonObject]:
    old = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "show",
            f"22f6f21b5d28cf088c718c0376c78a8887852a70:{SVAR_COLLECTION_SOURCE}",
        ],
        capture_output=True,
        check=False,
    )
    if old.returncode:
        pytest.skip("Historical SVAR source revision is unavailable in this checkout")
    historical = {"bytes": len(old.stdout), "sha256": sha256(old.stdout).hexdigest()}
    assert historical["sha256"] == (
        "78bcd83c7f2ec2d9002acf2aeedb470d2bebcae7c151c5a818ab1b73b13ed921"
    )
    current = tmp_path / SVAR_COLLECTION_SOURCE
    current.parent.mkdir(parents=True)
    current.write_bytes((ROOT / SVAR_COLLECTION_SOURCE).read_bytes())
    capsule = SimpleNamespace(
        repository=tmp_path,
        detached=frozenset({LOGICAL}),
        descriptor=SimpleNamespace(
            members={LOGICAL: historical},
            groups=[{"resolved_paths": [(LOGICAL, SVAR_COLLECTION_SOURCE)]}],
        ),
        fresh=lambda: None,
        read_source=lambda member: old.stdout if member == LOGICAL else b"",
    )
    return capsule, {"path": SVAR_COLLECTION_SOURCE, **historical}


def test_original_svar_actor_is_preserved_without_execution_claim(
    tmp_path: Path, actors: tuple[SimpleNamespace, JsonObject]
) -> None:
    capsule, historical = actors
    role = validated_current_scientific_source(
        tmp_path, historical, LOGICAL, cast(SourceCapsule, capsule)
    )
    assert role is not None
    assert role["classification"] == "historical_svar_numeric_actor"
    assert role["current_execution_claimed"] is False
    assert role["numeric_equivalence_claimed"] is False


@pytest.mark.parametrize("change", ["other owner", "unreviewed current guard"])
def test_svar_actor_role_refuses_wrong_ownership_and_code_changes(
    tmp_path: Path,
    actors: tuple[SimpleNamespace, JsonObject],
    change: str,
) -> None:
    capsule, historical = actors
    current = tmp_path / SVAR_COLLECTION_SOURCE
    if change == "other owner":
        capsule.descriptor.groups[0]["resolved_paths"] = [(LOGICAL, "unrelated.py")]
    else:
        body = current.read_bytes()
        altered = body.replace(b"if result == 0.0", b"if result != 0.0", 1)
        assert altered != body and len(altered) == len(body)
        current.write_bytes(altered)
    with pytest.raises(ReportRebuildError, match="SVAR numeric actor"):
        validated_current_scientific_source(
            tmp_path, historical, LOGICAL, cast(SourceCapsule, capsule)
        )
