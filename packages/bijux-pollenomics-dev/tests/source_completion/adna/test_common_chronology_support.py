"""Exercise the common-support checker on maintained represented localities."""

from dataclasses import replace
import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.locality import locality_sample_intervals
from bijux_pollenomics.analysis.propagation.candidates.common_support import (
    common_chronology_support,
)
from bijux_pollenomics.reporting.adna.atlas_evidence_rows.localities import (
    load_tracked_animal_mappable_localities,
)
from bijux_pollenomics_dev.source_completion.adna import (
    common_chronology_support as bridge,
)


def test_checked_maintained_common_support(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bind actual atlas-owned intervals and identities to the real checker."""
    selected = os.environ.get("BIJUX_LRA_SEAD_COMMON_SUPPORT_CHECKER")
    if not selected:
        pytest.skip("Compiled SEAD common-support checker was not selected")
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    rows = load_tracked_animal_mappable_localities(root / "data")
    chosen = []
    species = set()
    for row in rows:
        if row.species_latin_name not in species and locality_sample_intervals(row):
            chosen.append(row)
            species.add(row.species_latin_name)
        if len(chosen) == 3:
            break
    assert len(chosen) == 3
    expected = common_chronology_support(chosen)
    native_owners = {
        (
            row.species_latin_name,
            row.source_family,
            row.sample_namespace,
            sample_id,
            row.identity.namespace,
            row.identity.stable_token,
            int(interval.younger_bp),
            int(interval.older_bp),
        )
        for row in chosen
        for sample_id, interval in locality_sample_intervals(row)
    }
    assert {
        (
            support.species,
            support.source_family,
            support.sample_namespace,
            support.sample_id,
            support.locality_namespace,
            support.locality_token,
            support.younger_bp,
            support.older_bp,
        )
        for support in expected.supports
    } == native_owners
    result, checked = bridge.checked_common_chronology_support(
        chosen, expected_supports=expected.supports, checker=Path(selected)
    )
    assert checked == "complete" and result == expected
    assert result.common is not None
    assert (
        bridge.checked_common_chronology_support(
            list(reversed(chosen)),
            expected_supports=expected.supports,
            checker=Path(selected),
        )[0]
        == expected
    )
    changed = replace(
        chosen[0], sample_namespace=chosen[0].sample_namespace + "-changed"
    )
    with pytest.raises(ValueError, match="owners or intervals"):
        bridge.checked_common_chronology_support(
            [changed, *chosen[1:]],
            expected_supports=expected.supports,
            checker=Path(selected),
        )
    missing_row = replace(
        chosen[0], sample_count=0, sample_ids=(), sample_chronologies=()
    )
    incomplete = [missing_row, *chosen[1:]]
    missing_result = common_chronology_support(incomplete)
    assert (
        bridge.checked_common_chronology_support(
            incomplete,
            expected_supports=missing_result.supports,
            checker=Path(selected),
        )[1]
        == "partial"
    )
    no_pairs = [
        chosen[0],
        *(
            replace(row, sample_count=0, sample_ids=(), sample_chronologies=())
            for row in chosen[1:]
        ),
    ]
    no_pairs_result = common_chronology_support(no_pairs)
    assert (
        bridge.checked_common_chronology_support(
            no_pairs, expected_supports=no_pairs_result.supports, checker=Path("absent")
        )[1]
        == "no_comparisons"
    )
    first_id = locality_sample_intervals(chosen[0])[0][0]
    sample = next(s for s in chosen[0].sample_chronologies if s.sample_id == first_id)
    synthetic = []
    for index, row in enumerate(chosen):
        ids = (
            (f"synthetic-{index}-a", f"synthetic-{index}-b")
            if index == 0
            else (f"synthetic-{index}-a",)
        )
        synthetic.append(
            replace(
                row,
                sample_namespace=f"synthetic-{index}",
                sample_count=len(ids),
                sample_ids=ids,
                sample_chronologies=tuple(
                    replace(sample, sample_id=value) for value in ids
                ),
            )
        )
    duplicate_result = common_chronology_support(synthetic)
    assert duplicate_result.common is not None and len(duplicate_result.common) == 2
    assert (
        bridge.checked_common_chronology_support(
            list(reversed(synthetic)),
            expected_supports=duplicate_result.supports,
            checker=Path(selected),
        )[0]
        == duplicate_result
    )
    pairwise_only = []
    for index, (row, points) in enumerate(
        zip(chosen, ((100, 300), (100, 200), (200, 300)), strict=True)
    ):
        counter_ids = tuple(f"counterexample-{index}-{point}" for point in points)
        pairwise_only.append(
            replace(
                row,
                sample_namespace=f"counterexample-{index}",
                sample_count=2,
                sample_ids=counter_ids,
                sample_chronologies=tuple(
                    replace(
                        sample,
                        sample_id=sample_id,
                        chronology=replace(
                            sample.chronology, time_start_bp=point, time_end_bp=point
                        ),
                    )
                    for sample_id, point in zip(counter_ids, points, strict=True)
                ),
            )
        )
    counterexample = common_chronology_support(pairwise_only)
    assert counterexample.common == () and all(
        pair[2] for pair in counterexample.pairwise
    )
    assert (
        bridge.checked_common_chronology_support(
            pairwise_only,
            expected_supports=counterexample.supports,
            checker=Path(selected),
        )[0]
        == counterexample
    )
    forged = replace(expected, common=((0, 0),) if expected.common != ((0, 0),) else ())
    monkeypatch.setattr(bridge, "common_chronology_support", lambda _rows: forged)
    with pytest.raises(ValueError, match="checker refused"):
        bridge.checked_common_chronology_support(
            chosen, expected_supports=expected.supports, checker=Path(selected)
        )
