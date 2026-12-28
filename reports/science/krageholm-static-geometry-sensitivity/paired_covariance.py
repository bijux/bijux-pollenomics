"""Preserve shared counts and declared PPE across two fixed Krageholm geometries."""

from __future__ import annotations

import argparse
from bisect import bisect_right
from dataclasses import replace
import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

import numpy as np

from bijux_pollenomics_lra import api

JsonMap = dict[str, Any]


def require(condition: object) -> None:
    """Keep source and numerical guards active under optimized Python execution."""
    if not condition:
        raise ValueError("Paired geometry source or numerical contract changed")


DOMAIN = Path(__file__).resolve().parent


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def verify_sources(source_root: Path, custody: JsonMap) -> None:
    """Keep selected source identities exact without granting source-use authority."""
    if (
        any(p.is_symlink() for p in (source_root, *source_root.parents))
        or not source_root.is_dir()
    ):
        raise ValueError("Source root must be a regular directory")
    for relative, pin in custody.items():
        native = PurePosixPath(relative)
        if native.is_absolute() or ".." in native.parts:
            raise ValueError("Unsafe source member")
        path = source_root / relative
        if (
            any(p.is_symlink() for p in (path, *path.parents))
            or not path.is_file()
            or (not path.resolve().is_relative_to(source_root.resolve()))
        ):
            raise ValueError("Source member must be a regular contained file")
        body = path.read_bytes()
        if (
            len(body) != pin["bytes"]
            or hashlib.sha256(body).hexdigest() != pin["sha256"]
        ):
            raise ValueError("Source custody changed")


class PairedGeometry(NamedTuple):
    """Keep ordered result requests alongside their native window ownership."""

    protocol: JsonMap
    prior: JsonMap
    results: list[api.ConditionalResultInput]
    windows: list[JsonMap]
    contexts: list[JsonMap]
    parameters: tuple[str, ...]
    ppe: np.ndarray
    covariance: np.ndarray


NUMERICAL_INPUTS = (
    "inputs/dataset-23013-sample-eligibility.json",
    "inputs/native-results.json",
    "inputs/native-terminal.json",
    "inputs/protocol.json",
    "inputs/source-terminal.json",
    "native/geometry-sensitivity.json",
)


def prepare_numerical_inputs(source_root: Path) -> PairedGeometry:
    """Bind the present numerical inputs without reissuing historical custody."""
    full_custody = read(DOMAIN / "paired-covariance-custody.json")
    custody = {name: full_custody[name] for name in NUMERICAL_INPUTS}
    verify_sources(source_root.absolute(), custody)
    protocol = read(DOMAIN / "paired-covariance-protocol.json")
    old = read(source_root / "native/geometry-sensitivity.json")
    native = read(source_root / "inputs/native-results.json")
    samples = read(source_root / "inputs/dataset-23013-sample-eligibility.json")
    selection = read(source_root / "inputs/protocol.json")
    for terminal_name in ["source-terminal.json", "native-terminal.json"]:
        t = read(source_root / "inputs" / terminal_name)
        require(t["native_exit_code"] == 0 and t["status"] == "PASS")
    require(all(custody.get(name) == pin for name, pin in old["source_pins"].items()))
    require(
        api.joint_fixed_site_covariance.__module__
        == "bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance"
    )
    require(native["literal_axis"] == protocol["literal_axis"] == ["Betula", "Poaceae"])
    require(
        native["ppe"] == protocol["ppe"]
        and native["ppe_SD"] == protocol["ppe_sd_input_magnitudes"]
    )
    require(
        old["native_dataset_id"] == 23013
        and old["native_collection_unit_id"] == 16622
        and (old["native_chronology_id"] == 13366)
    )
    require(
        old["original_sample_count"] == 96
        and old["selected_sample_count"] == 95
        and (old["paired_windows"] == 24)
    )
    axis = protocol["literal_axis"]
    scenarios = protocol["static_scenarios"]
    edges = selection["age_window_edges_cal_bp"]
    bins: dict[int, list[JsonMap]] = {i: [] for i in range(25)}
    refused: list[int] = []
    seen_samples: set[tuple[int, int]] = set()
    for sample in samples:
        owner = (sample["native_sample_id"], sample["native_analysis_unit_id"])
        require(all(type(value) is int and value > 0 for value in owner))
        require(owner not in seen_samples)
        seen_samples.add(owner)
        ages = [
            x
            for x in sample["typed_calibrated_source_ages"]
            if x["native_chronology_id"] == 13366
        ]
        require(
            len(ages) == 1
            and ages[0]["source_age_type"] == "Calibrated radiocarbon years BP"
        )
        age = ages[0]["source_point_age"]
        w = bisect_right(edges, age) - 1 if edges[0] <= age < edges[-1] else None
        require(ages[0]["window_index"] == w)
        counts = sample["strict_unique_literal_parameter_counts"]
        require(
            all(
                t in counts
                and type(counts[t]["count"]) is int
                and (counts[t]["count"] >= 0)
                for t in axis
            )
        )
        require(sum(counts[t]["count"] for t in axis) > 0)
        if w is None:
            refused.append(sample["native_sample_id"])
        else:
            bins[w].append(sample)
    require(
        len(samples) == 96
        and sum(map(len, bins.values())) == 95
        and (len(refused) == 1)
        and len({sample for sample, _ in seen_samples}) == 96
        and len({unit for _, unit in seen_samples}) == 96
    )
    factors = {x["scenario"]: x["deposition"] for x in old["physical_factors"]}
    require(set(factors) == set(scenarios))
    ppeprofile = digest(
        {
            "native_snapshot": hashlib.sha256(
                (source_root / "inputs/native-results.json").read_bytes()
            ).hexdigest(),
            "axis": axis,
            "ppe": native["ppe"],
            "sd": native["ppe_SD"],
            "transport_scope": "same retained literal static-geometry profile",
        }
    )
    params = tuple(f"krageholm:{t}:{ppeprofile}" for t in axis)
    ppe = np.asarray(native["ppe"])
    cp = np.diag(np.square(np.asarray(native["ppe_SD"])))
    results: list[api.ConditionalResultInput] = []
    contexts: list[JsonMap] = []
    windows: list[JsonMap] = []
    samplepin = hashlib.sha256(
        (source_root / "inputs/dataset-23013-sample-eligibility.json").read_bytes()
    ).hexdigest()
    profile = next(
        x
        for x in native["single_dataset_profiles"]
        if x["selected_source_profile"]["native_dataset_id"] == 23013
        and x["selected_source_profile"]["native_chronology_id"] == 13366
    )
    saved = {
        x["window_index"]: x
        for x in profile["conditional_results"]
        if x["physical_profile"] == "metadata_radius_wind_3"
    }
    for w, group in bins.items():
        oldrow = old["window_rows"][w]
        require(oldrow["window_index"] == w)
        if not group:
            require(oldrow["status"] == "both_scenarios_refused_no_source_samples")
            windows.append(
                {
                    "window_index": w,
                    "status": "refused_no_source_samples",
                    "paired_standard_error": None,
                }
            )
            continue
        counts = [
            sum(x["strict_unique_literal_parameter_counts"][t]["count"] for x in group)
            for t in axis
        ]
        ids = sorted(x["native_sample_id"] for x in group)
        require(
            counts == saved[w]["source_support"]["counts"]
            and ids == sorted(saved[w]["source_support"]["native_sample_ids"])
        )
        support = digest(
            {
                "sample_capture_sha256": samplepin,
                "dataset": 23013,
                "unit": 16622,
                "chronology": 13366,
                "younger": edges[w],
                "older_exclusive": edges[w + 1],
                "native_sample_ids": ids,
                "literal_axis": axis,
                "counts": counts,
            }
        )
        bound = api.CountSupport(16622, 23013, 13366, edges[w], edges[w + 1], support)
        for scenario in scenarios:
            results.append(
                api.ConditionalResultInput(
                    f"{scenario}:window:{w}",
                    bound,
                    params,
                    np.asarray(counts),
                    np.asarray(factors[scenario]),
                    np.ones(2, dtype=bool),
                )
            )
            contexts.append(
                {
                    "window_index": w,
                    "scenario": scenario,
                    "counts": counts,
                    "deposition": factors[scenario],
                    "source_sha256": support,
                    "selected_native_sample_count": len(ids),
                }
            )
        windows.append(
            {
                "window_index": w,
                "status": "paired_conditional_results",
                "result_indices": [len(results) - 2, len(results) - 1],
            }
        )

    verify_sources(source_root.absolute(), custody)
    return PairedGeometry(protocol, old, results, windows, contexts, params, ppe, cp)


def _require_output_root(source_root: Path, output_root: Path) -> None:
    if (
        output_root.exists()
        or output_root.is_symlink()
        or output_root.resolve().is_relative_to(source_root)
        or any(p.is_symlink() for p in output_root.parents)
    ):
        raise ValueError("Output must be absent and separate from source")


def evaluate_geometry(
    prepared: PairedGeometry,
    rows: list[api.ConditionalResultInput],
    *,
    disjoint: bool = True,
) -> api.JointFixedSiteCovariance:
    """Use the maintained joint API on the source-owned result axes."""
    return api.joint_fixed_site_covariance(
        tuple(rows),
        parameter_ids=prepared.parameters,
        ppe=prepared.ppe,
        ppe_covariance=prepared.covariance,
        assume_disjoint_window_count_independence=disjoint,
        assume_distinct_unit_count_independence=False,
    )


def _contrast_matrix(
    occupied: list[JsonMap], joint: api.JointFixedSiteCovariance
) -> np.ndarray:
    contrasts = np.zeros((2 * len(occupied), len(joint.cover)))
    for index, row in enumerate(occupied):
        reference, alternate = row["result_indices"]
        selection = slice(2 * index, 2 * index + 2)
        contrasts[selection, joint.result_slices[reference]] = -np.eye(2)
        contrasts[selection, joint.result_slices[alternate]] = np.eye(2)
    return contrasts


def _geometry_refusals(prepared: PairedGeometry) -> list[JsonMap]:
    results, params = prepared.results, prepared.parameters
    negative: list[JsonMap] = []
    first, second = (results[0], results[1])
    controls: dict[str, tuple[list[api.ConditionalResultInput], bool]] = {
        "same_support_changed_counts": (
            [first, replace(second, counts=second.counts + np.array([1, 0]))],
            True,
        ),
        "same_support_different_panel": (
            [first, replace(second, parameter_ids=params[::-1])],
            True,
        ),
        "different_support_reused_digest": (
            [
                first,
                replace(
                    second,
                    support=replace(
                        second.support, older_cal_bp=second.support.older_cal_bp + 1
                    ),
                ),
            ],
            True,
        ),
        "overlapping_same_unit_windows": (
            [
                first,
                replace(
                    second,
                    support=replace(
                        second.support,
                        younger_cal_bp=first.support.younger_cal_bp + 1,
                        source_sha256="d" * 64,
                    ),
                ),
            ],
            True,
        ),
        "alternate_chronology_same_unit": (
            [
                first,
                replace(
                    second,
                    support=replace(
                        second.support, chronology_id=13367, source_sha256="e" * 64
                    ),
                ),
            ],
            True,
        ),
        "disjoint_count_independence_undeclared": ([first, results[2]], False),
        "foreign_parameter_identity": (
            [replace(first, parameter_ids=("foreign", params[1]))],
            True,
        ),
        "unmeasured_axis": (
            [replace(first, taxon_measured=np.array([True, False]))],
            True,
        ),
        "noninteger_counts": (
            [replace(first, counts=first.counts + np.array([0.25, 0]))],
            True,
        ),
        "zero_panel_total": ([replace(first, counts=np.zeros(2))], True),
    }
    for name, (rows, disjoint) in controls.items():
        try:
            evaluate_geometry(prepared, rows, disjoint=disjoint)
        except api.ValidationError as exc:
            negative.append({"control": name, "status": "refused", "reason": str(exc)})
        else:
            raise AssertionError(name + " was accepted")
    require(set(controls) == set(prepared.protocol["negative_controls"]))
    return negative


def qualify_current_arithmetic(source_root: Path, output_root: Path) -> JsonMap:
    """Check current Jacobians and covariance on the retained numerical inputs."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
        krageholm_covariance_reference,
    )

    _require_output_root(source_root.absolute(), output_root)
    prepared = prepare_numerical_inputs(source_root)
    joint = evaluate_geometry(prepared, prepared.results)
    occupied = [
        row for row in prepared.windows if row["status"] == "paired_conditional_results"
    ]
    require(len(occupied) == 24 and len(prepared.windows) == 25)
    contrast = _contrast_matrix(occupied, joint)
    checked = krageholm_covariance_reference.verify_source_arithmetic(
        tuple(prepared.results), prepared.ppe, prepared.covariance, joint, contrast
    )
    custody = read(DOMAIN / "paired-covariance-custody.json")
    pins = {name: custody[name] for name in NUMERICAL_INPUTS}
    verify_sources(source_root.absolute(), pins)
    result = {
        "schema_version": "krageholm-paired-covariance-arithmetic.v1",
        "native_dataset_id": 23013,
        "native_collection_unit_id": 16622,
        "native_chronology_id": 13366,
        "paired_windows": len(occupied),
        "refused_windows": len(prepared.windows) - len(occupied),
        "conditional_result_vectors": len(prepared.results),
        "result_axes": len(joint.cover),
        "count_supports": joint.distinct_count_supports,
        "literal_parameter_axes": prepared.protocol["literal_axis"],
        "numerical_input_custody": pins,
        "unrechecked_archival_custody": sorted(set(custody) - set(pins)),
        "historical_replay_verified": False,
        "scientific_admission": False,
        "counting_model": prepared.protocol["counting_model"],
        "ppe_covariance_authority": prepared.protocol["ppe_covariance_authority"],
        "count_ppe_cross_covariance": prepared.protocol["count_ppe_cross_covariance"],
        "arithmetic_comparisons": checked,
        "negative_controls": _geometry_refusals(prepared),
    }
    output_root.mkdir(parents=True, exist_ok=False)
    (output_root / "comparison.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result


def qualify(source_root: Path, output_root: Path) -> JsonMap:
    """Evaluate fixed-source conditional contrasts, retaining every refusal slot."""
    source_root = source_root.absolute()
    custody: JsonMap = read(DOMAIN / "paired-covariance-custody.json")
    verify_sources(source_root, custody)
    source_root = source_root.resolve(strict=True)
    _require_output_root(source_root, output_root)
    prior_terminal = read(source_root / "terminal.json")
    require(
        prior_terminal["native_exit_code"] == 0 and prior_terminal["status"] == "passed"
    )
    for name in [
        "native/geometry-sensitivity.json",
        "native/private-source-support.json",
        "comparison/independent-audit.json",
    ]:
        body = (source_root / name).read_bytes()
        pin = prior_terminal["outputs"][name]
        require(
            len(body) == pin["bytes"]
            and hashlib.sha256(body).hexdigest() == pin["sha256"]
        )
    prepared = prepare_numerical_inputs(source_root)
    protocol, old, results, windows, contexts, params, ppe, cp = prepared
    scenarios = protocol["static_scenarios"]
    joint = evaluate_geometry(prepared, results)
    require(
        len(joint.cover) == 96
        and joint.distinct_count_supports == 24
        and (joint.profile == "reveals-joint-fixed-site-delta-covariance")
    )
    occupied = [x for x in windows if x["status"] == "paired_conditional_results"]
    L = _contrast_matrix(occupied, joint)
    for row in occupied:
        i, j = row["result_indices"]
        for scenario, n in zip(scenarios, [i, j], strict=True):
            oldsc = old["window_rows"][row["window_index"]]["scenarios"][scenario]
            sl = joint.result_slices[n]
            for actual, key in [
                (joint.cover[sl], "conditional_panel_cover"),
                (joint.counting_covariance[sl, sl], "counting_covariance"),
                (joint.ppe_covariance[sl, sl], "shared_ppe_covariance"),
                (joint.total_covariance[sl, sl], "total_conditional_covariance"),
            ]:
                require(np.max(np.abs(actual - np.asarray(oldsc[key]))) <= 2e-13)
    contrasts = {
        name: L @ getattr(joint, field) @ L.T
        for name, field in [
            ("counting", "counting_covariance"),
            ("ppe", "ppe_covariance"),
            ("total", "total_covariance"),
        ]
    }
    require(all(np.diag(x).min() >= -2e-13 for x in contrasts.values()))
    contrastcover = L @ joint.cover
    for c, row in enumerate(occupied):
        i, j = row["result_indices"]
        sl_i, sl_j = (joint.result_slices[i], joint.result_slices[j])
        row["alternative_minus_reference_cover"] = contrastcover[
            2 * c : 2 * c + 2
        ].tolist()
        for name in ["counting", "ppe", "total"]:
            row[name + "_paired_covariance"] = contrasts[name][
                2 * c : 2 * c + 2, 2 * c : 2 * c + 2
            ].tolist()
        row["paired_standard_error"] = np.sqrt(
            np.maximum(np.diag(contrasts["total"])[2 * c : 2 * c + 2], 0)
        ).tolist()
        row["independence_counterfactual_standard_error"] = np.sqrt(
            np.diag(joint.total_covariance[sl_i, sl_i])
            + np.diag(joint.total_covariance[sl_j, sl_j])
        ).tolist()
    negative = _geometry_refusals(prepared)
    out = output_root
    out.mkdir(parents=True, exist_ok=False)
    private = {
        "contexts": contexts,
        "parameter_ids": params,
        "ppe": ppe.tolist(),
        "ppe_covariance": cp.tolist(),
        "cover": joint.cover.tolist(),
        "count_jacobian": joint.count_jacobian.tolist(),
        "ppe_jacobian": joint.ppe_jacobian.tolist(),
        "counting_covariance": joint.counting_covariance.tolist(),
        "ppe_covariance_output": joint.ppe_covariance.tolist(),
        "total_covariance": joint.total_covariance.tolist(),
        "contrast_cover": contrastcover.tolist(),
        "contrast_covariance": {k: v.tolist() for k, v in contrasts.items()},
        "contrast_matrix": L.tolist(),
    }
    (out / "joint-matrices.json").write_text(
        json.dumps(private, indent=2, allow_nan=False) + "\n"
    )
    public = {
        "schema_version": "krageholm-paired-static-geometry-covariance.v1",
        "native_dataset_id": 23013,
        "native_collection_unit_id": 16622,
        "native_chronology_id": 13366,
        "profile": joint.profile,
        "protocol_sha256": hashlib.sha256(
            (DOMAIN / "paired-covariance-protocol.json").read_bytes()
        ).hexdigest(),
        "original_samples": 96,
        "selected_samples": 95,
        "window_domain_count": 25,
        "paired_windows": 24,
        "refused_windows": 1,
        "conditional_result_vectors": 48,
        "result_axes": 96,
        "distinct_count_supports": joint.distinct_count_supports,
        "shared_literal_parameter_axes": 2,
        "marginals_match_previous_configuration": True,
        "window_rows": windows,
        "negative_controls": negative,
        "ppe_covariance_authority": protocol["ppe_covariance_authority"],
        "geometry_uncertainty_distribution_supplied": False,
        "chronology_joint_posterior_supplied": False,
        "empirical_interval_coverage_claimed": False,
        "historical_basin_authenticated": False,
        "scientific_admission": False,
        "source_rights_admission": False,
        "global_shared_ppe_cross_window_covariance_retained": True,
        "full_count_covariance_reuses_same_source_between_geometries": True,
    }
    (out / "report.json").write_text(
        json.dumps(public, indent=2, allow_nan=False) + "\n"
    )
    verify_sources(source_root, custody)
    return public


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument(
        "--verify-current-arithmetic",
        action="store_true",
        help="check the current APIs on the retained numerical subset",
    )
    args = parser.parse_args()
    if args.verify_current_arithmetic:
        result = qualify_current_arithmetic(args.source_root, args.output_root)
    else:
        result = qualify(args.source_root, args.output_root)
    print(
        json.dumps(
            {
                "paired_windows": result["paired_windows"],
                "refused_windows": result["refused_windows"],
                "scientific_admission": False,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
