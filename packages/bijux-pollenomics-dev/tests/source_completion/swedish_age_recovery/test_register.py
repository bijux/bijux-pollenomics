"""The broader register and assigned Swedish screen remain separate frames."""

from hashlib import sha256
import json

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery import register
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.review import (
    ChronologyRecoveryReview,
)
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.source import (
    CapturedRecoveryReview,
)


def sample(identity, country):
    return {
        "entity_kind": "sample",
        "sample_id": identity,
        "site_id": "site",
        "collection_unit_id": "unit",
        "dataset_id": "dataset",
        "country_code": country,
        "screen_status": "refused",
        "lra_admission_status": "refused",
        "reason_codes": ["no_sample_owned_comparable_typed_age"],
        "owned_comparable_age_claim_ids": [],
    }


def test_register_binding_reconciles_screen_and_discloses_other_members(
    tmp_path, monkeypatch
):
    assigned = sample("s", "SE")
    site = {"entity_kind": "site", "site_id": "site", "source_name": "Source site"}
    captured = CapturedRecoveryReview(
        ChronologyRecoveryReview((), (), {}),
        (),
        (assigned,),
        {"site": "Source site"},
        (),
        (),
        (),
        "snapshot",
        "raw",
        "relational",
        "screen",
        "legacy_unverified",
        0,
        None,
    )
    provenance = {
        "source_snapshot": "snapshot",
        "relational_manifest_sha256": "relational",
        "screen_sha256": "screen",
        "owner_evidence_status": "legacy_unverified",
        "unresolved_inventory_occurrences": 0,
    }

    class Schema:
        metadata = {b"bijux.source_register": json.dumps(provenance).encode()}

    class Table:
        schema = Schema()
        rows = [site, assigned, sample("u", "UNASSIGNED")]

        def to_pylist(self):
            return self.rows

    table = Table()
    monkeypatch.setattr(register.pq, "read_table", lambda *_: table)
    monkeypatch.setattr(register, "coverage", lambda _: None)
    path = tmp_path / "register.parquet"
    path.write_bytes(b"register")
    digest = sha256(b"register").hexdigest()
    result = register.bind_register(captured, path, digest)
    assert (
        result.total_registered_samples,
        result.assigned_swedish_samples,
        result.other_registered_samples,
    ) == (2, 1, 1)
    with pytest.raises(ValueError, match="expected identity"):
        register.bind_register(captured, path, "0" * 64)
    table.rows = [{**site, "source_name": "Wrong"}, assigned]
    with pytest.raises(ValueError, match="site name differs"):
        register.bind_register(captured, path, digest)
    table.rows = [site, {**assigned, "dataset_id": "foreign"}]
    with pytest.raises(ValueError, match="screen or owner"):
        register.bind_register(captured, path, digest)
    table.rows = [site, sample("other", "SE")]
    with pytest.raises(ValueError, match="rosters differ"):
        register.bind_register(captured, path, digest)
    table.rows = [site, assigned, assigned]
    with pytest.raises(ValueError, match="rosters differ"):
        register.bind_register(captured, path, digest)
    table.rows = [site, assigned]
    provenance["screen_sha256"] = "different"
    Schema.metadata = {b"bijux.source_register": json.dumps(provenance).encode()}
    with pytest.raises(ValueError, match="provenance differs"):
        register.bind_register(captured, path, digest)
