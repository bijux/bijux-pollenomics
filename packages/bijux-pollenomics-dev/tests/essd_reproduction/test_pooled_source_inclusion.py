"""Bind hypothetical owner exclusion to the retained pooled consumer."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.essd_reproduction.common_cover.inclusion import compare

ROOT = Path(__file__).resolve().parents[4]
REPORT = ROOT / "reports/science/pollen-reconstruction/common-cover/report.json"
SHA = "d2564463269ff7be389c5e318d5884ece9c7a6f3b7432b1a90daabd0820dcf9f"


def test_retained_boke_bus_corrected_pool_and_hypothetical_exclusion() -> None:
    raw = REPORT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHA
    report = json.loads(raw)
    assert report["taxa"] == ["Betula", "Ulmus"]
    cores = report["cores"]
    assert [core["core"] for core in cores] == ["BOKE", "BUS"]
    assert len(report["groups"]) == 13
    for group in report["groups"]:
        assert group["status"] == "computed"
        assert [site["core"] for site in group["sites"]] == ["BOKE", "BUS"]
        masses = [
            [
                F(count) / F(response)
                for count, response in zip(
                    site["projected_counts"], core["response_PPE_times_K"], strict=True
                )
            ]
            for site, core in zip(group["sites"], cores, strict=True)
        ]
        result = compare(["BOKE", "BUS"], masses, "BOKE")
        assert [float(x) for x in result["inclusive"]] == pytest.approx(
            group["geometry_correct_then_pool"]["cover"], abs=1e-14
        )
        assert result["l1_distance"] <= result["l1_upper_bound"]
        target = masses[0]
        target_total = sum(target)
        if target_total:
            assert [
                a - b
                for a, b in zip(
                    result["inclusive"], result["without_owner"], strict=True
                )
            ] == [
                result["owner_mass_fraction"] * (x / target_total - y)
                for x, y in zip(target, result["without_owner"], strict=True)
            ]
    recent = report["groups"][0]
    masses = [
        [
            F(count) / F(response)
            for count, response in zip(
                site["projected_counts"], core["response_PPE_times_K"], strict=True
            )
        ]
        for site, core in zip(recent["sites"], cores, strict=True)
    ]
    result = compare(["BOKE", "BUS"], masses, "BOKE")
    assert float(result["owner_mass_fraction"]) == pytest.approx(0.8202757939339907)
    assert float(result["l1_distance"]) == pytest.approx(0.49181554281338624)


def test_zero_contribution_and_invalid_support() -> None:
    result = compare(["a", "b"], [[F(0), F(0)], [F(2), F(1)]], "a")
    assert result["owner_mass_fraction"] == result["l1_distance"] == 0
    disjoint = compare(["a", "b"], [[F(1), F(0)], [F(0), F(1)]], "a")
    assert disjoint["l1_distance"] == disjoint["l1_upper_bound"] == 1
    for owners, masses, removed in [
        (["a", "a"], [[F(1)], [F(1)]], "a"),
        (["", "b"], [[F(1)], [F(1)]], ""),
        ([" a", "b"], [[F(1)], [F(1)]], " a"),
        (["a", "b"], [[F(1)], [F(0)]], "a"),
        (["a", "b"], [[F(-1)], [F(2)]], "a"),
        (["a", "b"], [[F(1)], [F(1), F(1)]], "a"),
        (["a", "b"], [[F(1)], [F(1)]], "missing"),
        (["a", "b"], [[F(0)], [F(0)]], "a"),
    ]:
        with pytest.raises(ValueError):
            compare(owners, masses, removed)


def test_separate_krag_report_declares_a_single_regional_anchor() -> None:
    root = ROOT / "reports/science/pollen-reconstruction/krageholm-regional-coupled"
    protocol_raw = (root / "protocol.json").read_bytes()
    result_raw = (root / "result.json").read_bytes()
    assert (
        hashlib.sha256(protocol_raw).hexdigest()
        == "a43df56a533efda3f97acc7027aeb65bfb1540ed422941dabe271e3ffc9d498e"
    )
    assert (
        hashlib.sha256(result_raw).hexdigest()
        == "2c1434eb992512a4d80079fb3302056d52cadce805a1c7ebc4ade0ba886d724b"
    )
    protocol, result = json.loads(protocol_raw), json.loads(result_raw)
    assert (
        protocol["krag_identity"]["handle"] == result["regional_source"] == "KRAGMJNY"
    )
    assert result["target_places"] == ["BOKE", "BUS", "SOLSOE83"]
    assert "KRAG is always regional-only" in protocol["roles"]


def test_retained_krag_input_roles_when_private_receipts_selected() -> None:
    import os

    from bijux_pollenomics.analysis.lra_validation.experiments.configuration import (
        SourceExperimentSpec,
    )
    from bijux_pollenomics.analysis.lra_validation.splits import grouped_leave_one_out

    selected = os.environ.get("BIJUX_KRAG_COUPLED_INPUT_ROOT")
    if not selected:
        pytest.skip("retained local KRAG input receipts not selected")
    root = Path(selected)
    raw = (root / "inputs.json").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "724db11e2587442f5ff6c795049c0c46702320ed8d243ac23a0da1eec8b33828"
    )
    index = json.loads(raw)
    assert len(index["experiments"]) == 6
    for entry in index["experiments"]:
        payload = (root / entry["directory"] / entry["experiment"]["path"]).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == entry["experiment"]["sha256"]
        spec = SourceExperimentSpec(json.loads(payload))
        assert spec.regional_priority == (entry["regional_source_record_id"],)
        assert spec.target_record_ids == tuple(entry["target_record_ids"])
        assert spec.regional_priority[0] not in spec.target_record_ids
        folds = grouped_leave_one_out(
            [site.record for site in spec.sites],
            target_record_ids=spec.target_record_ids,
        )
        assert len(folds) == 3
        for fold in folds:
            assert spec.regional_priority[0] in fold.train_record_ids
            assert set(fold.test_record_ids).isdisjoint(spec.regional_priority)
