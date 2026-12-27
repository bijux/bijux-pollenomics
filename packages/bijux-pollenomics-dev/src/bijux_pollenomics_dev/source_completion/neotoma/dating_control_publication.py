"""Publish private, freshly authorized dating-control provenance evidence."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
    read_neotoma_evidence,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ..swedish_recent_ages.delivery import publish_bundle
from . import dating_control_capture, dating_control_consequences, dating_control_graph

REPORT = Path(
    "docs/report/pollen-reconstruction/swedish-native-chronology-contrast/report.json"
)
SCREEN = Path("docs/report/source-relations/neotoma/pollen-screen/report.json")
_MAX_BYTES = 128 * 1024 * 1024


def _validate_source_owners(root: Path) -> None:
    """Bind the executing private producer and direct graph owners to the checkout."""
    parent = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma"
    )
    for module, name in (
        (dating_control_capture, "dating_control_capture.py"),
        (dating_control_consequences, "dating_control_consequences.py"),
        (dating_control_graph, "dating_control_graph.py"),
    ):
        if Path(str(module.__file__)).resolve() != (parent / name).resolve():
            raise ValueError("Imported source owner differs from selected checkout")
    if Path(__file__).resolve() != (parent / "dating_control_publication.py").resolve():
        raise ValueError("Imported source owner differs from selected checkout")
    if (
        dating_control_capture.build_occurrence_graph
        is not dating_control_graph.build_occurrence_graph
    ):
        raise ValueError("Imported graph callable differs from its source owner")


def _json(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode()


def _pinned_report(root: Path) -> bytes:
    data = read_regular_file(root / REPORT, max_bytes=_MAX_BYTES)
    selected = subprocess.check_output(
        ["git", "-C", str(root), "show", f"HEAD:{REPORT}"]
    )
    if data != selected:
        raise ValueError("Retained profile report differs from selected revision")
    return data


def _inputs_unchanged(
    capture: dict[str, Any], raw: Path, relational: Path, register: Path, screen: Path
) -> None:
    evidence = read_neotoma_evidence(raw, relational)
    if (
        evidence.input_records() != capture["source_input_records"]
        or evidence.manifest()["source_snapshot_id"] != capture["source_snapshot_id"]
    ):
        raise ValueError("Native evidence changed after source assessment")
    evidence.assert_unchanged()
    for path, expected in (
        (register, capture["register_sha256"]),
        (screen, capture["screen_sha256"]),
    ):
        if (
            sha256(read_regular_file(path, max_bytes=_MAX_BYTES)).hexdigest()
            != expected
        ):
            raise ValueError("Registered source or screen changed after assessment")
    for name, expected in capture["authority_inputs"].items():
        path = Path(name)
        if path.is_symlink():
            raise ValueError("Authority input became a symbolic link")
        actual = (
            sha256(read_regular_file(path, max_bytes=_MAX_BYTES)).hexdigest()
            if path.exists()
            else None
        )
        if actual != expected:
            raise ValueError("Source authority input changed after assessment")


def deliver(
    repository: Path,
    output: Path,
    raw: Path,
    relational: Path,
    register: Path,
    register_sha256: str,
    authority: Path,
    receipt_sha256: str,
) -> dict[str, Any]:
    """Reassess native sources and publish one non-overwriting private bundle."""
    root = repository.resolve(strict=True)
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
        text=True,
    ):
        raise ValueError("Selected checkout has uncommitted tracked changes")
    _validate_source_owners(root)
    source_report = _pinned_report(root)
    capture = dating_control_capture.capture_dating_graph(
        raw,
        relational,
        register,
        register_sha256,
        root / SCREEN,
        policy=authority / "neotoma-policy.html",
        capture_receipt=authority / "current-public-dataset-comparison.json",
        trusted_capture_sha256=receipt_sha256,
        public_responses=authority / "public-downloads",
        historical_records=authority,
    )
    graph = capture["graph"]
    consequences = dating_control_consequences.profile_consequences(
        graph, json.loads(source_report)
    )
    measurements = dating_control_consequences.distinct_documented_measurements(graph)
    review = {
        "schema_version": "swedish-dating-control-review.v1",
        "source_report_sha256": sha256(source_report).hexdigest(),
        "profile_consequences": consequences,
        "distinct_documented_measurements": measurements,
        "paired_cereal_extrema": {
            "status": "refused",
            "reason": "Physical-core identity and jointly admissible choices respecting shared controls are not established; no finite extrema or witness assignments are asserted.",
        },
        "scope": "Private source provenance and retained conditional profile support; no chronology selection, independent confirmation, uncertainty reduction or public release is established.",
    }
    compared = [row for row in consequences if row["retained_profile_support"]]
    compared_ids = sorted({row["dataset_id"] for row in compared})
    witness_text = (
        f"One separately documented measurement pair is {measurements[0]['native_assay_ids']} "
        f"in model occurrence {measurements[0]['model_occurrence']}; "
        "material and calibration independence remains unestablished."
        if measurements
        else "No eligible distinct documented measurement pair is available."
    )
    report = (
        "# Dating control provenance review\n\n"
        f"Registered datasets: {capture['registered_datasets']}; registered samples: {capture['registered_samples']}. "
        f"Authorized datasets: {len(capture['authorities'])}; refused datasets: {len(capture['refusals'])}.\n\n"
        f"Native model occurrences: {len(graph['models'])}; control occurrences: {len(graph['controls'])}. "
        f"Reported shared assay identifiers: {sum(link['status'] == 'shared_native_assay_identifier' for link in graph['assay_links'])}; unresolved assay identities: {sum(link['status'] == 'unresolved_source_identity' for link in graph['assay_links'])}.\n\n"
        f"Conditional retained profile evidence covers {len(compared)} model occurrences from dataset IDs {compared_ids}; "
        f"{len(consequences) - len(compared)} model occurrences have no retained comparison. "
        "See `review.json` for each native model and its source-window support.\n\n"
        f"{witness_text}\n\n"
        "Source identifiers and laboratory labels do not establish independent material, determination, calibration or scientific chronology. Retained profile windows are conditional source evidence and unavailable profiles remain explicitly unavailable. Paired cereal extrema are refused because physical-core identity and jointly admissible shared-control choices are not established.\n\n"
        "This bundle is private. Refer to the source-use authority records and input hashes in the capture before any further use; a public release or redistribution requires its own review.\n"
    ).encode()
    files = {
        "capture.json": _json(capture),
        "review.json": _json(review),
        "review.md": report,
    }
    manifest = {
        "schema_version": "swedish-dating-control-bundle.v1",
        "source_revision": revision,
        "source_snapshot_id": capture["source_snapshot_id"],
        "source_report_sha256": sha256(source_report).hexdigest(),
        "products": {
            name: sha256(content).hexdigest() for name, content in files.items()
        },
        "scope": "private_source_qualified_no_scientific_admission",
    }
    files["manifest.json"] = _json(manifest)
    _inputs_unchanged(capture, raw, relational, register, root / SCREEN)
    if (
        _pinned_report(root) != source_report
        or subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
        ).strip()
        != revision
        or subprocess.check_output(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
            text=True,
        )
    ):
        raise ValueError("Producer or retained report changed during review")
    publish_bundle(root, output, files)
    return manifest


def main() -> None:
    """Run the private dating-control source and consequence review."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repository", "output", "raw", "relational", "register", "authority"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--register-sha256", required=True)
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    deliver(
        args.repository,
        args.output,
        args.raw,
        args.relational,
        args.register,
        args.register_sha256,
        args.authority,
        args.receipt_sha256,
    )


if __name__ == "__main__":
    main()
