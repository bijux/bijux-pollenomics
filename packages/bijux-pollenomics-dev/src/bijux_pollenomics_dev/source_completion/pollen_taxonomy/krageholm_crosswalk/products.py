"""Issue and independently reopen the private taxon source crosswalk."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree as ET

from bijux_pollenomics.core.filesystem import read_regular_file

from ...pollen_count_balance.products import csv_bytes
from ...swedish_recent_ages.delivery import publish_bundle
from ...swedish_source_use.purposes import CEREAL_SOURCE_CROSSWALK
from . import archive, contracts, correspondence, native
from .archive import ArchiveUse, assess_archive
from .contracts import PROFILES
from .correspondence import relate
from .native import CountRequest, author_baseline, read_native


def _json(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def _figure(accounts: list[dict[str, Any]]) -> bytes:
    lanes = sum(len(row["channel_correspondence"]) for row in accounts)
    height = 94 + 33 * lanes + 30 * len(accounts)
    svg = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "viewBox": f"0 0 980 {height}",
            "role": "img",
        },
    )
    ET.SubElement(svg, "title").text = "Krageholm archive and native taxon channels"
    ET.SubElement(
        svg, "desc"
    ).text = "Separate core panels show paired positive counts and original zeros that have no native datum. Counts are observation slots."
    ET.SubElement(svg, "rect", {"width": "100%", "height": "100%", "fill": "#fff"})
    figure = ET.SubElement(
        svg, "g", {"font-family": "sans-serif", "font-size": "14", "fill": "#242b32"}
    )
    ET.SubElement(
        figure, "text", {"x": "18", "y": "28", "font-size": "20"}
    ).text = "Krageholm archive and native taxon channels"
    ET.SubElement(
        figure, "text", {"x": "18", "y": "52"}
    ).text = "Blue: matching positive counts. Gray: original zero, no native datum. Bars count sample slots."
    y = 81
    for account in accounts:
        ET.SubElement(
            figure, "text", {"x": "18", "y": str(y), "font-weight": "bold"}
        ).text = (
            f"{account['core']} / {account['matched_samples']} matched sample owners"
        )
        y += 14
        for column, counts in account["channel_correspondence"].items():
            ET.SubElement(figure, "text", {"x": "26", "y": str(y + 17)}).text = column
            x = 306
            for key, color in (
                ("reported_positive_equal", "#0f5675"),
                ("archive_zero_native_unreported", "#9ba5ab"),
            ):
                count = counts.get(key, 0)
                if count:
                    bar = ET.SubElement(
                        figure,
                        "rect",
                        {
                            "x": str(x),
                            "y": str(y),
                            "width": str(5 * count),
                            "height": "21",
                            "fill": color,
                        },
                    )
                    ET.SubElement(
                        bar, "title"
                    ).text = f"{column}: {count} {key.replace('_', ' ')}"
                    x += 5 * count
            ET.SubElement(
                figure, "text", {"x": str(x + 7), "y": str(y + 16)}
            ).text = f"{sum(counts.values())}"
            y += 33
        y += 16
    return cast(bytes, ET.tostring(svg, encoding="utf-8", xml_declaration=True))


def build(
    repository: Path,
    archived: dict[str, ArchiveUse],
    request: CountRequest,
) -> tuple[dict[str, bytes], list[dict[str, Any]]]:
    """Reassess native use and compare only authenticated archival inputs."""
    root = repository.resolve(strict=True)
    paths = {"products.py": Path(__file__).resolve()}
    for module in (archive, contracts, correspondence, native):
        if module.__file__ is None:
            raise ValueError("Crosswalk running code has no source path")
        file = Path(module.__file__).resolve()
        paths[file.name] = file
    if any(not path.is_relative_to(root) for path in paths.values()):
        raise ValueError("Crosswalk running code differs from the selected repository")
    producer = {
        key: sha256(read_regular_file(path, max_bytes=128 * 1024)).hexdigest()
        for key, path in paths.items()
    }
    baseline = author_baseline(root)
    source, source_identity = read_native(request)
    rows = []
    accounts = []
    rights = {}
    for profile in PROFILES:
        evidence = archived[profile.handle]
        plan = evidence.result.plan
        if (
            plan.purpose != CEREAL_SOURCE_CROSSWALK
            or plan.data_classes != ("counts", "metadata")
            or len(plan.sources) != 1
            or plan.sources[0].native_key != f"pangaea:dataset:{profile.pangaea_id}"
            or plan.sources[0].evidence_sha256 != profile.archive_sha256
        ):
            raise ValueError(
                "PANGAEA physical profile differs from this source crosswalk"
            )
        evidence.assert_unchanged()
        original = evidence.result.value
        cells, report = relate(profile, original, source[profile.handle], baseline)
        rows.extend(cells)
        report["archive_reported_method"] = original.method
        accounts.append(report)
        rights[profile.handle] = {
            "native": source[profile.handle].authority,
            "archive": [asdict(grant) for grant in evidence.result.authorities],
        }
        evidence.assert_unchanged()
    if any(
        sha256(read_regular_file(path, max_bytes=128 * 1024)).hexdigest()
        != producer[key]
        for key, path in paths.items()
    ):
        raise ValueError("Crosswalk running code changed during source assessment")
    author_baseline(root)
    peers = {
        "cereal-crosswalk.csv": csv_bytes(rows),
        "taxon-flow.svg": _figure(accounts),
    }
    peers["manifest.json"] = _json(
        {
            "schema_version": "krageholm-cereal-source-crosswalk.v1",
            "scope": "Private noncommercial archive-to-native source vocabulary correspondence. Counts describe exact reported channels, with no approval of cereal identity or cultivation.",
            "source_identity": source_identity,
            "original_archives": [
                {
                    "profile": profile.handle,
                    "doi": profile.doi,
                    "archive_sha256": profile.archive_sha256,
                    "metadata_sha256": profile.metadata_sha256,
                }
                for profile in PROFILES
            ],
            "issuer": producer,
            "author_literal_baseline_sha256": native.AUTHOR_SHA256,
            "source_use": rights,
            "units": {
                "counts": "literal source pollen NISP",
                "figure": "sample/channel observation slots",
                "archive_depth": "metres rounded as supplied",
                "native_depth": "raw Neotoma centimetres",
            },
            "profiles": accounts,
            "scientific_admission_allowed": False,
            "public_release_allowed": False,
            "support": {
                "native_samples": sum(scope["matched_samples"] for scope in accounts),
                "archive_comparison_cells": len(rows),
            },
            "limits": [
                "A child count exceeding a broad count contradicts inclusion only if both report the same counting basis. The archive supplies no verified morphology, inclusion, mutual exclusion or common terrestrial denominator.",
                "Recorded archive zero and absent native count remain separate. Values do not fill native nonreports or establish detection effort.",
                "The two archives share data history with Neotoma and are not biological replicates. No chronology, terrestrial fraction, cereal total, mapping approval or national eligibility follows.",
            ],
            "product_sha256": {
                name: sha256(body).hexdigest() for name, body in peers.items()
            },
        }
    )
    return peers, rows


def verify(repository: Path, destination: Path, expected: dict[str, bytes]) -> None:
    """Read exact private peers against independently reconstructed scientific rows."""
    root = repository.resolve(strict=True) / "artifacts"
    if (
        destination.resolve() != destination
        or not destination.is_relative_to(root)
        or destination == root
        or destination.stat().st_mode & 0o077
    ):
        raise ValueError(
            "Crosswalk reader requires a physical private artifact directory"
        )
    if {member.name for member in destination.iterdir()} != expected.keys():
        raise ValueError("Private crosswalk peer population differs")
    for name, body in expected.items():
        peer = destination / name
        if (
            peer.stat(follow_symlinks=False).st_mode & 0o077
            or read_regular_file(peer, max_bytes=4 * 1024 * 1024) != body
        ):
            raise ValueError(
                f"Private crosswalk peer differs from the source replay: {name}"
            )


def trace(
    rows: list[dict[str, Any]], profile: str, sample: int, taxon: int
) -> dict[str, Any]:
    """Return a unique source-owned trace, including an unavailable count if present."""
    selected = [
        row
        for row in rows
        if row["profile"] == profile
        and row["native_sample_id"] == f"neotoma:sample:{sample}"
        and row["native_taxon_id"] == taxon
    ]
    if len(selected) != 1:
        raise ValueError("A unique verified profile/sample/taxon trace is required")
    return selected[0]


def main() -> None:
    """Publish or reread source-bound Krageholm archives in a private local review."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    for name in (
        "repository",
        "output",
        "archive-directory",
        "publisher-directory",
        "raw",
        "relational",
        "register",
        "screen",
        "policy",
        "capture-receipt",
        "responses",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--capture-sha256", required=True)
    parser.add_argument("--historical-records", type=Path)
    parser.add_argument(
        "--local-noncommercial-review", action="store_true", required=True
    )
    parser.add_argument("--trace", nargs=3, metavar=("PROFILE", "SAMPLE", "TAXON"))
    args = parser.parse_args()
    if args.trace and args.action != "verify":
        parser.error("Trace requires independent source verification")
    request = CountRequest(
        raw=args.raw.resolve(strict=True),
        relational=args.relational.resolve(strict=True),
        register=args.register.resolve(strict=True),
        register_sha256=args.register_sha256,
        screen=args.screen.resolve(strict=True),
        policy=args.policy.resolve(strict=True),
        capture=args.capture_receipt.resolve(strict=True),
        capture_sha256=args.capture_sha256,
        responses=args.responses.resolve(strict=True),
        historical_records=args.historical_records,
    )
    reviewed = {
        profile.handle: assess_archive(
            profile,
            args.archive_directory / f"{profile.handle}-{profile.pangaea_id}.txt",
            args.publisher_directory / f"{profile.handle.lower()}-pangaea.html",
            local_noncommercial=args.local_noncommercial_review,
        )
        for profile in PROFILES
    }
    peers, rows = build(args.repository, reviewed, request)
    if args.action == "publish":
        publish_bundle(args.repository, args.output, peers)
    else:
        verify(args.repository, args.output.absolute(), peers)
    if args.trace:
        handle, sample, taxon = args.trace
        print(_json(trace(rows, handle, int(sample), int(taxon))).decode(), end="")
    else:
        manifest = json.loads(peers["manifest.json"])
        print(
            json.dumps(
                {
                    "support": manifest["support"],
                    "product_sha256": manifest["product_sha256"],
                },
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
