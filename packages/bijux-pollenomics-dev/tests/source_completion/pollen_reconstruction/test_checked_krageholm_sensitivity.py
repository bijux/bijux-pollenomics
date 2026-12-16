"""Check retained Krageholm owner windows and constructive relabel controls."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.essd_reproduction.nordic_coupled.regional_source_support import (
    PROTOCOL,
    SOURCE,
    project,
)
from bijux_pollenomics_dev.essd_reproduction.physical_forward.inputs import decode
import bijux_pollenomics_dev.source_completion.pollen_reconstruction.krageholm_denominator_sensitivity as sensitivity
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.krageholm_denominator_sensitivity import (
    PROFILE,
    assess,
    assess_with_response,
    comparison_table,
    requests,
    response_summary,
)
import bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_direction as direction
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ROOT = Path(__file__).resolve().parents[5]


def inputs() -> tuple[bytes, dict[str, Any], Path, Path]:
    panel = os.environ.get("BIJUX_LRA_KRAGEHOLM_PANEL_CHECKER")
    relabel = os.environ.get("BIJUX_LRA_TWO_TAXON_RELABEL_CHECKER")
    if not panel or not relabel:
        pytest.skip("The compiled formal checkers were not supplied")
    raw_path = Path(os.environ.get("BIJUX_KRAG_SOURCE", str(ROOT / SOURCE["path"])))
    return (
        raw_path.read_bytes(),
        json.loads((ROOT / PROTOCOL).read_bytes()),
        Path(panel),
        Path(relabel),
    )


def accepted(binary: Path, payload: dict[str, Any]) -> bool:
    result = subprocess.run(
        [str(binary)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    assert result.stdout.strip() in {"accepted", "rejected"}
    return result.returncode == 0 and result.stdout.strip() == "accepted"


def test_source_roster_and_displayed_count_direction() -> None:
    raw, protocol, panel, relabel = inputs()
    assert str(panel) == os.environ["BIJUX_LRA_KRAGEHOLM_PANEL_CHECKER"]
    result = assess(raw, protocol, panel_checker=panel, relabel_checker=relabel)
    roster = result["roster"]
    assert len(roster["owners"]) == 96 and roster["outside"] == 77
    assert roster["windows"][2]["ids"] == [233260, 233261, 233262]
    assert roster["windows"][2]["focal"] == 204
    assert roster["windows"][2]["other"] == 81
    assert roster["windows"][2]["total"] == 2976
    assert roster["windows"][3]["focal"] == 135
    assert roster["windows"][3]["other"] == 35
    assert roster["windows"][3]["total"] == 2097
    assert result["comparisons"][2]["panel_difference"] == "-253/3230"
    assert result["comparisons"][2]["full_difference"] == "241/57784"
    report = (
        ROOT
        / "reports/science/pollen-reconstruction/krageholm-regional-source-support/README.md"
    ).read_text()
    displayed = report.split("<!-- krageholm-denominator-sensitivity:begin -->\n", 1)[1]
    displayed = displayed.split("\n<!-- krageholm-denominator-sensitivity:end -->", 1)[
        0
    ]
    assert displayed == comparison_table(result)

    moved = deepcopy(roster)
    next(row for row in moved["owners"] if row["id"] == 233262)["age"] = 4200
    assert not accepted(panel, moved)
    missing = deepcopy(roster)
    next(row for row in missing["owners"] if row["id"] == 233262)["other"] = None
    assert not accepted(panel, missing)
    duplicate = deepcopy(roster)
    duplicate["owners"].append(deepcopy(duplicate["owners"][0]))
    assert not accepted(panel, duplicate)
    with pytest.raises(ValueError, match="source bytes"):
        assess(raw + b" ", protocol, panel_checker=panel, relabel_checker=relabel)


def test_relabel_witnesses_are_allocated_to_source_owners() -> None:
    raw, protocol, panel, relabel = inputs()
    assert str(relabel) == os.environ["BIJUX_LRA_TWO_TAXON_RELABEL_CHECKER"]
    result = assess(raw, protocol, panel_checker=panel, relabel_checker=relabel)
    assert [pair["checker"]["budget"] for pair in result["comparisons"]] == [
        37,
        41,
        14,
        15,
        3,
    ]
    owners = {row["id"]: row for row in result["roster"]["owners"]}
    for pair in result["comparisons"]:
        for side in ("younger", "older"):
            entries = pair[f"{side}_witness"]
            assert sum(abs(e["focal_change"]) for e in entries) == abs(
                pair["checker"][f"{side}Shift"]
            )
            assert (
                sum(e["focal_change"] for e in entries)
                == pair["checker"][f"{side}Shift"]
            )
            lower, upper = pair[f"{side}_window"]
            for entry in entries:
                owner = owners[entry["sample_id"]]
                assert lower <= owner["age"] < upper
                change = entry["focal_change"]
                assert owner["focal"] + change >= 0 and owner["other"] - change >= 0
        assert accepted(relabel, pair["checker"])
    control = deepcopy(result["comparisons"][-1]["checker"])
    control.update(budget=2, youngerShift=1, olderShift=-1)
    assert not accepted(relabel, control)


def test_incomplete_in_window_source_panel_is_not_silently_filled() -> None:
    raw, protocol, _, _ = inputs()
    source = decode(raw)
    site = next(
        row["site"]
        for row in source["rows"]
        if row["site"]["dataset"]["datasetid"] == 23013
    )
    sample = next(
        row
        for row in site["collectionunit"]["dataset"]["samples"]
        if row["sampleid"] == 233262
    )
    sample["datum"] = [
        row for row in sample["datum"] if row.get("variablename") != "Ulmus"
    ]
    account = project(source, protocol)
    with pytest.raises(ValueError, match="six-window support"):
        requests(account)


def test_working_response_ratio_box_matches_reveals_consumer() -> None:
    ratio_checker = Path(os.environ["BIJUX_LRA_TWO_TAXON_RATIO_CHECKER"])
    raw, protocol, panel, relabel = inputs()
    profile_bytes = (ROOT / PROFILE).read_bytes()
    checked = assess_with_response(
        raw,
        protocol,
        profile_bytes,
        panel_checker=panel,
        relabel_checker=relabel,
        ratio_checker=ratio_checker,
    )
    account, result = checked["account"], checked["response"]
    assert [row["checker"]["classification"] for row in result["comparisons"]] == [
        1,
        1,
        2,
        1,
        3,
    ]
    report = (
        ROOT
        / "reports/science/pollen-reconstruction/krageholm-regional-source-support/README.md"
    ).read_text()
    displayed = report.split("<!-- krageholm-response-sensitivity:begin -->\n", 1)[1]
    displayed = displayed.split("\n<!-- krageholm-response-sensitivity:end -->", 1)[0]
    assert displayed == response_summary(result)
    profile = json.loads(profile_bytes)
    ppe = [row["ppe"] for row in profile["parameters"]]
    deposition = result["deposition"]
    for pair, scenario in zip(
        account["comparisons"], result["comparisons"], strict=True
    ):
        counts = pair["checker"]
        younger = [counts["youngerFocal"], counts["youngerOther"]]
        older = [counts["olderFocal"], counts["olderOther"]]

        def diff(
            young_scale: float,
            old_scale: float,
            young_counts: list[int],
            old_counts: list[int],
        ) -> float:
            young = reveals_cover(
                young_counts,
                [ppe[0] * young_scale, ppe[1]],
                deposition,
                round_digits=None,
            )[0]
            old = reveals_cover(
                old_counts, [ppe[0] * old_scale, ppe[1]], deposition, round_digits=None
            )[0]
            return float(young - old)

        lower, upper = diff(1.1, 0.9, younger, older), diff(0.9, 1.1, younger, older)
        shared = diff(1.0, 1.0, younger, older)
        raw_difference = Fraction(pair["panel_difference"])
        assert (shared > 0) - (shared < 0) == (raw_difference > 0) - (
            raw_difference < 0
        )
        classification = scenario["checker"]["classification"]
        certified = scenario["represented_directions"]
        assert certified == {
            "lower": (lower > 0) - (lower < 0),
            "shared": (shared > 0) - (shared < 0),
            "upper": (upper > 0) - (upper < 0),
        }
        if classification == 1:
            assert 0 < lower <= shared <= upper
        elif classification == 2:
            assert lower <= shared <= upper < 0
        else:
            assert classification == 3 and lower < 0 < upper
        assert accepted(ratio_checker, scenario["checker"])
    wrong = deepcopy(result["comparisons"][-1]["checker"])
    assert Fraction(160 * 87, 225 * 65) == Fraction(928, 975)
    wrong["classification"] = 1
    assert not accepted(ratio_checker, wrong)
    boundary = {
        "youngerFocal": 11,
        "youngerOther": 9,
        "olderFocal": 1,
        "olderOther": 1,
        "baselineNumerator": 1,
        "baselineDenominator": 1,
        "classification": 0,
    }
    assert accepted(ratio_checker, boundary)
    boundary["classification"] = 3
    assert not accepted(ratio_checker, boundary)
    with pytest.raises(ValueError, match="profile differs"):
        assess_with_response(
            raw,
            protocol,
            profile_bytes + b" ",
            panel_checker=panel,
            relabel_checker=relabel,
            ratio_checker=ratio_checker,
        )


def test_working_profile_refuses_unresolved_represented_direction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, protocol, panel, relabel = inputs()
    ratio = Path(os.environ["BIJUX_LRA_TWO_TAXON_RATIO_CHECKER"])
    monkeypatch.setattr(direction, "reveals_cover", lambda *args, **kwargs: [0.5, 0.5])
    with pytest.raises(ValueError, match="does not retain"):
        assess_with_response(
            raw,
            protocol,
            (ROOT / PROFILE).read_bytes(),
            panel_checker=panel,
            relabel_checker=relabel,
            ratio_checker=ratio,
        )


def test_working_profile_refuses_checked_scenario_sign_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, protocol, panel, relabel = inputs()
    ratio = Path(os.environ["BIJUX_LRA_TWO_TAXON_RATIO_CHECKER"])
    monkeypatch.setattr(
        sensitivity, "compare_reveals_direction", lambda *args, **kwargs: -1
    )
    with pytest.raises(ValueError, match="disagrees with the checked scenario"):
        assess_with_response(
            raw,
            protocol,
            (ROOT / PROFILE).read_bytes(),
            panel_checker=panel,
            relabel_checker=relabel,
            ratio_checker=ratio,
        )


def test_window_profiles_bind_the_inputs_consumed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw, protocol, panel, relabel = inputs()
    ratio = Path(os.environ["BIJUX_LRA_TWO_TAXON_RATIO_CHECKER"])
    observed = []
    original = direction.compare_reveals_direction

    def capture(*args: Any, **kwargs: Any) -> int:
        observed.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(sensitivity, "compare_reveals_direction", capture)
    result = assess_with_response(
        raw,
        protocol,
        (ROOT / PROFILE).read_bytes(),
        panel_checker=panel,
        relabel_checker=relabel,
        ratio_checker=ratio,
    )["response"]
    for pair_index, pair in enumerate(result["comparisons"]):
        for scenario_index, name in enumerate(("lower", "shared", "upper")):
            call = observed[pair_index * 3 + scenario_index]
            for offset, side in enumerate(("younger", "older")):
                receipt = pair["window_response_profiles"][name][side]
                content = receipt["content"]
                encoded = json.dumps(
                    content, sort_keys=True, separators=(",", ":"), allow_nan=False
                ).encode("utf-8")
                assert hashlib.sha256(encoded).hexdigest() == receipt["sha256"]
                assert content["window_bp"] == pair[f"{side}_window"]
                assert content["scenario"] == name
                assert content["role"] == side
                assert tuple(content["ppe_binary64"]) == call[2 + offset]
                assert tuple(content["deposition_binary64"]) == call[4 + offset]
                assert content["source_profile_sha256"] == sensitivity.PROFILE_SHA256
                assert content["kernel_inputs"]["wind_speed_m_s"] == 3
                exact = [
                    Fraction.from_float(p) * Fraction.from_float(k)
                    for p, k in zip(call[2 + offset], call[4 + offset], strict=True)
                ]
                assert content["exact_represented_ratio"] == str(exact[0] / exact[1])
                for field, replacement in (
                    ("window_bp", [1, 2]),
                    ("scenario", "altered"),
                    ("role", "altered"),
                    ("ppe_binary64", [1.0, 1.0]),
                    ("deposition_binary64", [1.0, 1.0]),
                    ("source_profile_sha256", "0" * 64),
                ):
                    changed = deepcopy(content)
                    changed[field] = replacement
                    other = json.dumps(
                        changed, sort_keys=True, separators=(",", ":"), allow_nan=False
                    ).encode("utf-8")
                    assert hashlib.sha256(other).hexdigest() != receipt["sha256"]
    assert len(observed) == 15


def test_rounded_product_and_represented_factor_ratios_are_distinct() -> None:
    ppe = (0.1, 0.2)
    kernels = (0.3, 0.7)
    receipt = sensitivity._window_response_profile(
        {
            "axis": ["Betula", "Ulmus"],
            "parameters": [{"fallspeed_m_s": 0.024}, {"fallspeed_m_s": 0.032}],
        },
        [1, 2],
        "shared",
        "younger",
        1.0,
        ppe,
        kernels,
        {
            "receptor": "lake",
            "diameter_m": 1674,
            "method": "gpm neutral",
            "cutoff_m": 100000,
            "wind_speed_m_s": 3,
        },
    )["content"]
    rounded = receipt["rounded_effective_binary64"]
    rounded_ratio = Fraction.from_float(rounded[0]) / Fraction.from_float(rounded[1])
    represented_ratio = Fraction(receipt["exact_represented_ratio"])
    assert rounded_ratio != represented_ratio
    assert represented_ratio == (
        Fraction.from_float(ppe[0])
        * Fraction.from_float(kernels[0])
        / (Fraction.from_float(ppe[1]) * Fraction.from_float(kernels[1]))
    )
