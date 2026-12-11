"""Render the Solsø source account's sample support in its portal reader."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .scientific_qualifications import Qualification

READER = "docs/report/countries/denmark/solsoe-source-lineage/README.md"
SOURCE = (
    "docs/report/countries/denmark/solsoe-source-lineage/source-correspondence.json"
)
BEGIN = "<!-- solsoe-source-claims:begin -->"
END = "<!-- solsoe-source-claims:end -->"


def render_source_claims(root: Path, raw: bytes, qualification: Qualification) -> bytes:
    """Replace the managed sample summary using the pinned source account.

    This binds the marked claims to represented source counts; it does not
    authenticate source interpretation or arbitrary prose outside the block.
    """
    pins = [item.sha256 for item in qualification.evidence if item.path == SOURCE]
    if len(pins) != 1 or pins[0] is None:
        raise ValueError("Solsø source claims require a pinned source account")
    source = root / "countries/denmark/solsoe-source-lineage/source-correspondence.json"
    content = source.read_bytes()
    if hashlib.sha256(content).hexdigest() != pins[0]:
        raise ValueError("Solsø source claims evidence changed")
    try:
        data = json.loads(content)
        landclim = data["landclim_ii"]
        neotoma = data["neotoma"]
        published = landclim["reported_pollen_samples"]
        windows = landclim["reported_time_windows"]
        total = neotoma["source_sample_count"]
        selected = neotoma["held_out_selected_sample_count"]
        admitted = data["lra_admitted_samples"]
        cores = neotoma["cores"]
        if (
            data["schema_version"] != "solsoe-source-lineage.v1"
            or data["site_id"] != "neotoma:site:3432"
            or not isinstance(cores, list)
        ):
            raise ValueError("unexpected source schema")
        counts = (published, windows, total, selected, admitted)
        if any(type(value) is not int or value < 0 for value in counts):
            raise ValueError("invalid source count")
        if any(
            not isinstance(core, dict)
            or type(core.get("source_sample_count")) is not int
            or type(core.get("selected_sample_count")) is not int
            or not isinstance(core.get("dataset_id"), str)
            or not isinstance(core.get("collection_unit_id"), str)
            or not 0 <= core["selected_sample_count"] <= core["source_sample_count"]
            for core in cores
        ):
            raise ValueError("invalid core counts")
        if (
            not cores
            or windows == 0
            or selected > total
            or admitted != 0
            or len({core["dataset_id"] for core in cores}) != len(cores)
            or len({core["collection_unit_id"] for core in cores}) != len(cores)
            or sum(core["source_sample_count"] for core in cores) != total
            or sum(core["selected_sample_count"] for core in cores) != selected
        ):
            raise ValueError("inconsistent source counts")
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Solsø source claims evidence is malformed") from error

    text = raw.decode("utf-8")
    if (
        text.count(BEGIN) != 1
        or text.count(END) != 1
        or text.index(BEGIN) > text.index(END)
    ):
        raise ValueError("Solsø source claims markers are malformed")
    before, remainder = text.split(BEGIN)
    _, after = remainder.split(END)
    summary = (
        f"\nThe source account reports {published} published LandClim II pollen "
        f"samples across {windows} time windows and {total} Neotoma source samples "
        f"from {len(cores)} cores. It lists {selected} selected Neotoma samples "
        f"for observed-pollen development and {admitted} samples admitted for LRA.\n"
    )
    return (before + BEGIN + summary + END + after).encode("utf-8")
