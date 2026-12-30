"""AADR annotation parsing behavior at the Homo sapiens boundary."""

from pathlib import Path

import pytest

from bijux_pollenomics.adna.domain.models import AdnaSampleRecord
from bijux_pollenomics.adna.species.homo_sapiens.chronology import (
    merge_duplicate_samples,
)
from bijux_pollenomics.adna.species.homo_sapiens.records import (
    iter_homo_sapiens_samples_from_anno,
    iter_homo_sapiens_samples_from_bytes,
)
from tests.support.aadr import AADR_HEADER, write_anno_file


def _parse(path: Path) -> list[AdnaSampleRecord]:
    return list(
        iter_homo_sapiens_samples_from_anno(
            path,
            dataset_name="ho",
            source_release="v-test",
            source_family="AADR",
            record_modality="metadata_only",
            review_strength="curated_release_metadata",
            provenance_quality="release_manifest_pinned",
        )
    )


def test_parser_retains_invalid_coordinates_without_a_point(
    tmp_path: Path,
) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [
            "\tM1\tG1\tA\tSweden\t59\t18\tP\t\t\t\tAG\tU\t",
            "S2\tM2\tG2\tB\tSweden\tbad\t18\tP\t\t\t\tAG\tU\t",
        ],
        header=AADR_HEADER + "\tDate standard deviation in BP",
    )

    [refused] = _parse(path)
    assert refused.genetic_id == "S2"
    assert refused.latitude is None and refused.longitude is None
    assert refused.latitude_text == "bad" and refused.longitude_text == "18"


def test_parser_keeps_zero_bp_and_normalizes_source_whitespace(tmp_path: Path) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [
            " S1 \t M1 \tG1\t Upp  sala \t Sweden \t0\t0\t Paper  A \t2022\t\t0\tAG\tF\t\tDirect: IntCal20",
        ],
        header=AADR_HEADER
        + "\tDate standard deviation in BP\tMethod for Determining Date",
    )

    [sample] = _parse(path)

    assert sample.genetic_id == "S1"
    assert sample.locality == "Upp sala"
    assert sample.publication == "Paper A"
    assert sample.latitude == 0.0
    assert sample.longitude == 0.0
    assert sample.time_start_bp == 0
    assert sample.time_end_bp == 0


def test_parser_refuses_negative_interval_but_preserves_source_dating_values(
    tmp_path: Path,
) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [
            "CGG_2_105338.SG\tM1\tG1\tAssistens Kirkegård\tDenmark\t55.69\t12.55\tPaper\t2022\thistorical\t146\tHO\tU\t89\tDirect: IntCal20"
        ],
        header=AADR_HEADER
        + "\tDate standard deviation in BP\tMethod for Determining Date",
    )

    [sample] = _parse(path)

    assert sample.time_start_bp is None
    assert sample.time_end_bp is None
    assert sample.time_mean_bp is None
    assert sample.date_mean_bp == "146"
    assert sample.date_stddev_bp == "89"
    assert sample.dating_basis == "bp_mean_and_stddev"
    semantics = sample.chronology.as_temporal_semantics(source_family="AADR")
    assert semantics["comparability_posture"] == "refused"
    assert semantics["refusal_reason_code"] == "negative_bp"


@pytest.mark.parametrize(
    "stddev",
    [
        "-30",
        "-0.4",
        "-1e-400",
        "1e-400",
        "bad",
        ",",
        "inf",
        "nan",
        "1e10000",
        "1_",
        "1__2",
        "1,2",
        "1,,2",
    ],
)
def test_invalid_source_deviation_cannot_become_a_point_date(
    tmp_path: Path, stddev: str
) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [f"S1\tM1\tG1\tA\tSweden\t59\t18\tP\t2022\t\t1000\tAG\tU\t{stddev}"],
        header=AADR_HEADER + "\tDate standard deviation in BP",
    )
    [sample] = _parse(path)
    assert (sample.time_start_bp, sample.time_end_bp, sample.time_mean_bp) == (
        None,
        None,
        None,
    )
    assert sample.date_stddev_bp == stddev
    assert sample.chronology.refusal_reason_code == "invalid_standard_deviation"
    assert sample.chronology.evidence_class == "unresolved"


@pytest.mark.parametrize(
    ("stddev", "expected"),
    [
        ("", (1000, 1000)),
        ("..", (1000, 1000)),
        ("0", (1000, 1000)),
        ("0.4", (1000, 1000)),
        ("0.50", (1000, 1000)),
        ("0.51", (998, 1002)),
        ("30", (940, 1060)),
    ],
)
def test_existing_missing_zero_and_positive_deviation_behaviour(
    tmp_path: Path, stddev: str, expected: tuple[int, int]
) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [
            f"S1\tM1\tG1\tA\tSweden\t59\t18\tP\t2022\t\t1000\tAG\tU\t{stddev}\tDirect: IntCal20"
        ],
        header=AADR_HEADER
        + "\tDate standard deviation in BP\tMethod for Determining Date",
    )
    [sample] = _parse(path)
    assert (sample.time_start_bp, sample.time_end_bp) == expected
    assert sample.date_stddev_bp == stddev
    assert sample.dating_basis == (
        "bp_window" if stddev in {"", ".."} else "bp_mean_and_stddev"
    )
    assert sample.chronology.precision_posture == (
        "sample_approximate_or_modeled"
        if stddev in {"", "..", "0.4", "0.50"}
        else "sample_precise_interval"
    )


@pytest.mark.parametrize(
    "mean",
    [
        "inf",
        "-inf",
        "1e309",
        "-1e309",
        "1e-400",
        "-1e-400",
        "1e308",
        "bad",
        "1_",
        "1__2",
        "1,2",
        "1,,2",
    ],
)
def test_unrepresentable_mean_is_held_without_aborting_rows(
    tmp_path: Path, mean: str
) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        [f"S1\tM1\tG1\tA\tSweden\t59\t18\tP\t2022\t\t{mean}\tAG\tU\t30"],
        header=AADR_HEADER + "\tDate standard deviation in BP",
    )
    [sample] = _parse(path)
    assert sample.time_start_bp is None and sample.time_end_bp is None
    assert sample.date_mean_bp == mean
    assert sample.chronology.refusal_reason_code == "invalid_mean_bp"


def test_fractional_negative_mean_cannot_round_into_present(tmp_path: Path) -> None:
    path = tmp_path / "ho" / "test.anno"
    write_anno_file(
        path,
        ["S1\tM1\tG1\tA\tSweden\t59\t18\tP\t2022\t\t-0.4\tAG\tU\t0"],
        header=AADR_HEADER + "\tDate standard deviation in BP",
    )
    [sample] = _parse(path)
    assert sample.time_start_bp is None
    assert sample.chronology.refusal_reason_code == "negative_bp"


@pytest.mark.parametrize("change", ["short", "extra", "valid"])
def test_file_and_byte_parsers_admit_only_complete_annotation_rows(
    tmp_path: Path,
    change: str,
) -> None:
    header = (
        "\ufeff"
        + AADR_HEADER
        + "\tMethod for Determining Date\tDate standard deviation in BP"
    )
    row = "S1\tM1\tG1\tA\tSweden\t59\t18\tP\t2022\t\t1000\tAG\tU\tDirect: IntCal20\t"
    if change == "short":
        row = row.removesuffix("\t")
    if change == "extra":
        row += "\textra"
    path = tmp_path / "test.anno"
    write_anno_file(path, [row], header=header)

    def from_bytes() -> list[AdnaSampleRecord]:
        return list(
            iter_homo_sapiens_samples_from_bytes(
                path.read_bytes(),
                dataset_name="ho",
                source_release="v-test",
                source_family="AADR",
                record_modality="metadata_only",
                review_strength="curated_release_metadata",
                provenance_quality="release_manifest_pinned",
            )
        )

    if change != "valid":
        with pytest.raises(ValueError, match=r"line 2 has (14|16) fields; expected 15"):
            _parse(path)
        with pytest.raises(ValueError, match=r"line 2 has (14|16) fields; expected 15"):
            from_bytes()
    else:
        [record] = _parse(path)
        assert [record] == from_bytes()
        assert record.genetic_id == "S1"
        assert record.date_stddev_bp == ""
        assert record.dating_basis == "bp_window"


@pytest.mark.parametrize(
    ("other_master", "other_locality", "expected"),
    [
        ("M2", "Uppsala", "conflicting master IDs"),
        ("M1", "Sigtuna", "conflicting localities"),
        ("M1", "Unspecified locality", "conflicting localities"),
    ],
)
def test_repeated_sample_refuses_conflicting_source_claims_in_both_orders(
    tmp_path: Path,
    other_master: str,
    other_locality: str,
    expected: str,
) -> None:
    path = tmp_path / "claims.anno"
    write_anno_file(
        path,
        [
            "S1\tM1\tG1\tUppsala\tSweden\t59\t18\tP\t\t\t\tAG\tU",
            f"S1\t{other_master}\tG1\t{other_locality}\tSweden\t59\t18\tP\t\t\t\tAG\tU",
        ],
    )
    first, second = _parse(path)
    for left, right in ((first, second), (second, first)):
        with pytest.raises(ValueError, match=expected):
            merge_duplicate_samples(left, right)


def test_repeated_sample_uses_the_asserted_locality_and_its_token(
    tmp_path: Path,
) -> None:
    path = tmp_path / "claims.anno"
    write_anno_file(
        path,
        [
            "S1\t\tG1\t\tSweden\t59\t18\tP\t\t\t\tAG\tU",
            "S1\tM1\tG1\tUppsala\tSweden\t59\t18\tP\t\t\t\tAG\tU",
        ],
    )
    missing, named = _parse(path)
    assert missing.locality == "Unspecified locality"
    assert missing.locality_identity.locality_text == ""
    for left, right in ((missing, named), (named, missing), (named, named)):
        merged = merge_duplicate_samples(left, right)
        assert merged.master_id == "M1"
        assert merged.locality == "Uppsala"
        assert merged.locality_identity == named.locality_identity
