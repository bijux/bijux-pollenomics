"""Check typed AADR points against source-bound coordinate evidence."""

from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.adna.species.homo_sapiens import (
    iter_homo_sapiens_samples_from_anno,
    iter_homo_sapiens_samples_from_bytes,
)
from bijux_pollenomics.adna.species.homo_sapiens.materialization import (
    load_aadr_source_table,
)
from tests.support.aadr import AADR_HEADER


def test_typed_points_and_source_refusals_share_coordinate_admission(
    tmp_path: Path,
) -> None:
    source = [
        ("north-east", "90", "180", "admitted"),
        ("south-west", "-90", "-180", "admitted"),
        ("zero", "0", "-0.0", "admitted"),
        ("nan-latitude", " NaN ", "18", "non_finite"),
        ("infinite-longitude", "59", "-Infinity", "non_finite"),
        ("latitude-outside", "91", "18", "out_of_range"),
        ("longitude-outside", "59", "-181", "out_of_range"),
        ("rounded-outside", "90.00000000000000001", "18", "out_of_range"),
        ("underflow", "1e-999", "18", "precision_loss"),
        ("invalid", "n/a", "18", "invalid_numeric"),
        ("missing", "", "", "missing"),
        ("partial", "59", "", "partial"),
    ]
    rows = [
        "\t".join((key, "M", "G", "A", "Sweden", lat, lon, "P", "", "", "", "AG", "U"))
        for key, lat, lon, _ in source
    ]
    raw = (AADR_HEADER + "\n" + "\n".join(rows) + "\n").encode()
    path = tmp_path / "synthetic.anno"
    path.write_bytes(raw)
    kwargs = {
        "dataset_name": "synthetic",
        "source_release": "v-test",
        "source_family": "AADR",
        "record_modality": "metadata_only",
        "review_strength": "curated_release_metadata",
        "provenance_quality": "release_manifest_pinned",
    }
    file_records = list(iter_homo_sapiens_samples_from_anno(path, **kwargs))
    bytes_records = list(iter_homo_sapiens_samples_from_bytes(raw, **kwargs))
    assert file_records == bytes_records
    by_id = {row.genetic_id: row for row in file_records}
    assert set(by_id) == {
        key for key, _, _, status in source if status not in {"missing", "partial"}
    }
    assert {
        (row.latitude, row.longitude)
        for row in file_records
        if row.latitude is not None
    } == {
        (90.0, 180.0),
        (-90.0, -180.0),
        (0.0, 0.0),
    }
    for key, latitude, longitude, status in source:
        if status in {"admitted", "missing", "partial"}:
            continue
        record = by_id[key]
        assert record.latitude is None and record.longitude is None
        assert record.latitude_text == latitude and record.longitude_text == longitude
    table = load_aadr_source_table(
        path,
        source_release="v-test",
        dataset_name="synthetic",
        expected_sha256=sha256(raw).hexdigest(),
    )
    assert table.source.source_sha256 == sha256(raw).hexdigest()
    assert len(table.rows) == len(source)
    for line, (row, (key, latitude, longitude, status)) in enumerate(
        zip(table.rows, source, strict=True), start=2
    ):
        assert row.source == table.source
        assert row.source_record_number == line - 1
        assert row.source_line_start == row.source_line_end == line
        assert row.genetic_id_raw == key
        assert row.coordinates.status == status
        assert row.coordinates.latitude_raw == latitude
        assert row.coordinates.longitude_raw == longitude
