"""Exercise core ownership, count semantics and the exact private peer reader."""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.archive import (
    ArchiveRow,
    ArchiveTable,
    assess_archive,
    parse_table,
)
from bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.contracts import (
    BROAD,
    PROFILES,
)
from bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.correspondence import (
    compare_counts,
    match_depths,
    relate,
)
from bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.native import (
    NativeProfile,
    NativeSample,
    native_cell,
)
from bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.products import (
    trace,
    verify,
)
from bijux_pollenomics_dev.source_completion.swedish_recent_ages.delivery import (
    publish_bundle,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.neotoma_public import (
    materialize_public_observations,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CEREAL_SOURCE_CROSSWALK,
)


def _sample(number: int, depth: str, values: dict[int, int]) -> NativeSample:
    return NativeSample(
        f"neotoma:sample:{number}",
        number + 100,
        Decimal(depth),
        "Synthetic analyst",
        {taxon: {"native_count": value} for taxon, value in values.items()},
        "original_sum_unresolved",
    )


def test_depth_links_absolute_boundary_and_refuses_ambiguous_pairs() -> None:
    """Use both half-increment directions without selecting a count match."""
    first, second = _sample(1, "2.5", {}), _sample(2, "8.5", {})
    assert match_depths(("0.03", "0.08"), (second, first)) == (first, second)
    with pytest.raises(ValueError, match="no unique native owner"):
        match_depths(("0.03", "0.10"), (first, _sample(3, "3.5", {})))
    with pytest.raises(ValueError, match="Unique and complete archive depth census"):
        match_depths(("0.03", "0.03"), (first, second))
    with pytest.raises(ValueError, match="not one to one"):
        match_depths(("0.02", "0.03"), (first, second))


def test_archive_owner_and_rights_refuse_crossed_core(tmp_path: Path) -> None:
    """The other core's dataset cannot pass on a comparable column layout."""
    mj, jr = PROFILES
    wrong = f"Event(s):\t{jr.handle} * retained metadata\nSource: {jr.doi}\nLicense:\tCC-BY-NC-3.0 https://creativecommons.org/licenses/by-nc/3.0/\n*/\n".encode()
    with pytest.raises(ValueError, match="reviewed core"):
        parse_table(mj, wrong)
    original, metadata = tmp_path / "table.tsv", tmp_path / "metadata.html"
    original.write_bytes(wrong)
    rights = f'<script type="application/ld+json">{{"@type":"Dataset","identifier":"https://doi.org/{jr.doi}"}}</script>'.encode()
    metadata.write_bytes(rights)
    fixture = replace(
        mj,
        archive_sha256=sha256(wrong).hexdigest(),
        metadata_sha256=sha256(rights).hexdigest(),
    )
    with pytest.raises(ValueError, match="private noncommercial declaration"):
        assess_archive(fixture, original, metadata, local_noncommercial=False)
    with pytest.raises(ValueError, match="publisher or noncommercial licence"):
        assess_archive(fixture, original, metadata, local_noncommercial=True)


def test_native_scope_refuses_other_datasets_before_access() -> None:
    """Prevent a caller from applying this purpose to a larger native roster."""
    with pytest.raises(ValueError, match="confined to the two Krageholm profiles"):
        materialize_public_observations(
            cast(NeotomaEvidence, None),
            (4162, 23013, 19913),
            policy_bytes=b"",
            capture_receipt_bytes=b"",
            trusted_capture_sha256="",
            public_responses={},
            purpose=CEREAL_SOURCE_CROSSWALK,
        )


def test_exact_count_requires_native_taxon_name_and_valid_ordinal() -> None:
    """An equal count cannot substitute a different native pollen variable."""
    observation: dict[str, Any] = {
        "sample_id": "neotoma:sample:123",
        "source_taxon_id": BROAD.taxon_id,
        "source_reported_name": BROAD.native_name,
        "source_use_status": "permitted",
        "source_element": "pollen",
        "source_element_type": "pollen",
        "source_unit": "NISP",
        "reader_count_status": "count_candidate",
        "exact_integer": "7",
        "variable_id": "native-variable",
        "observation_id": "neotoma:observation:123:abcdef:1",
        "native_source_locator": '{"part":"part-002.json","row":0,"sample":1,"datum":21}',
    }
    assert (
        native_cell(observation, BROAD, observation["sample_id"])[
            "native_datum_ordinal"
        ]
        == 21
    )
    for altered in (
        {"source_taxon_id": 417},
        {"source_unit": "NISP digitized"},
        {"source_reported_name": BROAD.native_name.lower()},
        {"source_reported_name": f" {BROAD.native_name} "},
    ):
        with pytest.raises(ValueError, match="variable, count unit or owner"):
            native_cell({**observation, **altered}, BROAD, observation["sample_id"])
    with pytest.raises(ValueError, match="locator or observation owner"):
        native_cell(
            {
                **observation,
                "native_source_locator": observation["native_source_locator"].replace(
                    '"datum":21', '"datum":-1'
                ),
            },
            BROAD,
            observation["sample_id"],
        )


def test_archive_zero_and_native_nonreport_are_distinct() -> None:
    """A number in the archive never creates an inferred native observation."""
    assert compare_counts("0", None) == (
        "archive_zero_native_unreported",
        "explicit_zero",
        0,
    )
    assert compare_counts("0", 0) == ("reported_zero_equal", "explicit_zero", 0)
    assert compare_counts("", None) == ("both_unreported", "blank", None)
    with pytest.raises(ValueError, match="native reported counts differ"):
        compare_counts("2", None)


def test_positive_child_challenges_inclusion_without_constructing_a_sum() -> None:
    """Keep ordinary grass, known counts and undecidable overlap separate."""
    owner = PROFILES[1]
    rye = next(channel for channel in owner.channels if channel.role == "secale_type")
    grass = next(
        channel for channel in owner.channels if channel.role == "ordinary_grass"
    )
    values = {BROAD.taxon_id: 3, rye.taxon_id: 7, grass.taxon_id: 50}
    archive = ArchiveTable(
        (
            ArchiveRow(
                1,
                "0.05",
                tuple(str(values.get(ch.taxon_id, 0)) for ch in owner.channels),
            ),
        ),
        "synthetic",
    )
    baseline = {
        ch.taxon_id: "Poaceae" if ch == grass else None for ch in owner.channels
    }
    rows, summary = relate(
        owner, archive, NativeProfile((_sample(9, "5", values),), {}), baseline
    )
    selected = trace(rows, owner.handle, 9, rye.taxon_id)
    assert selected["inclusive_broad_hypothesis"] == "exceeds_broad_on_same_count_basis"
    assert (
        selected["joint_cereal_count"] is None
        and selected["terrestrial_fraction"] is None
    )
    ordinary = trace(rows, owner.handle, 9, grass.taxon_id)
    assert ordinary["source_channel_role"] == "ordinary_grass"
    assert ordinary["literal_author_target"] == "Poaceae"
    assert ordinary["inclusive_broad_hypothesis"] == "not_applicable"
    assert summary["matched_samples"] == 1


def test_source_reader_rejects_resealed_equal_count_ordinal_and_owner_substitution(
    tmp_path: Path,
) -> None:
    """A rewritten digest cannot replace the reconstructed source-owned row."""
    repo = tmp_path.resolve()
    directory = repo / "artifacts"
    directory.mkdir()
    path = directory / "crosswalk"
    original = b"core,taxon,native_datum_ordinal,native_count\nKRAGJR,488,12,7\n"

    def peers(body: bytes) -> dict[str, bytes]:
        return {
            "cereal-crosswalk.csv": body,
            "taxon-flow.svg": b"<svg />",
            "manifest.json": json.dumps(
                {"csv_sha256": sha256(body).hexdigest()}
            ).encode(),
        }

    expected = peers(original)
    publish_bundle(repo, path, expected)
    verify(repo, path, expected)
    for wrong in (
        original.replace(b",12,7", b",13,7"),
        original.replace(b"KRAGJR,488", b"KRAGMJNY,427"),
    ):
        for name, body in peers(wrong).items():
            (path / name).write_bytes(body)
        with pytest.raises(ValueError, match="source replay"):
            verify(repo, path, expected)
