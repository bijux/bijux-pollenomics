"""Exercise the versioned geodesic path through the product materializer."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

from bijux_pollenomics.analysis.propagation.outputs import (
    GEODESIC_PROPAGATION_PRODUCER_SOURCE_PATHS,
)
from tests.support.repository import REPOSITORY_ROOT, SCIENTIFIC_CONTRACTS_ROOT

from .support import _event, _materialize, _read_json


def test_versioned_materialization_validates_and_publishes_coincidence(
    tmp_path: Path, schema_root: Path
) -> None:
    for name in ("propagation-model.v2.yaml", "propagation-candidate.v2.schema.json"):
        shutil.copyfile(SCIENTIFIC_CONTRACTS_ROOT / name, schema_root / name)
    records = [
        {
            "path": path,
            "sha256": hashlib.sha256((REPOSITORY_ROOT / path).read_bytes()).hexdigest(),
        }
        for path in GEODESIC_PROPAGATION_PRODUCER_SOURCE_PATHS
    ]
    producer_digest = hashlib.sha256(
        json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    contract = schema_root / "propagation-model.v2.yaml"
    output = tmp_path / "output"
    _materialize(
        output_root=output,
        allowed_output_parent=tmp_path,
        schema_root=schema_root,
        events=(
            _event("older", latitude=60, longitude=-180, age_bp=200),
            _event("younger", latitude=60, longitude=180, age_bp=100),
        ),
        accepted_mapping_count=1,
        propagation_contract_version="2.0.0",
        propagation_contract_path=contract,
        propagation_contract_digest=hashlib.sha256(contract.read_bytes()).hexdigest(),
        propagation_producer_version="2",
        propagation_producer_digest=producer_digest,
    )
    candidates = _read_json(output / "primary_scenario_candidates.json")
    rows = candidates["records"]
    assert len(rows) == 2
    assert all(row["reported_coordinates_equal"] is False for row in rows)
    assert all(row["shared_location"] is True for row in rows)
    assert all(row["schema_version"] == "2.0.0" for row in rows)
    manifest = _read_json(output / "manifest.json")
    assert manifest["propagation_contract_version"] == "2.0.0"
    assert any(
        row["name"] == "propagation-candidate.v2.schema.json"
        for row in manifest["validated_record_schemas"]
    )


def test_old_and_new_candidate_schemas_refuse_the_other_profile(
    tmp_path: Path, schema_root: Path
) -> None:
    from jsonschema import Draft202012Validator

    from bijux_pollenomics.analysis.propagation.network import evaluate_propagation_pair

    a = _event("older", latitude=60, longitude=-180, age_bp=200)
    b = _event("younger", latitude=60, longitude=180, age_bp=100)
    old = evaluate_propagation_pair(a, b, geodesic_coverage=False).as_dict()
    new = evaluate_propagation_pair(a, b, geodesic_coverage=True).as_dict()
    old_schema = json.loads(
        (schema_root / "propagation-candidate.schema.json").read_text()
    )
    new_schema = json.loads(
        (SCIENTIFIC_CONTRACTS_ROOT / "propagation-candidate.v2.schema.json").read_text()
    )
    assert Draft202012Validator(old_schema).is_valid(old)
    assert not Draft202012Validator(old_schema).is_valid(new)
    assert Draft202012Validator(new_schema).is_valid(new)
    assert not Draft202012Validator(new_schema).is_valid(old)


def test_versioned_schema_refuses_missing_coincidence_field(schema_root: Path) -> None:
    import pytest

    from bijux_pollenomics.analysis.propagation.outputs import (
        PropagationOutputRefusalError,
    )
    from bijux_pollenomics.analysis.propagation.outputs.inputs import (
        _load_and_check_schemas,
    )

    name = "propagation-candidate.v2.schema.json"
    schema = json.loads((SCIENTIFIC_CONTRACTS_ROOT / name).read_text())
    for field in ("reported_coordinates_equal", "shared_location"):
        modified = json.loads(json.dumps(schema))
        modified["required"].remove(field)
        (schema_root / name).write_text(json.dumps(modified))
        with pytest.raises(
            PropagationOutputRefusalError, match="geodesic candidate schema differs"
        ):
            _load_and_check_schemas(schema_root, geodesic_coverage=True)


def test_versioned_contract_refuses_false_numeric_identity(schema_root: Path) -> None:
    import pytest

    from bijux_pollenomics.analysis.propagation.outputs import (
        PropagationOutputRefusalError,
    )
    from bijux_pollenomics.analysis.propagation.outputs.contracts import (
        _validate_propagation_contract_identity,
    )

    path = schema_root / "propagation-model.v2.yaml"
    source = (SCIENTIFIC_CONTRACTS_ROOT / path.name).read_text()
    path.write_text(
        source.replace(
            "establishes_same_physical_site: false", "establishes_same_physical_site: 0"
        )
    )
    with pytest.raises(
        PropagationOutputRefusalError, match="geodesic coordinate contract differs"
    ):
        _validate_propagation_contract_identity(
            path,
            schema_root=schema_root,
            propagation_contract_version="2.0.0",
            propagation_contract_digest=hashlib.sha256(path.read_bytes()).hexdigest(),
        )


def test_legacy_materialization_requires_explicit_replay(tmp_path: Path) -> None:
    import pytest

    from bijux_pollenomics.analysis.propagation.outputs import (
        PropagationOutputRefusalError,
        materialize_propagation_outputs,
    )

    with pytest.raises(
        PropagationOutputRefusalError, match="requires explicit historical replay"
    ):
        materialize_propagation_outputs(
            (),
            output_root=tmp_path / "out",
            allowed_output_parent=tmp_path,
            schema_root=tmp_path,
            classification_bundle_root=tmp_path,
            propagation_contract_path=tmp_path / "contract",
            repository_root=tmp_path,
            build_id="build",
            classification_contract_version="classification.v1",
            classification_review_digest="0" * 64,
            accepted_classification_mapping_count=0,
            propagation_contract_version="1.0.0",
            propagation_contract_digest="0" * 64,
            propagation_producer_id="producer",
            propagation_producer_version="1",
            propagation_producer_digest="0" * 64,
        )
