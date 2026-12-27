"""Prepare private row-linked peers under the existing observed-source authority."""

from __future__ import annotations

import csv
from hashlib import sha256
import io
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from ...swedish_source_use import neotoma_json
from . import accessibility, font, layout, printing, records, svg
from .custody import PlateOwners
from .custody import capture_owners as capture_owners


def _csv(rows: list[dict[str, Any]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(
        stream, fieldnames=(*records.FIELDS, *layout.DRAW_FIELDS), lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: neotoma_json.native_json_text(value)
                if isinstance(value, (dict, list, tuple, bool))
                else value
                for key, value in row.items()
            }
        )
    return stream.getvalue().encode()


def site_peers(
    dossier: dict[str, Any],
    observations: list[dict[str, Any]],
    samples: list[dict[str, Any]],
    printer: printing.Printer,
    owners: PlateOwners,
    repository: Path,
) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Render every admitted source row or refusal without selecting chronology."""
    owners.assert_unchanged()
    record = records.plate_records(dossier, observations, samples)
    groups = layout.panels(record)
    rows = [row for panel in groups for row in panel.rows]
    identities = [row["figure_row_id"] for row in rows]
    if len(set(identities)) != len(identities) or set(identities) != {
        row["figure_row_id"] for row in record.rows
    }:
        raise ValueError("Plate drawing omitted or duplicated a source row")
    face, notice, face_receipt = font.font_resources()
    protocol: dict[str, Any] = {
        "schema_version": "swedish-early-site-plate.v1",
        "site_id": record.site_id,
        "registered_samples": record.sample_count,
        "row_count": len(rows),
        "panel_count": len(groups),
        "pages": (len(groups) + 5) // 6,
        "scope": "private_early_native_observations_not_complete_measured_or_modelled_site",
        "chronology": "source_claims_unselected_no_approved_age_axis",
        "models": "unavailable_no_fitted_reconstruction_or_recent_contrast",
        "producer": owners.receipt(repository),
        "browser": printer.browser.identity(),
        "font": face_receipt,
        "accessibility": "equivalent_tables_keyboard_row_links_and_shape_text_not_human_or_screen_reader_trial",
    }
    vectors, print_html = svg.vector_documents(record, groups, face, protocol)
    actual = ET.fromstring(vectors)
    links = {
        element.attrib["href"]
        for element in actual.iter()
        if "data-row-id" in element.attrib
    }
    expected: set[str] = set()
    for panel in groups:
        displayed = (
            [row for row in panel.rows if row["plot_x"] is not None]
            if panel.role == "observed"
            and panel.depth_min is not None
            and any(row["plot_x"] is not None for row in panel.rows)
            else panel.rows[:3]
        )
        expected.update(row["table"] + "#" + row["figure_row_id"] for row in displayed)
    protocol["linked_vector_marks"] = len(expected)
    protocol["table_only_rows"] = len(rows) - len(expected)
    # Textual source/refusal rows are marks too; only explicitly unplotted numeric
    # source rows remain solely in the accessible tables and CSV.
    if links != expected:
        raise ValueError("Vector marks differ from the declared table rows")
    peers = {
        "plate.html": accessibility.overview(record, groups),
        "plates.svg": vectors,
        "plate-print.html": print_html,
        "figure-data.csv": _csv(rows),
        "font-notice.txt": notice,
    }
    for panel in groups:
        peers["plate-tables/" + panel.panel_id + ".html"] = accessibility.panel_table(
            record, panel
        )
    peers["plates.pdf"] = printer.pdf(
        str(dossier["native_site_id"]),
        print_html,
        title=record.name,
        pages=protocol["pages"],
        links=expected,
    )
    protocol["peer_sha256"] = {
        name: sha256(data).hexdigest() for name, data in sorted(peers.items())
    }
    peers["plate-protocol.json"] = (
        neotoma_json.native_json_text(protocol) + "\n"
    ).encode()
    owners.assert_unchanged()
    return peers, protocol
