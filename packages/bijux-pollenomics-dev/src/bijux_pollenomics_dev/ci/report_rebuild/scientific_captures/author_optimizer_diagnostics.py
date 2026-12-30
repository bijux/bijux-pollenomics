"""Authenticate produced diagnostics and a separately certified read-only baseline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any

from bijux_pollenomics_dev.ci.rebuild_reports import InventoryEntry

from ..contracts import JsonObject, ReportRebuildError, canonical_json_sha256
from ..ownership import ReportOwnershipError, _regular_confined_file
from ..retained_source import SourceCapsule, validated_descriptor
from .controlled_numerical.author_evaluations import (
    HOLDOUT_ACTOR,
    validated_holdout_actor_source,
)
from .optimizer_inputs.baseline import validated_optimizer_input_reference
from .presentation_source_roles import atlas_extension_matches
from .source_correspondence import validated_current_scientific_source
from .source_roles.atlas_relation_context import validated_atlas_relation_context_source
from .source_roles.atlas_runtime_transport import (
    validated_atlas_runtime_transport_source,
)
from .source_roles.pollen_score_envelopes import (
    POLLEN_SCORE_ENVELOPE_SOURCES,
    validated_pollen_score_envelope_source,
)

CAPTURE = (
    "data/method-certification/author-optimizer-diagnostic-source-capture/capture.json"
)
CAPTURE_SHA256 = "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93"
EXPECTED_MEMBERS = 2222
EXECUTIONS = {
    "optimizer-diagnostics": (
        "19642380cc6051ed9d6cfc3fbddfdb56b4feeba7",
        "fb37c521a0e1e92bb5e9369f2a0da84b1474183fbca350ca0c957cde12bf22f5",
        "5aec38e2319d4615a4a6210dd5776e547a1686cec334a90684eab9fbf54b9906",
        "independent-diagnostic-review.json",
        "d36511f2a2c26c223294a79fe5307548b02cf8e3ab1bb78bb496290ee1ccf798",
    )
}
OWNERS = {
    "pollen-reconstruction/author-lra-constrained/optimizer-gradient/report-products": (
        "docs/report/pollen-reconstruction/author-lra-constrained/optimizer-gradient/",
        1,
    ),
    "pollen-reconstruction/author-lra-optimized-feasibility/report-products": (
        "docs/report/pollen-reconstruction/author-lra-optimized-feasibility/",
        1,
    ),
}
UNRESOLVED = {
    "pollen-reconstruction/author-lra-optimized-feasibility/attempt-report": "docs/report/pollen-reconstruction/author-lra-optimized-feasibility/report.json",
}


def _file(repository: Path, name: str) -> Path:
    try:
        return _regular_confined_file(
            repository, name, "retained author Python reference comparison"
        )
    except (ReportOwnershipError, OSError) as error:
        raise ReportRebuildError(
            "Retained author file is missing, linked or unconfined"
        ) from error


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, dict) or any(not isinstance(k, str) for k in value):
        raise ReportRebuildError("Retained author record must be an object")
    return value


def _json(path: Path) -> dict[str, Any]:
    try:
        return _object(json.loads(path.read_bytes()))
    except (OSError, ValueError) as error:
        raise ReportRebuildError("Retained author JSON is invalid") from error


def _zero(value: object) -> bool:
    return type(value) is int and value == 0


def _member_name(value: object) -> str:
    if (
        not isinstance(value, str)
        or not value
        or PurePosixPath(value).is_absolute()
        or ".." in PurePosixPath(value).parts
        or PurePosixPath(value).as_posix() != value
    ):
        raise ReportRebuildError("Retained author path is unconfined")
    return value


def _native_references(packet: Path, capture: JsonObject) -> None:
    histories = _object(capture.get("original_execution_custody"))
    if set(histories) != set(EXECUTIONS):
        raise ReportRebuildError("Retained author execution membership differs")
    for lane, (
        candidate,
        plan_sha,
        outer_sha,
        observer_name,
        observer_sha,
    ) in EXECUTIONS.items():
        root = packet / "executions" / lane
        plan, common, outer, review = (
            _json(root / name)
            for name in [
                "plan.json",
                "terminal.json",
                "diagnostic-terminal.json",
                observer_name,
            ]
        )
        if (
            hashlib.sha256((root / "plan.json").read_bytes()).hexdigest() != plan_sha
            or hashlib.sha256(
                (root / "diagnostic-terminal.json").read_bytes()
            ).hexdigest()
            != outer_sha
            or hashlib.sha256((root / observer_name).read_bytes()).hexdigest()
            != observer_sha
        ):
            raise ReportRebuildError(
                "Retained author original execution authorities differ"
            )
        if (
            any(
                item.get("candidate") != candidate
                for item in [plan, common, outer, review]
            )
            or common.get("plan_sha256") != plan_sha
            or outer.get("plan_sha256") != plan_sha
            or not all(
                _zero(v)
                for v in [
                    common.get("actual_exit"),
                    outer.get("actual_exit"),
                    outer.get("common_actual_exit"),
                ]
            )
            or common.get("status") != "passed"
            or common.get("canonical_before") != common.get("canonical_after")
            or common.get("canonical_before") != plan.get("canonical_identity")
            or common.get("before_pin_mismatches") != []
            or common.get("after_pin_mismatches") != []
            or common.get("absent_input_paths_unchanged") is not True
            or outer.get("memory_bound_pass") is not True
            or outer.get("storage_bound_pass") is not True
        ):
            raise ReportRebuildError("Retained author execution did not pass exactly")
        if (
            _object(outer.get("common_terminal")).get("sha256")
            != hashlib.sha256((root / "terminal.json").read_bytes()).hexdigest()
        ):
            raise ReportRebuildError("Retained author common terminal binding differs")
        stages, intended = common.get("stages"), plan.get("stages")
        if (
            not isinstance(stages, list)
            or not isinstance(intended, list)
            or len(stages) != len(intended)
            or len(stages) != 3
        ):
            raise ReportRebuildError("Retained author needs both actual native stages")
        for actual_raw, expected_raw in zip(stages, intended, strict=True):
            actual, expected = _object(actual_raw), _object(expected_raw)
            if (
                not _zero(actual.get("actual_exit"))
                or actual.get("timed_out") is not False
                or actual.get("argv") != expected.get("argv")
                or actual.get("id") != expected.get("id")
            ):
                raise ReportRebuildError("Retained author native stage differs")
        history = _object(histories[lane])
        input_custody = history.get("input_custody")
        if (
            not isinstance(input_custody, list)
            or [_object(row).get("original") for row in input_custody]
            != plan.get("input_pins")
            or history.get("original_plan_sha256") != plan_sha
            or history.get("candidate") != candidate
            or history.get("original_input_count") != len(input_custody)
        ):
            raise ReportRebuildError("Retained author original source custody differs")
        if (
            review.get("all_complete_diagnostic_typed_values_exact") is not True
            or review.get("all_original_baselines_and_refusals_exact") is not True
            or review.get("actual_diagnostic_optimizers_run") is not True
            or review.get("full_experiment_fit_or_new_prediction_executed") is not False
            or review.get("R_executed") is not False
            or not _zero(review.get("held_out_prediction_count"))
            or review.get("scientific_or_official_release_acceptance") is not False
            or history.get("original_input_count") != 33320
            or history.get("original_controller_members") != 8
            or history.get("exact_derived_input_files") != 47
        ):
            raise ReportRebuildError("Optimizer diagnostic native scope differs")


_OPTIMIZER_ATLAS_SOURCES: dict[str, tuple[str, int, str]] = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/atlas_browser/runner.py": (
        "c219c68e9ccfddd7497356658a0178bc08170bfe349cb9c3769b63555810fbc7",
        8998,
        "historical_browser_orchestration",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/atlas_browser/verdict.py": (
        "6afa6519743f85ffecfe7a9ea916b6a9e0f6c53d6d51f70e7191e8bb59266059",
        8048,
        "finite_atlas_extension",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/atlas_source_views.py": (
        "024fe24976b3590c8c8a40e76f774ac60cb3effdb5ba1ade88dc40379f6565fe",
        20205,
        "historical_capture_admission",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/sample_chronology_capture.py": (
        "b271061a3b04f4a41baf53e98076747e8e5620ab64cd7e146fac26c691e34fe5",
        22265,
        "historical_capture_admission",
    ),
    "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/lra_products/workflow.py": (
        "b9e8af47a6369d89604bb78e61daf388bd02964862fd19055fbb93662bd92a9e",
        17181,
        "finite_atlas_extension",
    ),
    "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/payload.py": (
        "e131724adacd5471cdc1b236079b5d091b33ed618ed5e1e1c8afab49363a0e57",
        8502,
        "finite_atlas_extension",
    ),
}


_NUMERICAL_COLLECTOR = (
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/"
    "source_completion/sead_analysis_numerical_values.py"
)
_REVIEWED_NUMERICAL_COLLECTOR = (
    "c956d86d9f9625fb1c513d3b3bb08146b57808465fabbaf770b5026f1ebe1b11",
    22042,
)

_OPTIMIZER_SEAD_SOURCES: dict[str, tuple[str, int, str]] = {
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/boolean_values.py": (
        "10ce8bd19fe39ff466a8e8531b80d50a0a87346c88d2c5156f9d004caf28716f",
        11400,
        "historical_source_collector_input",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/categorical_values.py": (
        "43dc544e0e4d6eca921ccc8c248ee4cf2e666ffca1a4039b7416770a6555517a",
        15260,
        "historical_source_collector_input",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/integer_values.py": (
        "eb720410d4ae0f87f26ca71e99d3b74a31b8278b993b4459f2f705170d50b022",
        2013,
        "historical_source_collector_input",
    ),
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead_analysis_integer_values.py": (
        "6269bfc4d3fd094cace945ad55f999a2ee09420e98f84301b8d7ddf59d5d58d6",
        15108,
        "historical_source_collector_input",
    ),
    _NUMERICAL_COLLECTOR: (
        "494218705ec4df283a6d7c6ecb8b922ccf4529d5093dfeeddb3e32e8b54a426d",
        20827,
        "historical_source_collector_input",
    ),
}


def _optimizer_source_input_correspondence(
    repository: Path,
    row: JsonObject,
    logical: str,
    resolver: SourceCapsule,
) -> JsonObject | None:
    """Authenticate named presentation or collector inputs without current equivalence."""
    name = _member_name(row.get("path"))
    authority = {**_OPTIMIZER_ATLAS_SOURCES, **_OPTIMIZER_SEAD_SOURCES}
    if name not in authority:
        raise ReportRebuildError("Unknown optimizer source input role")
    checksum, size, role = authority[name]
    expected = {"sha256": checksum, "bytes": size}
    if (
        repository != repository.resolve()
        or resolver.repository != repository
        or resolver.prefix != Path(CAPTURE).parent.as_posix()
        or resolver.descriptor.capture.get("sha256") != CAPTURE_SHA256
        or set(row) != {"path", "sha256", "bytes"}
        or type(row.get("bytes")) is not int
        or row != {"path": name, **expected}
        or logical != "executions/optimizer-diagnostics/first-party-inputs/" + name
        or logical not in resolver.detached
        or resolver.descriptor.members.get(logical) != expected
        or [
            path
            for group in resolver.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [name]
    ):
        raise ReportRebuildError(
            "Original optimizer source input member binding differs"
        )
    resolver.fresh()
    captured = resolver.read_source(logical)
    if len(captured) != size or hashlib.sha256(captured).hexdigest() != checksum:
        raise ReportRebuildError("Original optimizer source input bytes differ")
    current = _file(repository, name)
    if current.stat().st_nlink != 1 or current.stat().st_size > 128 * 1024**2:
        raise ReportRebuildError(
            "Current optimizer source input must be bounded single-link"
        )
    body = current.read_bytes()
    resolver.fresh()
    if body == captured:
        return None
    if (
        name == _NUMERICAL_COLLECTOR
        and (hashlib.sha256(body).hexdigest(), len(body))
        != _REVIEWED_NUMERICAL_COLLECTOR
    ):
        raise ReportRebuildError(
            "Optimizer numerical collector revision is not reviewed"
        )
    if name == (
        "packages/bijux-pollenomics/src/bijux_pollenomics/"
        "reporting/map_document/payload.py"
    ):
        return validated_atlas_relation_context_source(
            repository, row, logical, resolver
        )
    if name == (
        "packages/bijux-pollenomics/src/bijux_pollenomics/"
        "reporting/lra_products/workflow.py"
    ):
        return validated_atlas_runtime_transport_source(
            repository, row, logical, resolver
        )
    if role == "finite_atlas_extension" and not atlas_extension_matches(
        name, captured, body
    ):
        raise ReportRebuildError(
            "Optimizer Atlas source differs beyond named asset or provider additions"
        )
    result: JsonObject = {
        "path": name,
        "classification": (
            "optimizer_sead_source_custody"
            if role == "historical_source_collector_input"
            else "optimizer_atlas_source_custody"
        ),
        "role": role,
        "original_member": logical,
        "original_sha256": checksum,
        "original_bytes": size,
        "current_regular_single_link": True,
        "finite_old_byte_law_required": role == "finite_atlas_extension",
        "current_browser_native_or_mathematical_equivalence_claimed": False,
    }
    if name == _NUMERICAL_COLLECTOR:
        result["reviewed_current_sha256"] = _REVIEWED_NUMERICAL_COLLECTOR[0]
        result["reviewed_current_bytes"] = _REVIEWED_NUMERICAL_COLLECTOR[1]
    return result


def _optimizer_projection_accounting(
    correspondences: list[JsonObject], intake_guards: list[JsonObject]
) -> JsonObject:
    """Report current and historical source partitions without claiming equivalence."""
    historical = [
        item
        for item in correspondences
        if item.get("classification")
        in {
            "historical_private_control_current_absence",
            "historical_generated_version_metadata",
            "openland_byte_count_guard_historical_transport",
            "gate_xml_validation_custody",
        }
        or (
            item.get("classification")
            in {"optimizer_atlas_source_custody", "optimizer_sead_source_custody"}
            and item.get("role")
            in {
                "historical_browser_orchestration",
                "historical_capture_admission",
                "historical_source_collector_input",
            }
        )
    ]
    return {
        "logical_scientific_projection": 2072,
        "current_scientific_projection": 2072 - len(historical),
        "historical_only_projection_roles": historical,
        "current_projection_byteequal_members": 2072
        - len(correspondences)
        - len(intake_guards),
    }


def validated_author_optimizer_diagnostic_capture(
    repository: Path,
    tracked_by_path: dict[str, InventoryEntry],
    owners: list[JsonObject],
) -> tuple[tuple[InventoryEntry, ...], JsonObject]:
    """Admit only produced diagnostic reports; preserve unresolved reference and attempt roles."""
    rows = [row for row in owners if row.get("owner_id") in OWNERS]
    if (
        not any(row.get("role") == "retained_source" for row in rows)
        and not (repository / CAPTURE).exists()
    ):
        return (), {}
    if (
        len(rows) != len(OWNERS)
        or {r.get("owner_id") for r in rows} != set(OWNERS)
        or any(
            row.get("role") != "retained_source"
            or row.get("producer_paths") != []
            or row.get("producer_inputs") != []
            for row in rows
        )
    ):
        raise ReportRebuildError(
            "Author optimizer diagnostic owner declarations differ"
        )
    for unresolved_owner, name in UNRESOLVED.items():
        declared = [row for row in owners if row.get("owner_id") == unresolved_owner]
        if (
            len(declared) != 1
            or declared[0].get("role") != "unresolved"
            or declared[0].get("paths") != [name]
        ):
            raise ReportRebuildError(
                "Optimizer reference/attempt ownership must remain unresolved"
            )
    try:
        input_certificate = validated_optimizer_input_reference(repository, owners)
    except ValueError as error:
        raise ReportRebuildError(
            "Optimizer baseline input certificate differs"
        ) from error
    baseline_name = "docs/report/pollen-reconstruction/author-lra-constrained/optimizer-gradient/baseline.json"
    baseline = _file(repository, baseline_name)
    if (
        hashlib.sha256(baseline.read_bytes()).hexdigest()
        != "68afb09419754130f482783397f58b12c7c06ee041430b24d264dc7f9c30e009"
    ):
        raise ReportRebuildError("Optimizer read baseline differs")
    path = _file(repository, CAPTURE)
    if hashlib.sha256(path.read_bytes()).hexdigest() != CAPTURE_SHA256:
        raise ReportRebuildError(
            "Author optimizer diagnostic retained capture authority differs"
        )
    capture = _json(path)
    raw_members = capture.get("members")
    if (
        capture.get("schema_version")
        != "retained-author-optimizer-diagnostic-source-capture.v1"
        or not isinstance(raw_members, list)
        or type(capture.get("member_count")) is not int
        or capture["member_count"] != len(raw_members)
        or len(raw_members) != EXPECTED_MEMBERS
    ):
        raise ReportRebuildError(
            "Author optimizer diagnostic capture membership differs"
        )
    members: dict[str, dict[str, Any]] = {}
    prefix = path.parent.relative_to(repository).as_posix()
    for raw in raw_members:
        row = _object(raw)
        name = _member_name(row.get("path"))
        if name in members:
            raise ReportRebuildError("Duplicate retained source member")
        members[name] = row
    resolver = validated_descriptor(repository, prefix, members)
    _native_references(path.parent, capture)
    projection = capture.get("current_scientific_source_projection")
    if not isinstance(projection, list) or len(projection) != 2072:
        raise ReportRebuildError(
            "Author optimizer diagnostic current scientific source projection differs"
        )
    current_metadata_correspondences: list[JsonObject] = []
    current_intake_guard_correspondences: list[JsonObject] = []
    for raw in projection:
        row = _object(raw)
        name = _member_name(row.get("path"))
        retained_candidates = [
            f"executions/{lane}/first-party-inputs/{name}"
            for lane in EXECUTIONS
            if members.get(f"executions/{lane}/first-party-inputs/{name}", {}).get(
                "sha256"
            )
            == row.get("sha256")
            and members.get(f"executions/{lane}/first-party-inputs/{name}", {}).get(
                "bytes"
            )
            == row.get("bytes")
        ]
        if type(row.get("bytes")) is not int or not retained_candidates:
            raise ReportRebuildError("Retained scientific source is unbound")
        if name in _OPTIMIZER_ATLAS_SOURCES or name in _OPTIMIZER_SEAD_SOURCES:
            correspondence = _optimizer_source_input_correspondence(
                repository, row, retained_candidates[0], resolver
            )
        elif name == HOLDOUT_ACTOR:
            correspondence = validated_holdout_actor_source(
                repository, row, retained_candidates[0], resolver
            )
        elif name in POLLEN_SCORE_ENVELOPE_SOURCES:
            correspondence = validated_pollen_score_envelope_source(
                repository, row, retained_candidates[0], resolver
            )
        else:
            correspondence = validated_current_scientific_source(
                repository, row, retained_candidates[0], resolver
            )
        if correspondence is not None:
            current_metadata_correspondences.append(correspondence)
    products = capture.get("report_outputs")
    if not isinstance(products, list) or len(products) != 2:
        raise ReportRebuildError(
            "Author optimizer diagnostic needs exactly two produced diagnostic reports"
        )
    accepted: list[InventoryEntry] = []
    by_owner: dict[str, list[str]] = {key: [] for key in OWNERS}
    for raw in products:
        product = _object(raw)
        name = _member_name(product.get("path"))
        owner = product.get("owner_id")
        if (
            not isinstance(owner, str)
            or owner not in OWNERS
            or not name.startswith(OWNERS[owner][0])
            or name in {"docs/report/" + r.path for r in accepted}
        ):
            raise ReportRebuildError(
                "Author optimizer diagnostic report ownership differs"
            )
        lane = product.get("execution_lane")
        raw_name = product.get("raw_name")
        if lane != "optimizer-diagnostics" or raw_name not in {
            "gradient.json",
            "finite.json",
        }:
            raise ReportRebuildError("Optimizer produced role differs")
        raw_record = _object(product.get("raw"))
        common = _json(path.parent / "executions" / lane / "terminal.json")
        native_products = common.get("products")
        if (
            not isinstance(native_products, list)
            or raw_record not in native_products
            or product.get("native_terminal_product_proof") != raw_record
        ):
            raise ReportRebuildError("Optimizer raw output has no native product proof")
        expected = _object(product.get("published"))
        if (raw_record.get("sha256"), raw_record.get("bytes")) != (
            expected.get("sha256"),
            expected.get("bytes"),
        ):
            raise ReportRebuildError(
                "Optimizer published output differs from native bytes"
            )
        retained = members.get("published/" + name)
        entry = tracked_by_path.get(name)
        current = _file(repository, name)
        if (
            retained is None
            or retained.get("sha256") != expected.get("sha256")
            or retained.get("bytes") != expected.get("bytes")
            or entry is None
            or entry.kind != "file"
            or entry.sha256 != expected.get("sha256")
            or entry.size != expected.get("bytes")
            or hashlib.sha256(current.read_bytes()).hexdigest()
            != expected.get("sha256")
            or current.stat().st_size != expected.get("bytes")
        ):
            raise ReportRebuildError(
                "Author optimizer diagnostic published report bytes differ"
            )
        by_owner[owner].append(name)
        accepted.append(entry)
    for row in rows:
        owner = str(row["owner_id"])
        if (
            row.get("paths") != sorted(by_owner[owner])
            or len(by_owner[owner]) != OWNERS[owner][1]
        ):
            raise ReportRebuildError(
                "Author optimizer diagnostic exact owner path membership differs"
            )
    names = {name for values in by_owner.values() for name in values}
    for other in owners:
        other_paths = other.get("paths")
        if (
            other not in rows
            and other.get("role") == "retained_source"
            and isinstance(other_paths, list)
            and names.intersection(other_paths)
        ):
            raise ReportRebuildError(
                "Author optimizer diagnostic retained ownership overlaps"
            )
    resolver.fresh()
    if input_certificate:
        entry = tracked_by_path.get(baseline_name)
        if (
            entry is None
            or entry.kind != "file"
            or entry.path != baseline_name.removeprefix("docs/report/")
            or entry.sha256 != input_certificate["baseline"]["sha256"]
            or entry.size != input_certificate["baseline"]["bytes"]
        ):
            raise ReportRebuildError("Certified optimizer input inventory differs")
        accepted.append(entry)
    return tuple(accepted), {
        "owner_ids": sorted(OWNERS),
        "capture_sha256": CAPTURE_SHA256,
        "executed_source_candidates": {
            lane: values[0] for lane, values in EXECUTIONS.items()
        },
        "report_outputs": 2,
        "retained_input_reference": input_certificate,
        **_optimizer_projection_accounting(
            current_metadata_correspondences, current_intake_guard_correspondences
        ),
        "current_metadata_source_correspondences": current_metadata_correspondences,
        "optimizer_atlas_source_correspondences": [
            item
            for item in current_metadata_correspondences
            if item.get("classification") == "optimizer_atlas_source_custody"
        ],
        "optimizer_sead_source_correspondences": [
            item
            for item in current_metadata_correspondences
            if item.get("classification") == "optimizer_sead_source_custody"
        ],
        "current_intake_guard_source_correspondences": current_intake_guard_correspondences,
        "original_projection_members_retained_unchanged": 2072,
        "paths_sha256": canonical_json_sha256(sorted(names)),
        "scope": "Two actual bounded prior-exposed English optimizer diagnostic JSON reports. Exact original source, reference baseline and negative convergence are retained. The baseline remains read input; its exact certificate is separate from produced diagnostics. Exact returned Nordic metadata, archive-intake guards, optimizer-only Atlas roles, named SEAD collector inputs and two gate inputs remain separate from byte-equal members. Collector and gate inputs retain historical custody without asserting execution or current scientific equivalence. Three named asset/provider changes require full old-byte reconstruction; original browser orchestration and two admission readers retain historical source custody only. Current software, browser, mathematical and native equivalence are unqualified; no whole-current-tree equality or extraction/model replay is claimed. The historical feasibility attempt report remains unresolved. No full experiment fit, held-out prediction, R, ecology, Nordic, rights, human or official release acceptance is admitted.",
    }
