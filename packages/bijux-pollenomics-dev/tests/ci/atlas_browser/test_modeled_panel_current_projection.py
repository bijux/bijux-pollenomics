"""Ensure the current modeled profile preserves exact historical correspondence."""

from copy import deepcopy
from typing import Any

import pytest

from bijux_pollenomics.reporting.modeled_context.metric_families import (
    PANGAEA_METRIC_KEYS,
)
from bijux_pollenomics_dev.ci.atlas_browser.modeled_panel_candidate import (
    _validate_current_projection,
)

IDS = (
    "937075:1038:350-700-bp",
    "937075:1336:350-700-bp",
    "937075:1091:700-1200-bp",
    "937075:1344:5200-5700-bp",
    "937075:1295:6200-6700-bp",
)


def _fixture() -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]
]:
    raw = [
        {
            "properties": {
                "record_id": key,
                "reconstruction_values": dict.fromkeys(PANGAEA_METRIC_KEYS, 0),
                "standard_errors": dict.fromkeys(PANGAEA_METRIC_KEYS, 0),
            }
        }
        for key in IDS
    ]
    raw.append(
        {
            "properties": {
                "record_id": "ordinary",
                "reconstruction_values": {"OL": 12},
                "standard_errors": {"OL": 1},
            }
        }
    )
    retained = deepcopy(raw)
    current = deepcopy(raw)
    for feature in current[:5]:
        p = feature["properties"]
        p["reconstruction_values"] = dict.fromkeys(PANGAEA_METRIC_KEYS)
        p["standard_errors"] = dict.fromkeys(PANGAEA_METRIC_KEYS)
        p["publication_value_posture"] = "invalid_zero_mass_replaced_with_null"
    return raw, current, retained


def test_only_exact_five_dispositions_can_change() -> None:
    raw, current, retained = _fixture()
    assert _validate_current_projection(raw, current, retained) == list(IDS)
    changed = deepcopy(current)
    changed[-1]["properties"]["reconstruction_values"]["OL"] = 13
    with pytest.raises(ValueError, match="retained"):
        _validate_current_projection(raw, changed, retained)
    changed = deepcopy(current)
    del changed[0]["properties"]["reconstruction_values"]["OL"]
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(raw, changed, retained)
    changed = deepcopy(current)
    changed[1]["properties"]["standard_errors"]["unrecognized"] = None
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(raw, changed, retained)
    changed = deepcopy(current)
    changed[0]["properties"]["standard_errors"] = []
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(raw, changed, retained)
    changed = deepcopy(current)
    changed[0]["properties"]["standard_errors"]["OL"] = 0
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(raw, changed, retained)
    forged_raw = deepcopy(raw)
    forged_retained = deepcopy(retained)
    forged_raw[0]["properties"]["reconstruction_values"]["OL"] = 3
    forged_retained[0]["properties"]["reconstruction_values"]["OL"] = 3
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(forged_raw, current, forged_retained)
    changed = deepcopy(current)
    del changed[0]["properties"]["publication_value_posture"]
    with pytest.raises(ValueError, match="zero-mass"):
        _validate_current_projection(raw, changed, retained)


def test_source_correspondence_binds_exact_candidate_and_prior_source() -> None:
    """Only the reviewed current bytes invert to the exact prior source."""
    import hashlib
    from pathlib import Path

    from bijux_pollenomics_dev.ci.atlas_browser import modeled_panel_candidate
    from bijux_pollenomics_dev.ci.report_rebuild.scientific_captures.source_roles import (
        atlas_runtime_transport as custody,
    )

    current = Path(modeled_panel_candidate.__file__).read_bytes()
    name = custody._CURRENT_PANEL_PROFILE_PATH
    restored = custody._without_current_panel_profile(name, current)
    assert restored is not None
    assert hashlib.sha256(restored).hexdigest() == custody._CURRENT_PANEL_BASE_SHA256
    assert custody._without_current_panel_profile(name, restored) == restored
    assert custody._without_current_panel_profile(name, current + b"\n") is None
    assert (
        custody._without_current_panel_profile("other", current + b"\n")
        == current + b"\n"
    )


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        ("source", "candidate and sensitivity source identities differ"),
        ("csv", "sensitivity identity differs"),
        ("projected", "current projected feature identity differs"),
    ],
)
def test_browser_identity_refuses_mismatched_inputs_before_launch(
    tmp_path: Any, damage: str, message: str
) -> None:
    """Identity drift fails before a browser or output directory is started."""
    import hashlib
    import json
    from pathlib import Path
    import shutil
    import subprocess

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required for the browser verifier")
    from bijux_pollenomics_dev.ci.atlas_browser import modeled_panel_candidate

    candidate = tmp_path / "candidate"
    sensitivity = tmp_path / "sensitivity"
    candidate.mkdir()
    sensitivity.mkdir()
    features = [{"properties": {"record_id": str(index)}} for index in range(1875)]
    payload = {"feature_indexes": list(range(1875)), "features": features}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()

    def sha(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    envelope = {
        "payload_encoding": "json",
        "payload_json": raw.decode(),
        "payload_sha256": sha(raw),
    }
    (candidate / "test.atlas-nodes.0.js").write_text(
        "globalThis.__BIJUX_ATLAS_RAW_CHUNKS__.push(" + json.dumps(envelope) + ");\n"
    )
    current_sha = sha(
        json.dumps(features, sort_keys=True, separators=(",", ":")).encode()
    )
    generation = {
        "schema_version": "atlas-modeled-panel-current-projection.v1",
        "inputs_sha256": {"source": "a" * 64},
        "current_projected_feature_sha256": "0" * 64
        if damage == "projected"
        else current_sha,
    }
    (candidate / "generation.json").write_text(json.dumps(generation))
    csv_bytes = b"header\n" + b"row\n" * 400
    (sensitivity / "panels.csv").write_bytes(csv_bytes)
    report = {
        "schema_version": "landclim-modeled-panels-zero-mass-excluded.v1",
        "csv_sha256": "0" * 64 if damage == "csv" else sha(csv_bytes),
        "inputs": [
            {"path": "source", "sha256": "b" * 64 if damage == "source" else "a" * 64}
        ],
    }
    (sensitivity / "report.json").write_text(json.dumps(report))
    script = Path(modeled_panel_candidate.__file__).with_name(
        "modeled-zero-mass-browser.mjs"
    )
    result = subprocess.run(
        [
            node,
            str(script),
            str(candidate),
            str(sensitivity),
            str(tmp_path / "output"),
            "unused",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0
    assert message in result.stderr
    assert not (tmp_path / "output").exists()


def test_source_index_refuses_duplicate_modeled_record_ids() -> None:
    """Duplicate normalized source identities cannot silently overwrite."""
    from bijux_pollenomics_dev.ci.atlas_browser.modeled_panel_candidate import (
        _index_modeled_source,
    )

    source = {
        "features": [
            {"properties": {"dataset_id": "937075", "record_id": "same"}},
            {"properties": {"dataset_id": "937075", "record_id": "same"}},
        ]
    }
    with pytest.raises(ValueError, match="duplicate"):
        _index_modeled_source(source)


def test_current_source_population_refuses_missing_and_extra_ids() -> None:
    """The source population must equal the retained modeled identities."""
    from bijux_pollenomics_dev.ci.atlas_browser.modeled_panel_candidate import (
        _require_current_source_population,
    )

    raw, _current, retained = _fixture()
    indexed = {feature["properties"]["record_id"]: feature for feature in raw}
    _require_current_source_population(indexed, retained)
    missing = dict(indexed)
    del missing[IDS[0]]
    with pytest.raises(ValueError, match="source population"):
        _require_current_source_population(missing, retained)
    extra = dict(indexed)
    extra["extra"] = {"properties": {"record_id": "extra"}}
    with pytest.raises(ValueError, match="source population"):
        _require_current_source_population(extra, retained)
