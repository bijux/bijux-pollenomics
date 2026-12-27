"""Reconcile fresh classification provenance against a historical publication."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

from bijux_pollenomics_dev.landscape_history.landclim import classification


def assert_current_classification_receipt(
    generated: Path,
    retained: Path,
    repository: Path,
    *,
    owner_fields: tuple[str, ...] = ("represented_owner_sha256",),
) -> None:
    """Permit only the independently bound current classification digest to differ."""
    relative = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/classification.py"
    source = repository / relative
    assert Path(classification.__file__).resolve() == source.resolve()
    current = hashlib.sha256(source.read_bytes()).hexdigest()
    inventory = json.loads(
        (
            repository
            / "reports/science/swedish-landscape-results/precision-inventory.json"
        ).read_bytes()
    )
    assert current == inventory["source_sha256"][relative]
    historical = json.loads(retained.read_bytes())
    assert owner_fields and len(owner_fields) == len(set(owner_fields))
    assert set(owner_fields).issubset(
        {"direct_owner_sha256", "represented_owner_sha256", "history_owner_sha256"}
    )
    expected = deepcopy(historical)
    for field in owner_fields:
        assert historical[field]["classification"] == (
            "bd45b52598a94ff11a6dd12f7d25dbde7347a575a1a6d46bf6ca867e378f4dd7"
        )
        expected[field]["classification"] = current
    actual = json.dumps(
        json.loads(generated.read_bytes()), sort_keys=True, allow_nan=False
    )
    assert actual == json.dumps(expected, sort_keys=True, allow_nan=False)
