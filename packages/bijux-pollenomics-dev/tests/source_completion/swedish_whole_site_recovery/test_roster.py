"""Source-site losses keep native datasets and identities separate."""

from copy import deepcopy

import pytest

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.roster import (
    whole_site_roster,
)


def _sample(
    sample: int, site: int, unit: int, dataset: int, status: str
) -> dict[str, str]:
    return {
        "sample_id": f"neotoma:sample:{sample}",
        "site_id": f"neotoma:site:{site}",
        "collection_unit_id": f"neotoma:collection-unit:{unit}",
        "dataset_id": f"neotoma:dataset:{dataset}",
        "country_code": "SE",
        "retained_screen_status": status,
    }


def test_whole_site_excludes_partial_loss_and_keeps_distinct_units() -> None:
    samples = [
        _sample(1, 1, 1, 1, "refused"),
        _sample(2, 1, 2, 2, "refused"),
        _sample(3, 2, 3, 3, "refused"),
        _sample(4, 2, 3, 3, "necessary_candidate"),
        {**_sample(5, 3, 4, 4, "refused"), "country_code": "unassigned"},
    ]
    result = whole_site_roster(samples)
    assert [row["sample_id"] for row in result.samples] == [
        "neotoma:sample:1",
        "neotoma:sample:2",
    ]
    assert [row["sample_id"] for row in result.partial_loss_samples] == [
        "neotoma:sample:3"
    ]
    assert [row["sample_id"] for row in result.candidate_samples] == [
        "neotoma:sample:4"
    ]
    assert (result.sites_before, result.samples_before) == (2, 4)
    assert (
        result.sites_with_screen_candidates,
        result.samples_with_screen_candidates,
    ) == (
        1,
        1,
    )


def test_repeated_sample_or_swapped_dataset_owner_refuses() -> None:
    source = [_sample(1, 1, 1, 1, "refused"), _sample(2, 1, 2, 2, "refused")]
    with pytest.raises(ValueError, match="repeated"):
        whole_site_roster([source[0], deepcopy(source[0])])
    source[1]["dataset_id"] = source[0]["dataset_id"]
    with pytest.raises(ValueError, match="another source unit"):
        whole_site_roster(source)


def test_unavailable_status_and_noncanonical_identity_refuse() -> None:
    with pytest.raises(ValueError, match="status"):
        whole_site_roster([_sample(1, 1, 1, 1, "unknown")])
    bad = _sample(1, 1, 1, 1, "refused")
    bad["sample_id"] = "neotoma:sample:01"
    with pytest.raises(ValueError, match="canonical"):
        whole_site_roster([bad])
