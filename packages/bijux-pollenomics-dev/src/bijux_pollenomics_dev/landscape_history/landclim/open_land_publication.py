"""Publish and reopen the paired Swedish open-land definition comparison."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import csv
from dataclasses import asdict, fields
import hashlib
import importlib
from io import StringIO
import json
from pathlib import Path
import re
import tempfile
from typing import Final

from bijux_pollenomics.core.filesystem.regular_inputs import read_regular_file
from bijux_pollenomics.core.owned_tree import publish_new_output_tree

from . import open_land_definitions as definitions
from .open_land_definitions import CoverComponents, DefinitionRow, DirectionRow

PRODUCTS: Final = (
    "cover-dictionary.json",
    "cell-definitions.csv",
    "paired-directions.csv",
    "class-balance.svg",
    "receipt.json",
)
MAX_PRODUCT_BYTES = 2 * 1024 * 1024


def _dictionary() -> dict[str, object]:
    return {
        "schema_version": "swedish-open-land-definitions.v1",
        "unit": "percentage_cover_on_each_published_source_grid_cell",
        "temporal_unit": "source years BP in labelled windows",
        "direction": "younger window minus older window, in percentage points",
        "support": {
            "selection": "LandClim II Swedish-centred cells, without land-area inference",
            "between_editions": "Identical one-degree footprint and source time window; model, source records and denominators remain edition-specific",
            "null": "Unavailable, refused or not defined on the given source edition",
            "zero": "A numeric zero from a fully supported source cover or contrast",
        },
        "landclim_ii_2021": {
            "dataset": "https://doi.org/10.1594/PANGAEA.937075",
            "attribution": "Fyfe et al. (2021), PANGAEA 937075",
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "denominator": "All 31 disjoint model taxa on a source grid-cell composition",
            "published_open_land": "Native OL, reconciled against Calluna, herbs and the two cereal taxa",
            "published_cereals": "Native AL, reconciled against rye and the other cereal type",
            "rye": definitions.LANDCLIM_II_CROP[0],
            "other_cereals": definitions.LANDCLIM_II_CROP[1],
            "non_cereal_herbs": definitions.LANDCLIM_II_HERBS,
            "calluna": definitions.CALLUNA,
            "other_operational_shrubs": definitions.OTHER_SHRUBS,
            "operational_non_tree": "Sum of Calluna, non-cereal herbs, both cereals and the other operational shrub taxa",
            "tree_associated": "Conifers and broadleaved trees in the maintained operational partition; distinct from source ET + ST",
            "open_without_cereals": "Native OL minus native AL on the same denominator",
            "source_closure_residual": "Native OL minus the sum of non-cereal herbs, Calluna and both native cereal taxa",
            "closure_tolerance_pp": str(definitions.TOLERANCE_PP),
        },
        "marquer_2017": {
            "dataset": "https://doi.org/10.1594/PANGAEA.900966",
            "attribution": "Marquer et al. (2017), Quaternary Science Reviews 171, 20–37; Marquer et al. (2019), PANGAEA 900966",
            "method": "https://doi.org/10.1016/j.quascirev.2017.07.001, Table 1 and Figure 3",
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "denominator": "All 25 disjoint model taxa in the original workbook proportions; multiply by 100 for display",
            "rederived_open_land": "Calluna, eight non-cereal source columns and two cereal source columns; three Plantago types remain separate",
            "rye": definitions.MARQUER_CROP[0],
            "other_cereals": definitions.MARQUER_CROP[1],
            "non_cereal_herbs": definitions.MARQUER_HERBS,
            "calluna": definitions.MARQUER_HEATH,
            "composition_residual": "Original 25-taxon sum minus 100 percentage points; recorded without normalizing or asserting exact closure",
            "operational_non_tree": None,
        },
        "swedish_native_pollen": {
            "admission": "unavailable",
            "reason": "The reviewed native cereal crosswalk, applicable reporting effort and same-denominator Swedish site-window cover decision are incomplete",
            "ten_group_diagnostic": "Seven non-cereal herbs, Calluna, Secale and Cerealia-type identify the separate LandClim II lookup; a provisional six-profile native pollen diagnostic requires a reviewed roster and its native source taxonomy",
        },
    }


def _json(value: object) -> bytes:
    return (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode()


def _csv(columns: Sequence[str], rows: Sequence[dict[str, object]]) -> bytes:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def _cell_table(rows: Sequence[DefinitionRow]) -> bytes:
    fixed = [
        field.name
        for field in fields(DefinitionRow)
        if field.name not in {"landclim_ii", "marquer"}
    ]
    components = [field.name for field in fields(CoverComponents)]
    records = []
    for row in rows:
        record = {key: getattr(row, key) for key in fixed}
        for source in ("landclim_ii", "marquer"):
            cover = getattr(row, source)
            for column in components:
                record[f"{source}_{column}_percent"] = (
                    None if cover is None else getattr(cover, column)
                )
        records.append(record)
    return _csv(
        fixed
        + [
            f"{source}_{column}_percent"
            for source in ("landclim_ii", "marquer")
            for column in components
        ],
        records,
    )


def _window_caption(window: tuple[int, int]) -> str:
    return f"{window[0]}–{window[1]}"


def _figure(rows: Sequence[DirectionRow]) -> bytes:
    pygal = importlib.import_module("pygal")
    style = importlib.import_module("pygal.style")
    changed = [row for row in rows if row.proxy_sign_disagrees]
    chart = pygal.Bar(
        title="Swedish modeled cells with differing open-land and non-tree directions",
        style=style.Style(colors=("#235f83", "#aa411f", "#397148")),
        width=1060,
        height=500,
        explicit_size=True,
        js=[],
        legend_at_bottom=True,
        show_y_guides=True,
        print_values=False,
        y_title="Younger minus older window (percentage points)",
        human_readable=False,
    )
    chart.uuid = "swedish-open-land-class-balance"
    chart.x_labels = [
        f"{row.grid_id} · {_window_caption(row.younger_window)} / {_window_caption(row.older_window)} BP"
        for row in changed
    ]
    for label, field in (
        ("Published open land", "landclim_ii_open_land_pp"),
        ("Operational non-tree", "operational_non_tree_pp"),
        ("Other shrubs, excluding Calluna", "other_shrubs_pp"),
    ):
        chart.add(label, [float(getattr(row, field)) for row in changed])
    result: bytes = chart.render()
    # Pygal embeds today's date in a generator comment, not in the data.
    result, replacements = re.subn(
        rb"(<!--Generated with pygal [^>]* on )\d{4}-\d{2}-\d{2}(-->)",
        rb"\1undated\2",
        result,
        count=1,
    )
    if replacements != 1:
        raise ValueError("Pygal generator metadata has an unexpected form")
    return result


def _artifacts(repository: Path) -> dict[str, bytes]:
    source_pins, cells = definitions.source_rows(repository)
    directions = definitions.paired_directions(cells)
    records = [
        {
            **asdict(row),
            "younger_window": _window_caption(row.younger_window),
            "older_window": _window_caption(row.older_window),
        }
        for row in directions
    ]
    outputs = {
        PRODUCTS[0]: _json(_dictionary()),
        PRODUCTS[1]: _cell_table(cells),
        PRODUCTS[2]: _csv([field.name for field in fields(DirectionRow)], records),
        PRODUCTS[3]: _figure(directions),
    }
    outputs[PRODUCTS[4]] = _json(
        {
            "schema_version": "swedish-open-land-definition-publication.v1",
            "source_sha256": source_pins,
            "counts": definitions.definition_counts(cells),
            "edition_footprint_pairs": sum(
                row.landclim_ii is not None and row.marquer is not None for row in cells
            ),
            "paired_direction_rows": len(directions),
            "landclim_ii_paired_directions": sum(
                row.landclim_ii_open_land_pp is not None for row in directions
            ),
            "proxy_different_signs": sum(
                row.proxy_sign_disagrees is True for row in directions
            ),
            "published_paired_directions": sum(
                row.published_sign_disagrees is not None for row in directions
            ),
            "published_different_signs": sum(
                row.published_sign_disagrees is True for row in directions
            ),
            "products_sha256": {
                name: hashlib.sha256(payload).hexdigest()
                for name, payload in outputs.items()
            },
        }
    )
    return outputs


def publish(repository: Path, destination: Path) -> None:
    """Write all products into a new owned output directory."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    products = _artifacts(repository)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=destination.parent, prefix=".open-land-definition-"
    ) as directory:
        staging = Path(directory) / "publication"
        staging.mkdir()
        for name, payload in products.items():
            (staging / name).write_bytes(payload)
        publish_new_output_tree(
            final_output_root=destination, staging_output_root=staging
        )


def verify(repository: Path, destination: Path) -> None:
    """Rebuild from the sources, refusing every changed or missing owned peer."""
    if destination.is_symlink():
        raise ValueError("Open-land definition publication is not an owned directory")
    peers = {path.name for path in destination.iterdir()}
    if peers - {"README.md"} != set(PRODUCTS):
        raise ValueError("Open-land definition publication has different peers")
    for name, expected in _artifacts(repository).items():
        if (
            read_regular_file(destination / name, max_bytes=MAX_PRODUCT_BYTES)
            != expected
        ):
            raise ValueError(
                f"Open-land definition publication differs from its sources: {name}"
            )


def main() -> None:
    """Publish a new source-bound comparison or verify an existing publication."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    action = verify if args.verify else publish
    action(args.repository.resolve(), args.destination)


if __name__ == "__main__":
    main()
