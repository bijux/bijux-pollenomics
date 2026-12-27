"""Prepare private row-linked peers under the existing observed-source authority."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module, metadata
import csv
import io
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_source_use import neotoma_json
from ..observed_profiles import render as observed_render
from . import accessibility, font, layout, printing, records, svg

_BASE = "bijux_pollenomics_dev.source_completion.pollen_reconstruction."
_OWNERS = {
    **{
        _BASE + "site_plates." + name: "site_plates/" + name + ".py"
        for name in (
            "products",
            "records",
            "layout",
            "accessibility",
            "svg",
            "printing",
            "font",
        )
    },
    _BASE + "observed_profiles.render": "observed_profiles/render.py",
    _BASE + "observed_profiles.publication": "observed_profiles/publication.py",
}


def _contract() -> str:
    return neotoma_json.native_json_text(
        {
            "row_fields": records.FIELDS,
            "owner_fields": records.OWNERS,
            "drawing_fields": layout.DRAW_FIELDS,
            "page": [svg.WIDTH, svg.HEIGHT],
            "table_style": accessibility.STYLE,
        }
    )


def _aliases() -> None:
    if (
        getattr(layout, "depth_axis") is not observed_render.depth_axis
        or getattr(layout, "native_json_text") is not neotoma_json.native_json_text
        or getattr(svg, "native_json_text") is not neotoma_json.native_json_text
        or getattr(accessibility, "native_json_text")
        is not neotoma_json.native_json_text
        or getattr(svg, "description") is not accessibility.description
        or getattr(svg, "text") is not accessibility.text
        or getattr(layout, "PlateRecords") is not records.PlateRecords
        or getattr(svg, "PlateRecords") is not records.PlateRecords
        or getattr(accessibility, "PlateRecords") is not records.PlateRecords
    ):
        raise ValueError("Plate helper callable differs from its declared owner")


@dataclass(frozen=True)
class PlateOwners:
    """Captured executing presentation sources and selected PDF runtime bytes."""

    snapshots: tuple[tuple[Path, bytes], ...]
    bindings: tuple[tuple[Any, str, Any], ...]
    runtime_contract: str
    versions: dict[str, str]

    def assert_unchanged(self) -> None:
        _aliases()
        if any(
            getattr(module, name) is not value for module, name, value in self.bindings
        ):
            raise ValueError("Plate executing owner callable changed")
        if _contract() != self.runtime_contract or any(
            read_regular_file(path, max_bytes=8 * 1024 * 1024) != captured
            for path, captured in self.snapshots
        ):
            raise ValueError("Plate producer or runtime contract changed")

    def receipt(self, repository: Path) -> dict[str, Any]:
        return {
            "source_sha256": {
                str(path.relative_to(repository))
                if path.is_relative_to(repository)
                else "pdf-runtime/" + str(path).split("/pypdf/", 1)[-1]: sha256(
                    data
                ).hexdigest()
                for path, data in self.snapshots
            },
            "runtime": self.versions,
            "contract_sha256": sha256(self.runtime_contract.encode()).hexdigest(),
            "scope": "captured_executing_presentation_owners_not_source_authorization_or_whole_runtime_attestation",
        }


def capture_owners(repository: Path) -> PlateOwners:
    """Bind explicit candidate filenames before generating any private peer."""
    root = repository.resolve(strict=True)
    source = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction"
    )
    paths = []
    bindings = []
    called = {
        "products": ("site_peers", "_csv"),
        "records": ("plate_records",),
        "layout": ("panels",),
        "accessibility": ("overview", "panel_table", "description"),
        "svg": ("vector_documents",),
        "font": ("font_resources",),
        "printing": ("normalize_pdf",),
        "render": ("depth_axis",),
        "publication": ("publish",),
    }
    for name, filename in _OWNERS.items():
        module = import_module(name)
        expected = source / filename
        if module.__file__ is None or Path(module.__file__).resolve() != expected:
            raise ValueError("Plate producer is not the selected checkout owner")
        paths.append(expected)
        for attribute in called[name.rsplit(".", 1)[-1]]:
            value = getattr(module, attribute)
            if Path(value.__code__.co_filename).resolve() != expected:
                raise ValueError("Plate callable does not execute its selected owner")
            bindings.append((module, attribute, value))
    expected_json = source.parent / "swedish_source_use/neotoma_json.py"
    if Path(str(neotoma_json.__file__)).resolve() != expected_json:
        raise ValueError("Plate exact JSON owner is foreign")
    paths.append(expected_json)
    font_root = source / "site_plates/fonts"
    paths.extend(
        font_root / name for name in ("DejaVuSans.ttf", "LICENSE_DEJAVU", "source.json")
    )
    import pypdf

    pdf_root = Path(pypdf.__file__).resolve().parent
    paths.extend(sorted(pdf_root.rglob("*.py")))
    _aliases()
    captured = PlateOwners(
        tuple(
            (path, read_regular_file(path, max_bytes=8 * 1024 * 1024)) for path in paths
        ),
        tuple(bindings),
        _contract(),
        {"pypdf": metadata.version("pypdf")},
    )
    captured.assert_unchanged()
    return captured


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
