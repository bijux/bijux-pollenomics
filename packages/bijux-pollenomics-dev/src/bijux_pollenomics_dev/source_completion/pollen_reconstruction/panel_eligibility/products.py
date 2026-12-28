"""Encode private count-support products without treating empty windows as zeros."""

from __future__ import annotations

from html import escape
import io
from typing import Any

from .coverage import Review


def parquet(review: Review) -> bytes:
    """Write stable typed counts, membership, source roles and unknown values."""
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    label, count = pa.string(), pa.int64()
    count_list = pa.list_(count)
    schema = pa.schema(
        [
            ("panel_id", label),
            ("window_id", label),
            ("figure_mark_id", label),
            ("younger_cal_bp1950", count),
            ("older_cal_bp1950_exclusive", count),
            ("source_sample_ids", count_list),
            ("sample_count", count),
            ("reported_native_nisp", count),
            ("scenario_mapped_nisp", count),
            ("excluded_reported_nisp", count),
            (
                "target_counts",
                pa.list_(pa.struct([("target", label), ("scenario_nisp", count)])),
            ),
            (
                "excluded_native_labels",
                pa.list_(pa.struct([("native_name", label), ("reported_nisp", count)])),
            ),
            ("targets_without_reported_cells", pa.list_(label)),
            ("explicit_zero_cells", count),
            ("unreported_mapped_source_cells", count),
            ("literal_betula_poaceae_sample_ids", count_list),
            ("literal_betula_poaceae_status", label),
            (
                "source_roles",
                pa.list_(
                    pa.struct(
                        [
                            ("native_name", label),
                            ("parameter_target", label),
                            ("owners_reported", count_list),
                            ("owners_unreported", count_list),
                        ]
                    )
                ),
            ),
            ("panel_status", label),
            ("open_land_status", label),
            ("cereal_status", label),
            ("open_land_minus_cereals_status", label),
            ("terrestrial_denominator_status", label),
        ],
        metadata={
            b"schema": b"bussjosjon-panel-eligibility.v1",
            b"pollen_count_unit": b"literal reported NISP",
            b"scope": b"private conditional panel support",
        },
    )
    out = io.BytesIO()
    pq.write_table(
        pa.Table.from_pylist(review.rows, schema=schema), out, compression="zstd"
    )
    return out.getvalue()


def figure(rows: list[dict[str, Any]]) -> bytes:
    """Render exact panel windows and distinguish unreported targets from no owners."""
    colors = {"mapped": "#11666c", "excluded": "#c98323"}
    width, chart_x, row_height = 1030, 170, 24
    total_width = width - chart_x - 215
    height = 88 + row_height * len(rows)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title desc" viewBox="0 0 {width} {height}">',
        '<title id="title">Bussjösjön reported pollen and conditional panel support</title>',
        '<desc id="desc">Teal is conditionally mapped NISP, amber is excluded reported NISP and text identifies targets without reported native cells. Empty windows have no bar.</desc>',
        f'<rect width="{width}" height="{height}" fill="#fff"/>',
        '<g font-family="sans-serif" font-size="13" fill="#132c31">',
        '<text x="12" y="22" font-weight="bold">Bussjösjön conditional pollen panel support</text>',
        '<text x="12" y="44">Window / panel</text>',
        '<text x="170" y="44">Share of reported native pollen (mapped / excluded)</text>',
        f'<text x="{width - 205}" y="44">Reported counts / missing targets</text>',
    ]
    for index, row in enumerate(rows):
        y = 61 + index * row_height
        panel = row["panel_id"].split("_sparse_zero")[0].replace("_", " ")
        panel_name = {
            "all literal parameters": "literal",
            "major parameter transfers": "major",
            "shared birch PPE": "shared birch",
            "large grass cereal proxy": "large grass",
        }[panel]
        mark = row["figure_mark_id"]
        label = f"{row['younger_cal_bp1950']}–{row['older_cal_bp1950_exclusive']} / {panel_name}"
        lines.extend(
            (
                f'<g id="{escape(mark, quote=True)}">',
                f'<text x="12" y="{y + 13}">{escape(label)}</text>',
            )
        )
        reported = row["reported_native_nisp"]
        if reported:
            mapped = row["scenario_mapped_nisp"]
            extent = total_width * mapped / reported
            excluded = row["excluded_reported_nisp"]
            lines.extend(
                (
                    f'<rect x="{chart_x}" y="{y}" width="{extent:.3f}" height="15" fill="{colors["mapped"]}"/>',
                    f'<rect x="{chart_x + extent:.3f}" y="{y}" width="{total_width - extent:.3f}" height="15" fill="{colors["excluded"]}"/>',
                    f'<text x="{width - 205}" y="{y + 13}">{mapped} / {excluded} · {len(row["targets_without_reported_cells"])} without report</text>',
                )
            )
        else:
            reason = (
                "No source owners" if reported is None else "No positive reported NISP"
            )
            lines.append(f'<text x="{chart_x}" y="{y + 13}">{reason}</text>')
        lines.append("</g>")
    lines.append("</g></svg>\n")
    return "\n".join(lines).encode()
