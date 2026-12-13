"""Country and panel filters must not hide conflicting source locations."""

from hashlib import sha256
from pathlib import Path
import runpy

import pytest

from bijux_pollenomics.adna import AdnaSampleQuery, load_species_samples
from bijux_pollenomics.adna.species.homo_sapiens import (
    build_homo_sapiens_runtime_manifest_for_version_dir,
)
from bijux_pollenomics.adna.species.homo_sapiens.map_snapshot import (
    capture_aadr_map_snapshot,
)

write_anno_file = runpy.run_path(
    str(Path(__file__).resolve().parents[4] / "support/aadr.py")
)["write_anno_file"]


def test_public_release_refuses_conflicting_locations_before_country_filter(
    tmp_path: Path,
) -> None:
    root = tmp_path / "v66"
    first, second = root / "ho/panel.anno", root / "1240k/panel.anno"
    sweden = "S1\tM1\tG1\tSite\tSweden\t59\t17.72361\tPaper\t2022\t\t500\tAG\tF"
    norway = "S1\tM1\tG1\tSite\tNorway\t59\t18.72361\tPaper\t2022\t\t500\tAG\tF"
    unrelated = "S2\tM2\tG2\tSite\tFinland\t60\t24\tPaper\t2022\t\t500\tAG\tF"
    for left, right in ((sweden, norway), (norway, sweden)):
        write_anno_file(first, [left, unrelated])
        write_anno_file(second, [right])
        manifest = build_homo_sapiens_runtime_manifest_for_version_dir(root)
        pins = {
            p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in (first, second)
        }
        snapshot = capture_aadr_map_snapshot(manifest, pins)
        for query in (
            None,
            AdnaSampleQuery(political_entity="Sweden"),
            AdnaSampleQuery(political_entity="Norway"),
            AdnaSampleQuery(political_entity="Sweden", dataset_names=("ho",)),
            AdnaSampleQuery(
                political_entity="Norway", time_start_bp=0, time_end_bp=1000
            ),
        ):
            # If the selected panel does not contain the ID, there is no selected conflict.
            if query is not None and query.dataset_names and left != sweden:
                continue
            with pytest.raises(ValueError, match="conflicting coordinates"):
                load_species_samples(manifest, query=query)
        with pytest.raises(ValueError, match="conflicting coordinates"):
            snapshot.load_country("Sweden")
        samples, counts = load_species_samples(
            manifest, query=AdnaSampleQuery(political_entity="Finland")
        )
        assert [sample.genetic_id for sample in samples] == ["S2"]
        assert counts == {"ho": 1}

    # Conflicts in the same country are also held by the cached-country path.
    write_anno_file(first, [sweden])
    write_anno_file(second, [sweden.replace("17.72361", "18.72361")])
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(root)
    with pytest.raises(ValueError, match="conflicting coordinates"):
        load_species_samples(manifest, query=AdnaSampleQuery(political_entity="Sweden"))

    # A conflict below binary64 resolution must not disappear.
    for original, narrowed in (
        ("17.72361", "17.72361000000000001"),
        ("17.72361000000000001", "17.72361"),
    ):
        write_anno_file(first, [sweden.replace("17.72361", original)])
        write_anno_file(second, [sweden.replace("17.72361", narrowed)])
        manifest = build_homo_sapiens_runtime_manifest_for_version_dir(root)
        with pytest.raises(ValueError, match="conflicting coordinates"):
            load_species_samples(
                manifest, query=AdnaSampleQuery(political_entity="Sweden")
            )

    # Numerically equal spellings remain admissible.
    write_anno_file(first, [sweden])
    write_anno_file(second, [sweden.replace("17.72361", "17.7236100")])
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(root)
    samples, counts = load_species_samples(
        manifest, query=AdnaSampleQuery(political_entity="Sweden")
    )
    assert len(samples) == 1 and counts == {"ho": 1, "1240k": 1}

    # Equal coordinates remain admissible and combine both dataset identities.
    write_anno_file(first, [sweden])
    write_anno_file(second, [sweden])
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(root)
    samples, counts = load_species_samples(
        manifest, query=AdnaSampleQuery(political_entity="Sweden")
    )
    assert len(samples) == 1
    assert set(samples[0].datasets) == {"ho", "1240k"}
    assert counts == {"ho": 1, "1240k": 1}


def test_direct_duplicate_merge_preserves_source_precision(human_sample) -> None:
    from dataclasses import replace

    from bijux_pollenomics.adna.species.homo_sapiens.chronology import (
        merge_duplicate_samples,
    )

    first = human_sample()
    precise = replace(
        first,
        coordinates=replace(first.coordinates, longitude_text="17.60000000000000001"),
    )
    for left, right in ((first, precise), (precise, first)):
        with pytest.raises(ValueError, match="conflicting coordinates"):
            merge_duplicate_samples(left, right)
    equivalent = replace(
        first, coordinates=replace(first.coordinates, longitude_text="17.6000")
    )
    assert merge_duplicate_samples(first, equivalent).longitude == first.longitude
    inconsistent = replace(
        first, coordinates=replace(first.coordinates, longitude_text="18")
    )
    with pytest.raises(ValueError, match="differs from numeric value"):
        merge_duplicate_samples(first, inconsistent)
