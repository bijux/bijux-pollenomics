"""Compare exact source values without inferring a joint chronology."""

from decimal import localcontext
from hashlib import sha256
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.source_contracts import (
    pangaea_epd_age_table as table_contract,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support import (
    sambosjon_published_ages as account,
)

TABLE = (
    b"Citation: https://doi.org/10.1594/PANGAEA.804596\n"
    b"Event\tID\tDepth sed [m]\tAge dated [ka BP]\tAge min [ka]\tAge max [ka]\n"
    b"SAMBOTOT\t573\t0.025\t0.96422\t0.81264\t1.12764\n"
    b"SAMBOTOT\t573\t0.075\t0.97725\t0.83928\t1.13028\n"
    b"OTHER\t573\t0.025\t1\t1\t1\n"
)
SAMPLES = (
    b"sample_id,source_depth_cm,selected_age_claim_id,point_cal_bp,younger_cal_bp,"
    b"older_cal_bp,nominal_bin_id,interval_overlap_bin_ids,crosses_bin_boundary\n"
    b"sample-a,2.5,claim-a,964,813,1128,1,1;2,True\n"
    b"sample-b,7.5,claim-b,977,839,1130,1,1;2,True\n"
)


def test_exact_comparison_is_context_independent_and_keeps_owner_rows() -> None:
    with localcontext() as context:
        context.prec = 3
        result = account.compare(TABLE, SAMPLES)
    assert result["selected_samples"] == 2
    assert result["samples_with_all_fields_within_half_year"] == 2
    first = result["rows"][0]
    assert first["sample_id"] == "sample-a"
    assert first["selected_age_claim_id"] == "claim-a"
    assert first["interval_overlap_bin_ids"] == "1;2"
    assert first["absolute_difference_years"] == {
        "point_cal_bp": "11/50",
        "younger_cal_bp": "9/25",
        "older_cal_bp": "9/25",
    }
    assert "do not authenticate" in result["limits"]


def test_different_age_remains_visible_as_a_failed_match() -> None:
    result = account.compare(TABLE, SAMPLES.replace(b"964,813", b"966,813"))
    assert result["samples_with_all_fields_within_half_year"] == 1
    assert result["rows"][0]["within_half_year"] is False
    assert result["rows"][0]["absolute_difference_years"]["point_cal_bp"] == "89/50"


def test_half_year_boundary_is_inclusive_without_a_rounding_claim() -> None:
    exactly = TABLE.replace(b"0.96422", b"0.96450")
    outside = TABLE.replace(b"0.96422", b"0.96451")
    assert account.compare(exactly, SAMPLES)["rows"][0]["within_half_year"] is True
    assert account.compare(outside, SAMPLES)["rows"][0]["within_half_year"] is False


@pytest.mark.parametrize(
    ("table", "samples", "message"),
    [
        (
            TABLE + b"SAMBOTOT\t573\t0.025\t1\t1\t1\n",
            SAMPLES,
            "duplicate published depth",
        ),
        (
            TABLE.replace(b"SAMBOTOT\t573\t0.075", b"SAMBOTOT\t574\t0.075"),
            SAMPLES,
            "owner differs",
        ),
        (
            TABLE.replace(b"SAMBOTOT\t573\t0.075", b"OTHER\t573\t0.075"),
            SAMPLES,
            "depth is missing",
        ),
        (TABLE, SAMPLES.replace(b"sample-b,7.5", b"sample-a,7.5"), "sample identity"),
        (TABLE, SAMPLES.replace(b"sample-b,7.5", b"sample-b,2.5"), "sample identity"),
        (TABLE, SAMPLES.replace(b"964,813", b"NaN,813"), "non-finite"),
        (TABLE, SAMPLES.replace(b"964,813", b"1e999,813"), "magnitude"),
    ],
)
def test_ambiguous_or_invalid_source_is_refused(
    table: bytes, samples: bytes, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        account.compare(table, samples)


def test_run_binds_qualified_bytes_and_refuses_mid_read_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    source_root = tmp_path / "external"
    repository.mkdir()
    rows = [f"SAMBOTOT\t573\t0.{index:03d}\t1\t0.9\t1.1" for index in range(1, 112)]
    published = (
        "Citation: https://doi.org/10.1594/PANGAEA.804596\n"
        "Event\tID\tDepth sed [m]\tAge dated [ka BP]\tAge min [ka]\tAge max [ka]\n"
        + "\n".join(rows)
        + "\n"
    ).encode()
    sample_rows = [
        f"sample-{index},{index / 10},claim-{index},1000,900,1100,2,2,False"
        for index in range(1, 112)
    ]
    samples = (
        SAMPLES.decode().splitlines()[0] + "\n" + "\n".join(sample_rows) + "\n"
    ).encode()
    source = source_root / table_contract.SOURCE_ID / table_contract.TABLE
    source.parent.mkdir(parents=True)
    source.write_bytes(published)
    digest = sha256(published).hexdigest()
    monkeypatch.setattr(table_contract, "TABLE_SHA256", digest)
    monkeypatch.setattr(table_contract, "TABLE_SIZE", len(published))
    monkeypatch.setattr(account, "TABLE_SHA256", digest)
    descriptor = repository / account.DESCRIPTOR
    descriptor.parent.mkdir(parents=True)
    descriptor.write_text(
        json.dumps(
            {
                "schema_version": table_contract.SCHEMA,
                "source_id": table_contract.SOURCE_ID,
                "table": {
                    "path": table_contract.TABLE,
                    "sha256": digest,
                    "size": len(published),
                },
                "doi": table_contract.DOI,
                "license": "CC-BY-3.0",
                "capture_custody": "not_established",
                "scientific_admission": False,
            }
        )
    )
    selected = repository / account.SAMPLES
    selected.parent.mkdir(parents=True)
    selected.write_bytes(samples)
    report = repository / account.AGE_REPORT
    report.write_bytes(b"source-bound report\n")
    monkeypatch.setattr(
        account,
        "PINNED_INPUTS",
        {
            "age-bounds/samples.csv": sha256(samples).hexdigest(),
            "age-bounds/report.json": sha256(report.read_bytes()).hexdigest(),
        },
    )
    assert (
        account.run(repository, source_root)["samples_with_all_fields_within_half_year"]
        == 111
    )

    original_compare = account.compare

    def mutate_table(table: bytes, samples: bytes) -> dict[str, object]:
        result = original_compare(table, samples)
        source.write_bytes(published + b"changed")
        return result

    monkeypatch.setattr(account, "compare", mutate_table)
    with pytest.raises(ReportRebuildError, match="qualified source bytes differ"):
        account.run(repository, source_root)
    source.write_bytes(published)
    for path in (selected, report):
        old = path.read_bytes()

        def mutate_selected(
            table: bytes,
            samples: bytes,
            *,
            selected_path: Path = path,
            original: bytes = old,
        ) -> dict[str, object]:
            result = original_compare(table, samples)
            selected_path.write_bytes(original + b"changed")
            return result

        monkeypatch.setattr(account, "compare", mutate_selected)
        with pytest.raises(ValueError, match="changed during comparison"):
            account.run(repository, source_root)
        path.write_bytes(old)
