"""Verify the wider Bökesjön–Krageholm assessment on its native source window."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    common_panel,
    workflow,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.taxa.native import (
    audit_native_window,
)


def test_common_panel_preserves_native_rows_and_withholds_reconstruction(
    tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[6]
    output = workflow.run(root, tmp_path / "pilot", include_common_panel=True)
    source = json.loads((output / "native-taxa.json").read_bytes())
    report = json.loads((output / "result.json").read_bytes())
    review = report["common_panel_review"]
    taxa = [
        (25, "Artemisia"),
        (29, "Betula"),
        (74, "Cyperaceae"),
        (220, "Plantago lanceolata"),
        (302, "Tilia"),
        (310, "Ulmus"),
        (369, "Fraxinus"),
    ]
    assert [
        (row["native_taxon_id"], row["native_label"]) for row in review["taxa"]
    ] == taxa
    expected = {
        "BOKE": (
            [(552419, 429186), (552422, 429187), (552421, 429188)],
            [4, 570, 7, 9, 93, 105, 94],
            2553,
            1671,
        ),
        "KRAG": (
            [(233252, 187652), (233253, 187653), (233254, 187654), (233255, 187655)],
            [63, 506, 140, 106, 26, 36, 58],
            3973,
            3038,
        ),
    }
    for name, (owners, counts, total, outside) in expected.items():
        site = review["sites"][name]
        assert [
            (row["sample_id"], row["analysis_unit_id"]) for row in site["samples"]
        ] == owners
        assert site["counts"] == counts
        assert site["reported_pollen_nisp"] == total
        assert site["outside_panel_nisp"] == outside
        native = {
            (row["taxon_id"], row["native_label"]): row["cells"]
            for row in source[name]["taxon_axis"]
        }
        for index, row in enumerate(site["samples"]):
            assert row["counts"] == [native[key][index]["count"] for key in taxa]
            assert (
                sum(row["counts"]) + row["outside_panel_nisp"]
                == row["reported_pollen_nisp"]
            )
    context = review["regional_source"]
    assert context["status"] == "regional_donor_not_qualified"
    assert context["panel"] == ["Betula", "Ulmus"]
    assert context["declared_lake_diameter_m"] == 1674
    assert review["window_cal_bp_half_open"] == [2700, 3200]
    assert review["reconstruction_status"] == "withheld"
    assert report["scientific_admission"] is False
    assert report["engine_calls"] == 0
    assert not (output / "numerical").exists()


@pytest.mark.parametrize(
    "change",
    [
        "source_owner",
        "counts",
        "purpose",
        "geometry",
        "ppe",
        "period",
        "evidence",
        "count_type",
    ],
)
def test_common_panel_refuses_an_altered_regional_witness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    root = Path(__file__).resolve().parents[6]
    witness = common_panel.exploratory_request(root)
    original = Path.read_bytes
    reads = 0

    def altered(path: Path) -> bytes:
        nonlocal reads
        body = original(path)
        if path != witness.path:
            return body
        reads += 1
        if change == "geometry" and reads == 1:
            return body
        request = json.loads(body)
        sample = request["regional"]["samples"][0]
        if change == "source_owner":
            sample["native_source"]["sample_ids"][0] = 233251
        elif change == "counts":
            sample["counts"].reverse()
        elif change == "purpose":
            request["purpose"] = "evaluation"
        elif change == "geometry":
            request["regional"]["basin"]["diameter_m"] = -30
        elif change == "ppe":
            request["parameters"][0]["ppe"] *= 10
        elif change == "period":
            request["temporal_matching"]["rule"] = "changed"
        elif change == "evidence":
            request["evidence"] = []
        else:
            sample["counts"] = list(map(float, sample["counts"]))
        return json.dumps(request).encode()

    monkeypatch.setattr(Path, "read_bytes", altered)
    output = tmp_path / "altered"
    with pytest.raises(
        ValueError, match="Exploratory regional request identity differs"
    ):
        workflow.run(root, output, include_common_panel=True)
    assert not output.exists()
    assert reads == (2 if change == "geometry" else 1)


def test_common_panel_rejects_moving_reported_counts_between_owners(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]

    def swapped(document: dict[str, Any], **arguments: Any) -> dict[str, Any]:
        audit = audit_native_window(document, **arguments)
        if audit["dataset_id"] == 54001:
            birch = next(row for row in audit["taxon_axis"] if row["taxon_id"] == 29)
            left, right = birch["cells"][:2]
            assert left["count"] != right["count"]
            left["count"], right["count"] = right["count"], left["count"]
        return audit

    monkeypatch.setattr(workflow, "audit_native_window", swapped)
    output = tmp_path / "swapped"
    with pytest.raises(
        ValueError, match="Common-panel counts differ from the native sample"
    ):
        workflow.run(root, output, include_common_panel=True)
    assert not output.exists()
