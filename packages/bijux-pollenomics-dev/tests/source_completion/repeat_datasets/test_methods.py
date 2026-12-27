"""Require evaluated metadata rights and matching bytes before method comparison."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics_dev.source_completion.pollen_count_balance.access import (
    CountAccess,
)
from bijux_pollenomics_dev.source_completion.repeat_datasets.access import PURPOSE
from bijux_pollenomics_dev.source_completion.repeat_datasets.methods import (
    collect_method_fields,
)


def fixture(
    tmp_path: Path,
    *,
    historical: bool = False,
    changed: bool = False,
    invalid_number: float | None = None,
) -> tuple[Any, CountAccess]:
    """Create synthetic immutable custody and an evaluated metadata-only result."""
    site: dict[str, Any] = {
        "siteid": 2,
        "geography": "excluded-site-coordinate",
        "collectionunit": {
            "collectionunitid": 3,
            "collectiondevice": "source corer",
            "notes": "retained note",
            "gpslocation": "excluded-unit-coordinate",
            "colldate": None,
            "dataset": {"datasetid": 1, "samples": []},
        },
    }
    if invalid_number is not None:
        site["geography"] = {"coordinates": [invalid_number, 60]}
    raw = json.dumps({"rows": [{"site": site}]}).encode()
    (tmp_path / "part-001.json").write_bytes(raw)
    if changed:
        site["collectionunit"]["notes"] = "changed note"
    public = json.dumps({"status": "success", "data": [{"site": site}]}).encode()
    public_path = tmp_path / "1.json"
    public_path.write_bytes(public)
    source_bytes = raw if historical else public
    source = SourceIdentity(
        "neotoma:dataset:1", "a" * 64, sha256(source_bytes).hexdigest()
    )
    scopes = [("metadata", use) for use in ("analysis", "internal", "derivative")]
    scopes.append(("exports", "internal"))
    records = tuple(
        DecisionRecord(
            ":".join(scope),
            UseRequest(source, *scope, PURPOSE),
            "allow",
            "synthetic-preparer",
            "synthetic-reviewer",
            "independent_reviewer",
            "synthetic-evidence",
        )
        for scope in scopes
    )
    result = materialize_internal(
        MaterializationPlan((source,), ("metadata",), PURPOSE),
        records,
        context={},
        verify=lambda _r: True,
        load_source=lambda _s: source_bytes,
        compute=lambda _captured: {},
        additional_requirements=tuple(scopes[2:]),
    )

    class Evidence:
        raw_root = tmp_path
        raw_files = (("part-001.json", sha256(raw).hexdigest()),)

        def assert_unchanged(self) -> None:
            assert (self.raw_root / "part-001.json").read_bytes() == raw

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "sha256:" + "a" * 64}

    return Evidence(), CountAccess(
        {},
        {},
        ((public_path, public),),
        "b" * 64,
        metadata={1: result},
        purpose=PURPOSE,
    )


def test_current_methods_match_and_exclude_unrequested_geography(
    tmp_path: Path,
) -> None:
    evidence, access = fixture(tmp_path)
    result = collect_method_fields(evidence, access, {"neotoma:dataset:1"})[
        "neotoma:dataset:1"
    ]
    assert result["status"] == "matched_current_method_fields"
    assert result["values"]["collectiondevice"] == "source corer"
    assert result["field_presence"]["colldate"] is True
    assert result["values"]["colldate"] is None
    assert result["field_presence"]["handle"] is False
    assert "excluded" not in json.dumps(result)


def test_changed_current_method_fields_do_not_silently_transfer(tmp_path: Path) -> None:
    evidence, access = fixture(tmp_path, changed=True)
    result = collect_method_fields(evidence, access, {"neotoma:dataset:1"})
    assert result == {"neotoma:dataset:1": {"status": "current_method_fields_differ"}}


def test_historical_metadata_uses_its_exact_evaluated_part(tmp_path: Path) -> None:
    evidence, access = fixture(tmp_path, historical=True)
    result = collect_method_fields(evidence, access, {"neotoma:dataset:1"})[
        "neotoma:dataset:1"
    ]
    assert result["status"] == "licensed_retained_method_fields"
    assert result["values"]["notes"] == "retained note"


def test_no_metadata_authority_does_not_expose_method_fields(tmp_path: Path) -> None:
    evidence, access = fixture(tmp_path)
    access = CountAccess({}, {}, access.files, access.capture_sha256, purpose=PURPOSE)
    assert collect_method_fields(evidence, access, {"neotoma:dataset:1"}) == {
        "neotoma:dataset:1": {"status": "metadata_not_granted"}
    }


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_method_projection_rejects_nonfinite_captured_json(
    tmp_path: Path, value: float
) -> None:
    evidence, access = fixture(tmp_path, invalid_number=value)
    with pytest.raises(ValueError, match="non-finite"):
        collect_method_fields(evidence, access, {"neotoma:dataset:1"})
