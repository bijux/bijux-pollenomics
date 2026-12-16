"""Exercise captured cover closure and the checked forward comparison."""

from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.captured_cover import (
    CoverEvidence,
    compare_capture,
)

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
PROTOCOL = (
    ROOT / "reports/science/pollen-reconstruction/spatial-field-forward/protocol.json"
).read_bytes()
PROTOCOL_HASH = "39d3bc46bfa42f06e157e4c8fe25a39299db290b49e1485093e3c398c99c620c"


def _packet() -> dict[str, Any]:
    cores = ("BOKE", "BUS", "SOLSOE83")
    protocol = json.loads(PROTOCOL)
    owners = {row["id"]: row for row in protocol["cores"]}
    geometry = []
    contexts = []

    def source(core: str, window: list[int], index: int) -> dict[str, Any]:
        owner = owners[core]
        return {
            "core": core,
            "window": window,
            "sample_ids": owner["expected_window_sample_ids"][index],
            **{k: owner[k] for k in ("site_id", "dataset_id", "collection_unit_id")},
        }

    for core in cores:
        anchors = [a for a in cores if a != core]
        geometry.append(
            {
                "core": core,
                "anchor_order": anchors,
                "taxa": [
                    {"taxon": "Betula", "primary": {"anchor_factors": [3.0, 1.0]}},
                    {"taxon": "Ulmus", "primary": {"anchor_factors": [1.0, 2.0]}},
                ],
            }
        )
        for i in range(6):
            lo, hi = 2700 + 500 * i, 3200 + 500 * i
            contexts.append(
                {
                    "context_id": f"{core}:{lo}:{hi}",
                    "target": source(core, [lo, hi], i),
                    "geometry_core": core,
                    "training": [
                        {**source(anchors[0], [lo, hi], i), "cover": [0.25, 0.75]},
                        {**source(anchors[1], [lo, hi], i), "cover": [0.75, 0.25]},
                    ],
                    "families": {
                        "spatial_cover_idw_forward": {
                            "status": "predicted",
                            "pollen_fraction": [0.5, 0.5],
                        }
                    },
                }
            )
    return {
        "schema_version": "spatial-field-forward-predictions.v1",
        "axis": ["Betula", "Ulmus"],
        "ppe": [2.0, 1.0],
        "geometry": geometry,
        "contexts": contexts,
    }


def _run(value: dict[str, Any], binary: Path) -> tuple[CoverEvidence, ...]:
    raw = json.dumps(value).encode()
    return compare_capture(
        raw, sha256(raw).hexdigest(), PROTOCOL, PROTOCOL_HASH, binary
    )


def test_checked_captured_cover_and_refusals() -> None:
    name = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if name is None:
        pytest.skip("governed closed-cover checker was not selected")
    binary = Path(name)
    packet = _packet()
    rows = _run(packet, binary)
    assert len(rows) == 18
    assert rows[0].anchor_closure_residuals == (Fraction(0), Fraction(0))
    assert rows[0].saved_pollen_residuals[0] > 0
    assert rows[0].normalization_effect == 0
    raw = json.dumps(packet).encode()
    with pytest.raises(ValueError, match="digest"):
        compare_capture(
            raw + b" ", sha256(raw).hexdigest(), PROTOCOL, PROTOCOL_HASH, binary
        )
    with pytest.raises(ValueError, match="Protocol digest"):
        compare_capture(
            raw, sha256(raw).hexdigest(), PROTOCOL + b" ", PROTOCOL_HASH, binary
        )
    packet["contexts"][0]["training"][0]["cover"] = [0.25, 0.7500000000000001]
    changed = _run(packet, binary)
    assert changed[0].anchor_closure_residuals[0] != 0
    assert changed[0].normalization_effect != 0
    packet["contexts"][0]["training"].reverse()
    with pytest.raises(ValueError, match="Anchor identity"):
        _run(packet, binary)
    packet = _packet()
    packet["contexts"][0]["training"][0]["sample_ids"] = []
    with pytest.raises(ValueError, match="Anchor source identity"):
        _run(packet, binary)
    packet = _packet()
    packet["contexts"][0]["target"]["site_id"] = -1
    with pytest.raises(ValueError, match="Target source identity"):
        _run(packet, binary)
    packet = _packet()
    packet["contexts"].pop()
    with pytest.raises(ValueError, match="incomplete"):
        _run(packet, binary)
    packet = _packet()
    packet["geometry"][0]["taxa"].reverse()
    with pytest.raises(ValueError, match="taxon axis"):
        _run(packet, binary)
    packet = _packet()
    packet["contexts"][0]["families"]["spatial_cover_idw_forward"]["pollen_fraction"][
        0
    ] = 0.9
    assert (
        _run(packet, binary)[0].saved_pollen_residuals != rows[0].saved_pollen_residuals
    )


def test_fixed_site_cover_consistency_uses_declared_inputs() -> None:
    name = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if name is None:
        pytest.skip("governed closed-cover checker was not selected")
    binary = Path(name)
    packet = _packet()
    covers = {"BOKE": [0.2, 0.8], "BUS": [0.3, 0.7], "SOLSOE83": [0.4, 0.6]}
    for context in packet["contexts"]:
        for anchor in context["training"]:
            anchor["counts"] = [10, 20]
            anchor["homogeneous_factors"] = [1.0, 2.0]
            anchor["cover"] = covers[anchor["core"]][:]

    def check(value: dict[str, Any], fixed: bool = True) -> tuple[CoverEvidence, ...]:
        raw = json.dumps(value).encode()
        return compare_capture(
            raw,
            sha256(raw).hexdigest(),
            PROTOCOL,
            PROTOCOL_HASH,
            binary,
            fixed_site_cover_inputs=fixed,
        )

    assert len(check(packet)) == 18
    changed = json.loads(json.dumps(packet))
    changed["contexts"][0]["training"][0]["cover"] = [0.8, 0.2]
    with pytest.raises(ValueError, match="Repeated fixed-site cover"):
        check(changed)
    # A different count or factor means the declared model input differs.
    changed["contexts"][0]["training"][0]["counts"] = [11, 20]
    assert len(check(changed)) == 18
    changed["contexts"][0]["training"][0]["counts"] = [10, 20]
    changed["contexts"][0]["training"][0]["homogeneous_factors"] = [1.0, 3.0]
    assert len(check(changed)) == 18
    # A producer with fold-specific fits does not declare this fixed-site contract.
    changed["contexts"][0]["training"][0]["homogeneous_factors"] = [1.0, 2.0]
    assert len(check(changed, fixed=False)) == 18
    missing = json.loads(json.dumps(packet))
    del missing["contexts"][0]["training"][0]["counts"]
    with pytest.raises(ValueError, match="fixed-site inputs"):
        check(missing)


def test_fixed_site_formal_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bind represented repeated inputs and preserve the caller's model premise."""
    from copy import deepcopy
    import subprocess

    name = os.environ.get("BIJUX_LRA_FIXED_COVER_IDENTITY_CHECKER")
    cover_name = os.environ.get("BIJUX_LRA_CLOSED_COVER_CHECKER")
    if name is None or cover_name is None:
        pytest.skip("Both fixed-cover and closed-cover checkers are required")
    binary = Path(name)
    packet = _packet()
    covers = {"BOKE": [0.2, 0.8], "BUS": [0.3, 0.7], "SOLSOE83": [0.4, 0.6]}
    for context in packet["contexts"]:
        for anchor in context["training"]:
            anchor["counts"] = [10, 20]
            anchor["homogeneous_factors"] = [1.0, 2.0]
            anchor["cover"] = covers[anchor["core"]][:]
    raw = json.dumps(packet).encode()
    ordinary = subprocess.run
    payloads: list[dict[str, Any]] = []

    def observe(args: Any, **kwargs: Any) -> Any:
        if args[0] == str(binary):
            payloads.append(json.loads(kwargs["input"]))
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", observe)
    rows = compare_capture(
        raw,
        sha256(raw).hexdigest(),
        PROTOCOL,
        PROTOCOL_HASH,
        Path(cover_name),
        fixed_site_cover_inputs=True,
        identity_checker=binary,
    )
    assert len(rows) == 18 and len(payloads) == 1
    request = payloads[0]
    entries = request["entries"]
    first, second = next(
        (i, j)
        for i in range(len(entries))
        for j in range(i + 1, len(entries))
        if entries[i]["key"] == entries[j]["key"]
    )

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = ordinary(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"fixed-cover-identity-accepted\n")
    changed = deepcopy(request)
    changed["entries"][second]["cover"][0]["numerator"] += 1
    assert run(changed) == (1, b"rejected\n")
    changed["entries"][second]["key"]["counts"][0] += 1
    assert run(changed) == (0, b"fixed-cover-identity-accepted\n")
    changed = deepcopy(request)
    changed["entries"][first]["key"]["factors"][0]["denominator"] = 0
    assert run(changed) == (1, b"rejected\n")
    changed = deepcopy(request)
    changed["entries"][first]["key"]["samples"].append(
        changed["entries"][first]["key"]["samples"][0]
    )
    assert run(changed) == (1, b"rejected\n")
    assert run({"entries": []}) == (1, b"rejected\n")
    assert run({"entries": request["entries"] * 4}) == (1, b"rejected\n")
    noncanonical = deepcopy(request)
    value = noncanonical["entries"][second]["cover"][0]
    value["numerator"] *= 2
    value["denominator"] *= 2
    assert run(noncanonical) == (1, b"rejected\n")
    changed_owner = deepcopy(request)
    changed_owner["entries"][second]["cover"][0]["numerator"] += 1
    changed_owner["entries"][second]["key"]["dataset"] += 1000000
    assert run(changed_owner) == (0, b"fixed-cover-identity-accepted\n")

    def legacy_response(args: Any, **kwargs: Any) -> Any:
        if args[0] == str(binary):
            return subprocess.CompletedProcess(args, 0, b"accepted\n", b"")
        return ordinary(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", legacy_response)
    with pytest.raises(ValueError, match="identity checker refused"):
        compare_capture(
            raw,
            sha256(raw).hexdigest(),
            PROTOCOL,
            PROTOCOL_HASH,
            Path(cover_name),
            fixed_site_cover_inputs=True,
            identity_checker=binary,
        )
    with pytest.raises(ValueError, match="requires.*fixed-site"):
        compare_capture(
            raw,
            sha256(raw).hexdigest(),
            PROTOCOL,
            PROTOCOL_HASH,
            Path(cover_name),
            identity_checker=binary,
        )
