"""Check source-owned pollen witnesses and the pooled-only distinction."""

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.neotoma import (
    swedish_codetection as source,
)

ROOT = Path(__file__).resolve().parents[4]


def checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled co-detection checker was not selected")
    return Path(selected)


def test_missing_zero_and_distinct_sample_witnesses() -> None:
    result = source.classify_bin(((1, ((10, 1), (20, 0))), (2, ((20, 2),))))
    assert result["rows"] == [{"left": 10, "right": 20, "witnesses": []}]
    assert result["observations"][0]["reported_cells"] == [
        {"taxon_id": 10, "count": 1},
        {"taxon_id": 20, "count": 0},
    ]
    assert result["observations"][1]["reported_cells"] == [{"taxon_id": 20, "count": 2}]
    same = source.classify_bin(((1, ((10, 1), (20, 2))),))
    assert same["rows"][0]["witnesses"] == [1]
    assert source.classify_bin(((1, ((10, 0),)),))["rows"] == []
    with pytest.raises(ValueError, match="sample identities"):
        source.classify_bin(((1, ((10, 1),)), (1, ((20, 1),))))
    with pytest.raises(ValueError, match="taxon IDs"):
        source.classify_bin(((1, ((10, 1), (10, 2))),))
    with pytest.raises(ValueError, match="taxon IDs"):
        source.classify_bin(((1, ((10, True),)),))
    names: dict[int, str] = {}
    aliases: dict[str, int] = {}
    source._register_taxon(names, aliases, 10, "A")
    with pytest.raises(ValueError, match="Ambiguous"):
        source._register_taxon(names, aliases, 10, "B")
    with pytest.raises(ValueError, match="Ambiguous"):
        source._register_taxon(names, aliases, 20, "A")
    assert names == {10: "A"} and aliases == {"A": 10}


def test_checker_refuses_forged_witness_roster_and_sample() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    bin_ = source.classify_bin(((1, ((10, 1),)), (2, ((20, 1),))))
    request: dict[str, Any] = {
        "bins": [{k: bin_[k] for k in ("taxa", "samples", "rows")}]
    }

    def run(value: dict[str, Any]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )

    accepted = run(request)
    assert (accepted.returncode, accepted.stdout) == (0, b"codetection-accepted\n")
    for mutation in ("witness", "roster", "sample", "taxon"):
        changed = deepcopy(request)
        bin_value = changed["bins"][0]
        if mutation == "witness":
            bin_value["rows"][0]["witnesses"] = [1]
        elif mutation == "roster":
            bin_value["rows"] = []
        elif mutation == "sample":
            bin_value["samples"][1]["id"] = 1
        else:
            bin_value["taxa"].append(999)
        rejected = run(changed)
        assert rejected.returncode != 0 and rejected.stdout == b"rejected\n"


def test_retained_swedish_source_witnesses_and_bin_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = checker(os.environ.get("BIJUX_LRA_POLLEN_CODETECTION_CHECKER"))
    report = source.source_report(ROOT, binary)
    assert (
        report["sample_count"],
        report["bin_count"],
        len(report["taxon_names"]),
    ) == (228, 54, 221)
    assert (report["same_sample_pairs"], report["pooled_without_reported_witness"]) == (
        35352,
        7018,
    )
    boke = next(
        row
        for row in report["bins"]
        if row["dataset_id"] == "54001" and row["bin_id"] == 1
    )
    assert len(boke["samples"]) == 5
    assert (
        sum(
            row["disposition"] == "pooled-without-reported-witness"
            for row in boke["rows"]
        )
        == 884
    )
    pair = next(
        row for row in boke["rows"] if (row["left"], row["right"]) == (391, 3727)
    )
    assert pair["witnesses"] == []
    assert report["taxon_names"][391] == "Amaranthaceae"
    assert report["taxon_names"][3727] == "Acer campestre-type"
    from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
        _swedish_training,
    )

    original = _swedish_training

    def wrong_bin(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        profiles, hashes = original(path)
        bins = profiles["54001"]["bins"]
        sample = bins["1"]["sample_ids"].pop()
        bins["2"]["sample_ids"].append(sample)
        return profiles, hashes

    monkeypatch.setattr(source, "_swedish_training", wrong_bin)
    with pytest.raises(ValueError, match="bin identity"):
        source.source_report(ROOT, binary)
