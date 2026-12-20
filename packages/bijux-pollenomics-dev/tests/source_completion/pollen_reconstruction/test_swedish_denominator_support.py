"""Source-bound shared-panel thresholds and certificate refusals."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_denominator_support import (
    source,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_denominator_support.solver import (
    Addition,
    certify,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


def test_source_common_denominator_certificates() -> None:
    """Bind both lake rosters and every qualifying row to the real checker."""
    checker = os.environ.get("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER is not configured")
    result = source.inspect_source(ROOT, checker, selected_labels=("Corylus",))
    assert len(result["additional_labels"]) == 164
    assert len(result["rows"]) == 48
    assert (
        sum(row["disposition"] == "not_originally_qualified" for row in result["rows"])
        == 38
    )
    assert (
        sum(
            row["disposition"] == "universal_on_represented_panels"
            for row in result["rows"]
        )
        == 4
    )
    assert (
        sum(row["disposition"] == "counterexample_found" for row in result["rows"]) == 6
    )
    assert result["sample_rosters"] and result["runtime_sha256"]
    retained = next(
        row
        for row in result["rows"]
        if row["older_bin_index"] == 2
        and row["younger_bin_index"] == 1
        and row["taxon"] == "Alnus"
    )
    assert retained["selected_panel_deltas"] == {
        "BUS": str(Fraction(265, 1548 + 142) - Fraction(451, 2137 + 255)),
        "BOKE": str(Fraction(378, 1974 + 305) - Fraction(666, 3022 + 1423)),
    }
    for row in result["rows"]:
        if row["disposition"] == "counterexample_found":
            assert any(
                not item["passed"]
                and item["witness"] is not None
                and set(item["same_panel_site_deltas"]) == {"BUS", "BOKE"}
                for item in row["sites"].values()
            )


def test_small_subset_oracle_ties_and_one_endpoint_label() -> None:
    checker = os.environ.get("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER is not configured")
    labels = (
        Addition("one-sided", 0, 3),
        Addition("both", 2, 1),
        Addition("empty", 0, 0),
    )
    for limit in (Fraction(1, 100), Fraction(1, 10), Fraction(1, 5)):
        for prefix in range(4):
            additions = labels[:prefix]
            result = certify(
                first=10,
                second=10,
                old_count=2,
                new_count=3,
                threshold=limit,
                additions=additions,
                checker=checker,
            )
            selections = []
            for bits in product((False, True), repeat=len(additions)):
                first = 10 + sum(
                    item.first for item, use in zip(additions, bits, strict=True) if use
                )
                second = 10 + sum(
                    item.second
                    for item, use in zip(additions, bits, strict=True)
                    if use
                )
                selections.append((bits, Fraction(3, second) - Fraction(2, first)))
            assert result.passed == all(delta >= limit for _, delta in selections)
            if result.witness is not None:
                chosen = set(result.witness)
                first = 10 + sum(
                    item.first for item in additions if item.label in chosen
                )
                second = 10 + sum(
                    item.second for item in additions if item.label in chosen
                )
                assert (
                    result.endpoint == (first, second)
                    and Fraction(3, second) - Fraction(2, first) < limit
                )
    assert certify(
        first=10,
        second=10,
        old_count=2,
        new_count=3,
        threshold=Fraction(1, 10),
        additions=(),
        checker=checker,
    ).passed
    with pytest.raises(ValueError):
        certify(
            first=10,
            second=10,
            old_count=2,
            new_count=3,
            threshold=Fraction(1, 10),
            additions=(labels[0], labels[0]),
            checker=checker,
        )


def test_checker_refuses_forged_envelope_and_per_window_masks() -> None:
    checker = os.environ.get("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_DENOMINATOR_ENVELOPE_CHECKER is not configured")

    def run(request: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [checker],
            input=json.dumps(request),
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )

    start = {"first": 10, "second": 10}
    additions = [{"first": 3, "second": 0}, {"first": 0, "second": 3}]
    common = {
        "start": start,
        "additions": additions,
        "oldCount": 2,
        "newCount": 3,
        "thresholdNum": 1,
        "thresholdDen": 10,
    }
    witness = {**common, "mask": [True, False], "result": {"first": 13, "second": 13}}
    assert (
        run({"kind": "counterexample", "proof": None, "witness": witness}).returncode
        != 0
    )
    initial: list[int | None] = [None] * 11
    initial[10] = 10
    forged = {
        **common,
        "additions": [{"first": 0, "second": 3}],
        "envelopes": [initial, initial],
    }
    assert run({"kind": "all-pass", "proof": forged, "witness": None}).returncode != 0
    assert (
        run(
            {
                "kind": "all-pass",
                "proof": {**forged, "thresholdDen": True},
                "witness": None,
            }
        ).returncode
        != 0
    )


def test_changed_source_identity_is_refused(tmp_path: Path) -> None:
    for name in source.PINS:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(
            (ROOT / name).read_bytes() + (b" " if name.startswith("data/") else b"")
        )
    with pytest.raises(ValueError, match="source identity"):
        source.inspect_source(tmp_path, "unreachable")


def test_unknown_selected_label_refused() -> None:
    with pytest.raises(ValueError, match="distinct represented labels"):
        source.inspect_source(ROOT, "unreachable", selected_labels=("not-a-label",))


def test_selected_panel_zero_support_is_unavailable() -> None:
    assert source._panel_delta(0, 1, 0, 4) is None
    assert source._panel_delta(1, 0, 4, 0) is None
    assert source._panel_delta(1, 2, 4, 4) == "1/4"


def test_duplicate_and_changed_native_owners_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = source._snapshot

    def changed(root: Path) -> tuple[dict[str, bytes], dict[str, object]]:
        raw, decoded = original(root)
        data = decoded[next(iter(source.PINS))]
        row = next(
            item
            for item in data["rows"]
            if item["site"].get("dataset", {}).get("datasetid") == 53995
        )
        samples = row["site"]["collectionunit"]["dataset"]["samples"]
        samples.append(deepcopy(samples[0]))
        return raw, decoded

    monkeypatch.setattr(source, "_snapshot", changed)
    with pytest.raises(ValueError):
        source.inspect_source(ROOT, "unreachable")


@pytest.mark.parametrize("changed", ["dataset", "chronology", "window"])
def test_numeric_aliases_do_not_identify_source_owners(
    monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    original = source._snapshot

    def altered(root: Path) -> tuple[dict[str, bytes], dict[str, object]]:
        raw, decoded = original(root)
        data = decoded[next(iter(source.PINS))]
        row = next(
            item
            for item in data["rows"]
            if item["site"].get("dataset", {}).get("datasetid") == 53995
        )
        if changed == "dataset":
            row["site"]["dataset"]["datasetid"] = 53995.0
        elif changed == "chronology":
            row["site"]["collectionunit"]["dataset"]["samples"][0]["ages"][0][
                "chronologyid"
            ] = 38418.0
        else:
            report = decoded[
                "docs/report/countries/sweden/observed-pollen-trajectory/report.json"
            ]
            report["windows"][0]["bin_index"] = float(
                report["windows"][0]["bin_index"]
            )
        return raw, decoded

    monkeypatch.setattr(source, "_snapshot", altered)
    with pytest.raises(ValueError):
        source.inspect_source(ROOT, "unreachable")
