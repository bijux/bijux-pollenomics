from __future__ import annotations

import os
from pathlib import Path

import pytest

from bijux_pollenomics.adna import AdnaSampleQuery, load_species_samples
from bijux_pollenomics.adna.species.homo_sapiens import (
    build_homo_sapiens_runtime_manifest_for_version_dir,
)
from tests.support.aadr import write_anno_file


@pytest.mark.parametrize("country_only", [True, False])
def test_same_size_and_mtime_change_invalidates_release_cache(
    tmp_path: Path, country_only: bool
) -> None:
    path = tmp_path / "v66" / "ho" / "fixture.anno"
    write_anno_file(
        path, ["G1\tM1\tX\tKanaljorden\tSweden\t58.5\t15.1\tPaper\t2020\t\t500\tAG\tM"]
    )
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(path.parent.parent)
    query = AdnaSampleQuery(political_entity="Sweden") if country_only else None
    before, _ = load_species_samples(manifest, query=query)
    stamp = path.stat()
    changed = path.read_bytes().replace(b"Kanaljorden", b"Xanaljorden")
    path.write_bytes(changed)
    os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert path.stat().st_size == stamp.st_size
    assert path.stat().st_mtime_ns == stamp.st_mtime_ns
    after, _ = load_species_samples(manifest, query=query)
    assert before[0].locality == "Kanaljorden"
    assert after[0].locality == "Xanaljorden"


def _manifest(tmp_path: Path, name: str = "v66"):
    path = tmp_path / name / "ho" / "fixture.anno"
    write_anno_file(
        path, ["G1\tM1\tX\tKanaljorden\tSweden\t58.5\t15.1\tPaper\t2020\t\t500\tAG\tM"]
    )
    return path, build_homo_sapiens_runtime_manifest_for_version_dir(path.parent.parent)


def test_parser_uses_captured_bytes_after_source_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna import homo_sapiens as runtime

    path, manifest = _manifest(tmp_path)
    parser = runtime.iter_homo_sapiens_samples_from_bytes

    def replace_then_parse(raw, **kwargs):
        path.write_bytes(path.read_bytes().replace(b"Kanaljorden", b"Xanaljorden"))
        return parser(raw, **kwargs)

    monkeypatch.setattr(
        runtime, "iter_homo_sapiens_samples_from_bytes", replace_then_parse
    )
    first, _ = load_species_samples(manifest)
    assert first[0].locality == "Kanaljorden"
    second, _ = load_species_samples(manifest)
    assert second[0].locality == "Xanaljorden"


def test_parser_failure_resets_context_and_does_not_poison_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna import homo_sapiens as runtime

    _, manifest = _manifest(tmp_path)
    parser = runtime.iter_homo_sapiens_samples_from_bytes

    def fail(*args, **kwargs):
        raise ValueError("parse failure")

    monkeypatch.setattr(runtime, "iter_homo_sapiens_samples_from_bytes", fail)
    with pytest.raises(ValueError, match="parse failure"):
        load_species_samples(manifest)
    assert runtime._CAPTURED_RELEASE.get() is None
    monkeypatch.setattr(runtime, "iter_homo_sapiens_samples_from_bytes", parser)
    assert load_species_samples(manifest)[0][0].locality == "Kanaljorden"


def test_nested_load_restores_outer_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna import homo_sapiens as runtime

    _, outer = _manifest(tmp_path, "outer")
    inner_path, inner = _manifest(tmp_path, "inner")
    inner_path.write_bytes(
        inner_path.read_bytes().replace(b"Kanaljorden", b"Xanaljorden")
    )
    parser = runtime.iter_homo_sapiens_samples_from_bytes
    entered = False

    def nested(raw, **kwargs):
        nonlocal entered
        if not entered:
            entered = True
            assert load_species_samples(inner)[0][0].locality == "Xanaljorden"
        return parser(raw, **kwargs)

    monkeypatch.setattr(runtime, "iter_homo_sapiens_samples_from_bytes", nested)
    assert load_species_samples(outer)[0][0].locality == "Kanaljorden"
    assert runtime._CAPTURED_RELEASE.get() is None


def test_concurrent_cache_misses_use_their_own_capture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from bijux_pollenomics.adna import homo_sapiens as runtime

    _, manifest = _manifest(tmp_path)
    parser = runtime.iter_homo_sapiens_samples_from_bytes
    barrier = Barrier(2, timeout=5)

    def synchronized(raw, **kwargs):
        barrier.wait()
        return parser(raw, **kwargs)

    monkeypatch.setattr(runtime, "iter_homo_sapiens_samples_from_bytes", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: load_species_samples(manifest)[0][0].locality, range(2))
        )
    assert results == ["Kanaljorden", "Kanaljorden"]


def test_lru_eviction_does_not_retain_captured_bodies(tmp_path: Path) -> None:
    from bijux_pollenomics.adna import homo_sapiens as runtime

    runtime._cached_release_samples.cache_clear()
    runtime._cached_country_records.cache_clear()
    for i in range(33):
        _, manifest = _manifest(tmp_path, f"v{i}")
        load_species_samples(manifest, query=AdnaSampleQuery(political_entity="Sweden"))
    assert runtime._cached_release_samples.cache_info().currsize == 32
    assert runtime._cached_country_records.cache_info().currsize == 32
    assert runtime._CAPTURED_RELEASE.get() is None


def test_country_cache_defers_other_country_chronology_conflicts(
    tmp_path: Path,
) -> None:
    path = tmp_path / "v66" / "ho" / "fixture.anno"
    header = "Genetic ID\tMaster ID\tGroup ID\tLocality\tPolitical Entity\tLat.\tLong.\tPublication abbreviation\tFull Date\tDate mean in BP\tDate standard deviation in BP\tData type\tMolecular Sex\tMethod for Determining Date"
    rows = [
        "G1\tM1\tG\tSwedish site\tSweden\t59\t18\tP\t900-1200 CE\t900\t87\tSG\tU\tContext: Archaeological",
        "G2\tM2\tG\tDanish site\tDenmark\t55\t9\tP\t900-1200 CE\t900\t87\tSG\tU\tContext: Archaeological",
        "G2\tM2\tG\tDanish site\tDenmark\t55\t9\tP\t900-1200 CE\t900\t87\tSG\tU\tDirect",
    ]
    write_anno_file(path, rows, header=header)
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(path.parent.parent)
    sweden = AdnaSampleQuery(political_entity="Sweden")
    qualified = AdnaSampleQuery(political_entity="Sweden", dataset_names=("ho",))
    assert load_species_samples(manifest, query=sweden) == load_species_samples(
        manifest, query=qualified
    )
    assert load_species_samples(manifest, query=sweden)[0][0].genetic_id == "G1"
    with pytest.raises(ValueError, match="different source date methods"):
        load_species_samples(
            manifest, query=AdnaSampleQuery(political_entity="Denmark")
        )
    with pytest.raises(ValueError, match="different source date methods"):
        load_species_samples(
            manifest,
            query=AdnaSampleQuery(political_entity="Denmark", dataset_names=("ho",)),
        )
    with pytest.raises(ValueError, match="different source date methods"):
        load_species_samples(manifest)
    assert load_species_samples(manifest, query=sweden) == load_species_samples(
        manifest, query=qualified
    )


def test_country_cache_merges_identical_duplicates_like_selected_release(
    tmp_path: Path,
) -> None:
    row = "G1\tM1\tG\tSwedish site\tSweden\t59\t18\tP\t2020\t\t900\tSG\tU"
    version = tmp_path / "v66"
    for dataset in ("ho", "1240k"):
        write_anno_file(version / dataset / "fixture.anno", [row])
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(version)
    cached = load_species_samples(
        manifest, query=AdnaSampleQuery(political_entity="Sweden")
    )
    selected = load_species_samples(
        manifest,
        query=AdnaSampleQuery(political_entity="Sweden", dataset_names=("ho", "1240k")),
    )
    assert cached == selected
    assert len(cached[0]) == 1
    assert cached[1] == {"ho": 1, "1240k": 1}


@pytest.mark.parametrize("dataset_filter", [(), ("ho",)])
def test_country_selection_keeps_release_wide_coordinate_conflicts(
    tmp_path: Path, dataset_filter: tuple[str, ...]
) -> None:
    version = tmp_path / "v66"
    rows = [
        "G1\tM1\tG\tSwedish site\tSweden\t59\t18\tP\t2020\t\t900\tSG\tU",
        "G1\tM1\tG\tDanish site\tDenmark\t55\t9\tP\t2020\t\t900\tSG\tU",
        "G2\tM2\tG\tNorwegian site\tNorway\t60\t10\tP\t2020\t\t900\tSG\tU",
    ]
    write_anno_file(version / "ho" / "fixture.anno", rows)
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(version)
    with pytest.raises(ValueError, match="conflicting coordinates"):
        load_species_samples(
            manifest,
            query=AdnaSampleQuery(
                political_entity="Sweden", dataset_names=dataset_filter
            ),
        )
    unaffected, _ = load_species_samples(
        manifest,
        query=AdnaSampleQuery(political_entity="Norway", dataset_names=dataset_filter),
    )
    assert [sample.genetic_id for sample in unaffected] == ["G2"]


@pytest.mark.parametrize("dataset_filter", [(), ("ho",)])
@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [("NaN", "18"), ("91", "18"), ("59", "-181"), ("bad", "18"), ("1e-999", "18")],
)
def test_country_selection_refuses_invalid_selected_coordinate(
    tmp_path: Path, dataset_filter: tuple[str, ...], latitude: str, longitude: str
) -> None:
    version = tmp_path / "v66"
    rows = [
        f"G1\tM1\tG\tSwedish site\tSweden\t{latitude}\t{longitude}\tP\t2020\t\t900\tSG\tU",
        "G2\tM2\tG\tNorwegian site\tNorway\t60\t10\tP\t2020\t\t900\tSG\tU",
    ]
    write_anno_file(version / "ho" / "fixture.anno", rows)
    manifest = build_homo_sapiens_runtime_manifest_for_version_dir(version)
    with pytest.raises(ValueError, match="conflicting coordinates"):
        load_species_samples(
            manifest,
            query=AdnaSampleQuery(
                political_entity="Sweden", dataset_names=dataset_filter
            ),
        )
    unaffected, _ = load_species_samples(
        manifest,
        query=AdnaSampleQuery(political_entity="Norway", dataset_names=dataset_filter),
    )
    assert [sample.genetic_id for sample in unaffected] == ["G2"]


def test_mutation_during_capture_refuses_input(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem import regular_inputs

    path, manifest = _manifest(tmp_path)
    actual_read = regular_inputs.os.read
    changed = False

    def mutate_on_read(fd: int, size: int) -> bytes:
        nonlocal changed
        result = actual_read(fd, size)
        if result and not changed:
            changed = True
            path.write_bytes(path.read_bytes().replace(b"Kanaljorden", b"Xanaljorden"))
        return result

    monkeypatch.setattr(regular_inputs.os, "read", mutate_on_read)
    with pytest.raises(ValueError, match="changed"):
        load_species_samples(manifest)


def test_hardlinked_annotation_remains_supported(tmp_path: Path) -> None:
    path, manifest = _manifest(tmp_path)
    os.link(path, tmp_path / "linked.anno")
    assert load_species_samples(manifest)[0][0].locality == "Kanaljorden"
