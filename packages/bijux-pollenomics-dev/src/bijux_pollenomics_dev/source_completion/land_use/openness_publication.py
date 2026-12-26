"""Publish conditional grid-level openness witnesses and their limitations."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from . import openness_case

OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/openness_publication.py"
)


def publish(root: Path, destination: Path) -> None:
    """Write an owned conditional case and a non-observational figure."""
    import pygal  # type: ignore[import-untyped]

    root = root.resolve()
    destination = destination.resolve()
    if not destination.is_relative_to(root) or destination.exists():
        raise ValueError("Destination must be an absent path inside the repository")
    if Path(__file__).resolve() != (root / OWNER).resolve():
        raise ValueError("Publication owner differs from selected checkout")
    owner_hash = hashlib.sha256((root / OWNER).read_bytes()).hexdigest()
    case = openness_case.build(root)
    destination.mkdir(parents=True, exist_ok=False)
    owned: list[Path] = []
    try:
        account = destination / "account.json"
        owned.append(account)
        account.write_text(
            json.dumps(case, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        table = destination / "hypothetical-allocations.csv"
        owned.append(table)
        with table.open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "scenario",
                    "window_bp",
                    "modeled_open_percent",
                    "modeled_cereal_percent",
                    "assumed_used_percent",
                    "open_in_used_percent",
                    "open_in_unused_percent",
                    "used_openness_percent",
                    "unused_openness_percent",
                ],
                lineterminator="\n",
            )
            writer.writeheader()
            for row in case["scenarios"]:
                writer.writerow(
                    {
                        "scenario": row["scenario"],
                        "window_bp": f"{row['window_bp'][0]}-{row['window_bp'][1]}",
                        "modeled_open_percent": float(
                            Fraction(row["open_fraction"]) * 100
                        ),
                        "modeled_cereal_percent": float(
                            Fraction(row["cereal_assumed_used"]) * 100
                        ),
                        "assumed_used_percent": float(
                            Fraction(row["used_fraction"]) * 100
                        ),
                        "open_in_used_percent": float(
                            Fraction(row["open_in_used"]) * 100
                        ),
                        "open_in_unused_percent": float(
                            Fraction(row["open_in_unused"]) * 100
                        ),
                        "used_openness_percent": float(
                            Fraction(row["used_openness"]) * 100
                        ),
                        "unused_openness_percent": float(
                            Fraction(row["unused_openness"]) * 100
                        ),
                    }
                )
        chart = pygal.Line(
            width=900,
            height=540,
            range=(0, 100),
            show_dots=True,
            x_title="Source window (BP)",
            y_title="Hypothetical used area (%)",
            title="Alternative assumptions, not measured land use",
        )
        chart.uuid = "swedish-open-land-use-witnesses"
        chart.x_labels = ("100–350", "0–100")
        for label, key, style in (
            ("Increasing (solid)", "increasing_use", {"width": 3}),
            ("Decreasing (dashed)", "decreasing_use", {"width": 3, "dasharray": "8,4"}),
            ("Constant (dotted)", "constant_use", {"width": 3, "dasharray": "2,4"}),
        ):
            chart.add(
                label,
                [
                    float(Fraction(row["used_fraction"]) * 100)
                    for row in case["scenarios"]
                    if row["scenario"] == key
                ],
                stroke_style=style,
            )
        figure = destination / "hypothetical-use.svg"
        owned.append(figure)
        chart.render_to_file(figure)
        tree = ET.parse(figure)
        svg = tree.getroot()
        svg.set("role", "img")
        svg.set(
            "aria-label",
            "Three assumed use paths: 40 to 80, 80 to 40, and 40 to 40 percent. These are hypothetical, not measurements.",
        )
        for parent in svg.iter():
            for child in list(parent):
                if child.tag.endswith("script"):
                    parent.remove(child)
        tree.write(figure, encoding="utf-8", xml_declaration=True)
        receipt = destination / "receipt.json"
        owned.append(receipt)
        data = {
            "source_sha256": case["source_sha256"],
            "publication_owner_sha256": owner_hash,
            "pygal_version": pygal.__version__,
            "outputs_sha256": {
                path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                for path in (account, table, figure)
            },
            "scope": case["scope"],
        }
        receipt.write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if (
            openness_case.build(root) != case
            or hashlib.sha256((root / OWNER).read_bytes()).hexdigest() != owner_hash
        ):
            raise ValueError("Source changed during publication")
    except BaseException:
        for path in reversed(owned):
            path.unlink(missing_ok=True)
        destination.rmdir()
        raise


def main() -> None:
    """Run the source-bound conditional publication."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    publish(args.repository, args.destination)


if __name__ == "__main__":
    main()
