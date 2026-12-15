"""Check retained Swedish fit identity and historical scale refusal."""

import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_scale as comparison,
)

ROOT = Path(__file__).resolve().parents[5]
DIRECT = comparison.FAMILY / "swedish-direct-pollen"
INTERVAL = comparison.FAMILY / "age-interval-sensitivity"


def test_all_retained_fits_have_the_historical_target_distance() -> None:
    result = comparison.compare(ROOT)
    assert len(result["folds"]) == 3
    assert sum(row["point_fit_count"] for row in result["folds"]) == 39
    assert sum(row["interval_fit_count"] for row in result["folds"]) == 12
    assert len(result["source_sha256"]) == 10
    first = next(x for x in result["folds"] if x["target_dataset_id"] == "19913")
    assert first["historical_scale_km"] == pytest.approx(932.7967733485327)
    assert first["training_pair_scale_km"] == pytest.approx(26.84265666404254)


@pytest.mark.parametrize(
    "mutation",
    [
        "target",
        "duplicate",
        "training",
        "training_site",
        "scale",
        "bin",
        "prediction_owner",
    ],
)
def test_changed_historical_record_is_refused(tmp_path: Path, mutation: str) -> None:
    for relative in (
        DIRECT / "config.json",
        *(
            DIRECT / f"prepared/dataset-{key}.json"
            for key in ("19913", "53995", "54001")
        ),
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    for family in (DIRECT, INTERVAL):
        for site in ("13338", "28869", "28872"):
            relative = family / f"predictions/site-{site}.json"
            target = tmp_path / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
    path = tmp_path / DIRECT / "predictions/site-13338.json"
    data = json.loads(path.read_text())
    fits = [r for r in data["fit_records"] if r["method"] == "clr_rbf_ridge"]
    if mutation == "target":
        data["target_dataset_id"] = "53995"
    elif mutation == "duplicate":
        fits[1]["bin_id"] = fits[0]["bin_id"]
    elif mutation == "training":
        fits[0]["training_dataset_ids"] = ["53995", "54001", "53995"]
    elif mutation == "training_site":
        fits[0]["training_site_ids"] = ["28869", "28869"]
    elif mutation == "scale":
        fits[0]["length_scale_km"] = 26.84265666404254
    elif mutation == "bin":
        fits[0]["bin_id"] = 10000
    else:
        prediction = next(
            r for r in data["predictions"] if r["candidate_id"] == "clr_rbf_ridge"
        )
        prediction["target_dataset_id"] = "53995"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        comparison.compare(tmp_path)
