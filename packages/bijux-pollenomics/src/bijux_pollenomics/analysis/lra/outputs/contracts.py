"""Request-owned metadata and schemas for saved numerical tables."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any, cast

from ..engine.labels import normalized_engine_enum


def request_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Project descriptive product fields from their single request authority."""
    regional_units = (
        {"regional_cover_draws": "fraction"}
        if payload["schema_version"] == "lra-regional-draw-love-request.v1"
        else {"regional_cover": "percent"}
    )
    native = (
        payload["regional"]["samples"][0].get("native_source")
        if payload["schema_version"] == "lra-point-reveals-request.v1"
        else None
    )
    reported_bounds = (
        payload["schema_version"] == "lra-point-reveals-request.v1"
        and payload["regional"]["samples"][0]["age_bounds_status"] == "reported"
    )
    return {
        **(
            {
                "native_source_sample_count": len(native["sample_ids"]),
                "native_full_pollen_nisp": native["full_pollen_nisp"],
                "native_selection": "all native samples with selected point age in the declared half-open bin",
            }
            if native is not None
            else {}
        ),
        **(
            {
                "chronology_posture": (
                    "conditional_point_membership_reported_bounds_not_propagated"
                    if reported_bounds
                    else "conditional_point_membership_bounds_not_reported"
                )
            }
            if payload["schema_version"] == "lra-point-reveals-request.v1"
            else {}
        ),
        **{
            key: payload[key]
            for key in (
                "purpose",
                "data_kind",
                "method_profile",
                "operation",
                "evidence",
                "versions",
                "temporal_matching",
                "exclusions",
                "uncertainty_omissions",
            )
        },
        "retained_taxa": payload["taxa"],
        "included_sample_count": sum(
            len(payload[role]["samples"])
            for role in ("regional", "local")
            if role in payload
        ),
        "excluded_record_count": len(payload["exclusions"]),
        "units": {
            **regional_units,
            **{
                f"{stage}_pollen_draws": (
                    "percentage points"
                    if payload["configuration"][f"{stage}_pollen_contract"]
                    == "percentage-composition-v1"
                    else "count"
                )
                for stage in ("regional", "local")
                if f"{stage}_pollen_draws" in payload.get("configuration", {})
            },
            "local_cover": "fraction",
            "distance": "metre",
            "age_support": (
                (
                    "typed BP point estimates; reported bounds not propagated; present=1950 CE"
                    if reported_bounds
                    else "typed BP point estimates; bounds not reported; present=1950 CE"
                )
                if payload["schema_version"] == "lra-point-reveals-request.v1"
                else "typed BP intervals; present=1950 CE"
            ),
        },
    }


def _table(path: Path) -> tuple[list[str], list[list[str]]]:
    try:
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.reader(stream, strict=True))
    except csv.Error as exc:
        raise ValueError(f"Malformed numerical CSV: {path.name}") from exc
    if (
        len(rows) < 2
        or not rows[0]
        or len(set(rows[0])) != len(rows[0])
        or any(not column for column in rows[0])
        or any(len(row) != len(rows[0]) for row in rows[1:])
    ):
        raise ValueError(f"Malformed numerical table: {path.name}")
    return rows[0], rows[1:]


def _number(value: str, *, nullable: bool = False) -> float | None:
    if nullable and value == "":
        return None
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Nonfinite numerical table value")
    return number


def _json(path: Path) -> Any:
    def object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate numerical JSON key: {key}")
            result[key] = value
        return result

    value = json.loads(path.read_bytes(), object_pairs_hook=object_pairs)
    json.dumps(value, allow_nan=False)
    return value


def _run_identity(path: Path) -> dict[str, Any]:
    """Read the engine's timestamp-free scientific manifest view."""
    value = _json(path)
    if not isinstance(value, dict):
        raise ValueError("Saved run manifest is invalid")
    value.pop("generated_at_utc", None)
    return value


def _run_digest(identity: dict[str, Any]) -> str:
    encoded = json.dumps(
        identity,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _run_parameters(identity: dict[str, Any]) -> dict[str, Any]:
    parameters = identity.get("parameters")
    if not isinstance(parameters, dict):
        raise ValueError("Saved run parameters are invalid")
    return parameters


def _regional(root: Path, payload: dict[str, Any], coordinates: list[float]) -> None:
    taxa = payload["taxa"]
    weighting = normalized_engine_enum(
        payload["configuration"]
        .get("reveals", {})
        .get("distance_weighting", "lsm unstable")
    )
    header, rows = _table(root / "reconstruction.csv")
    expected = ["Distance.weighting", "Basin.type", "coordinate"] + [
        f"{taxon}.{stat}"
        for stat in ("mean", "median", "q90", "q10", "sd")
        for taxon in taxa
    ]
    if header != expected or [_number(row[2]) for row in rows] != coordinates:
        raise ValueError(
            "Regional table taxa/statistics/coordinates differ from request"
        )
    for row in rows:
        if row[0] != weighting:
            raise ValueError("Regional table distance weighting differs from request")
        if row[1] != payload["regional"]["basin"]["site_type"]:
            raise ValueError("Regional table basin differs from request")
        for column, value in zip(header[3:], row[3:], strict=True):
            # One draw has an undefined sample SD in the source method.
            _number(value, nullable=column.endswith(".sd"))
    header, rows = _table(root / "deposition_factors.csv")
    if header != ["index", "K"] or [row[0] for row in rows] != taxa:
        raise ValueError("Deposition table differs from retained taxa")
    if any(float(row[1]) <= 0 or _number(row[1]) is None for row in rows):
        raise ValueError("Invalid deposition factor")


def _local(root: Path, payload: dict[str, Any], *, cover_policy: str) -> None:
    identified = (
        payload["configuration"]["love"].get("ring_identity_profile")
        == "ordered-ring-id-v1"
    )
    rings = payload["rings"]
    declared_maximum = payload["configuration"]["love"]["max_ring"]
    if (
        type(declared_maximum) not in (int, float)
        or not math.isfinite(declared_maximum)
        or declared_maximum < 1
        or int(declared_maximum) != declared_maximum
    ):
        raise ValueError("Saved LOVE ring limit is invalid")
    maximum = int(declared_maximum)
    expected = (
        [f"ring_{i + 1}" for i in range(maximum)]
        if identified
        else [ring["mean_m"] for ring in rings[:maximum]]
    )
    axis_header = "ring_id" if identified else "index"
    if identified:
        geometry_header, geometry_rows = _table(root / "aux_ring_geometry.csv")
        if geometry_header != [
            "ring_id",
            "inner_m",
            "outer_m",
            "mean_m",
            "within_max_ring",
        ] or len(geometry_rows) != len(rings):
            raise ValueError("Saved LOVE ring geometry differs from request")
        for i, (row, ring) in enumerate(zip(geometry_rows, rings, strict=True)):
            if (
                row[0] != f"ring_{i + 1}"
                or [_number(value) for value in row[1:4]]
                != [ring["inner_m"], ring["outer_m"], ring["mean_m"]]
                or row[4] != str(i < maximum)
            ):
                raise ValueError("Saved LOVE ring geometry differs from request")
    if identified:
        all_ids = [f"ring_{i + 1}" for i in range(len(rings))]
        full_axis = {"aux_K.csv", "aux_terrestrial_fraction.csv"}
        evaluated_axis = {
            "aux_Kreg.csv",
            "aux_Kloc.csv",
            "aux_valid_ring.csv",
            "aux_raw_outlier_draw_accounting.csv",
            "aux_raw_mean_cell_status.csv",
            "aux_raw_cover_mean.csv",
            "aux_raw_cover_q10.csv",
            "aux_raw_cover_q90.csv",
            "aux_raw_cover_sd.csv",
            "outliers.csv",
            "outliers_quantiles.csv",
            "objective_values.csv",
        }
        for path in root.glob("*.csv"):
            if path.name in full_axis | evaluated_axis:
                header, rows = _table(path)
                wanted = all_ids if path.name in full_axis else expected
                if (
                    not header
                    or header[0] != "ring_id"
                    or [row[0] for row in rows] != wanted
                ):
                    raise ValueError(
                        "Saved LOVE auxiliary ring axis differs from request"
                    )
        status_path = root / "aux_cover_draw_status.csv"
        if status_path.exists():
            status_header, _ = _table(status_path)
            if status_header != ["draw", *expected]:
                raise ValueError(
                    "Saved LOVE draw status ring axis differs from request"
                )
    if identified:
        accounting = root / "aux_cover_draw_accounting.csv"
        if accounting.exists():
            header, rows = _table(accounting)
            if (
                len(header) < 2
                or header[1] != "ring"
                or [row[1] for row in rows] != expected
            ):
                raise ValueError(
                    "Saved LOVE draw accounting ring axis differs from request"
                )
        covariance = root / "aux_cover_draw_covariance.csv"
        if covariance.exists():
            header, rows = _table(covariance)
            expected_pairs = [
                (ring, left, right)
                for ring in expected
                for left in payload["taxa"]
                for right in payload["taxa"]
            ]
            if (
                header[1:4] != ["ring", "taxon_i", "taxon_j"]
                or [tuple(row[1:4]) for row in rows] != expected_pairs
            ):
                raise ValueError("Saved LOVE covariance axes differ from request")
        if (
            normalized_engine_enum(
                payload["configuration"]["love"].get("method", "analytical")
            )
            == "optimized"
        ):
            if not (root / "aux_optimizer_axis.csv").is_file():
                raise ValueError("Saved LOVE optimizer diagnostic axis is missing")
            fraction_header, fraction_rows = _table(
                root / "aux_terrestrial_fraction.csv"
            )
            if (
                fraction_header != ["ring_id", "value"]
                or [row[0] for row in fraction_rows] != all_ids
            ):
                raise ValueError(
                    "Saved LOVE terrestrial fraction axes differ from request"
                )
            fractions = [cast(float, _number(row[1])) for row in fraction_rows]
            attempted = [
                name
                for i, name in enumerate(expected)
                if any(value > 0 for value in fractions[: i + 1])
            ]
            repeats = payload["configuration"]["love"].get("repeats", 100)
            expected_diagnostics = [
                (str(i), str(repeat + 1), name)
                for i, (repeat, name) in enumerate(
                    (repeat, name) for repeat in range(repeats) for name in attempted
                )
            ]
            axis_header_actual, axis_rows = _table(root / "aux_optimizer_axis.csv")
            if (
                axis_header_actual != ["index", "repeat", "ring_id"]
                or [tuple(row) for row in axis_rows] != expected_diagnostics
            ):
                raise ValueError(
                    "Saved LOVE optimizer diagnostic axis differs from request"
                )
            diagnostic_path = root / "optimizer_diagnostics.json"
            diagnostics = _json(diagnostic_path) if diagnostic_path.exists() else []
            if not isinstance(diagnostics, list) or len(diagnostics) != len(
                expected_diagnostics
            ):
                raise ValueError(
                    "Saved LOVE optimizer diagnostics differ from ring axis"
                )
    header, rows = _table(root / "cover_mean.csv")
    if header != [axis_header, *payload["taxa"]]:
        raise ValueError("Local cover table differs from retained taxa")
    coordinates = [row[0] if identified else _number(row[0]) for row in rows]
    if coordinates != expected:
        raise ValueError("Local cover table differs from declared ring support")
    for path in sorted(root.glob("*.csv")):
        header, rows = _table(path)
        if path.name.startswith(("cover_", "pollen_percentages_")):
            if (
                header != [axis_header, *payload["taxa"]]
                or [row[0] if identified else _number(row[0]) for row in rows]
                != expected
            ):
                raise ValueError("Local statistic axes differ from request")
            for row in rows:
                numbers = []
                for value in row[1:]:
                    # Analytical source behavior can leave unsupported estimates
                    # missing. Preserve empty fields; never coerce them to zero.
                    numbers.append(_number(value, nullable=True))
                if cover_policy == "clip-and-renormalize" and path.name.startswith(
                    "cover_"
                ):
                    if all(value is None for value in numbers):
                        continue
                    if any(value is None for value in numbers):
                        raise ValueError("Adjusted LOVE cover has partial missingness")
                    finite = [value for value in numbers if value is not None]
                    if any(value < 0 for value in finite) or (
                        path.name != "cover_sd.csv"
                        and any(value > 1 for value in finite)
                    ):
                        raise ValueError("Adjusted LOVE cover is outside its bounds")
                    if path.name == "cover_mean.csv" and not math.isclose(
                        sum(finite), 1.0, rel_tol=0, abs_tol=1e-12
                    ):
                        raise ValueError("Adjusted LOVE mean cover is not closed")


def _equal_json_values(actual: Any, expected: Any) -> bool:
    """Compare JSON recursively without treating booleans as numeric values."""
    if type(actual) is bool or type(expected) is bool:
        return type(actual) is bool and type(expected) is bool and actual == expected
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _equal_json_values(actual[key], value) for key, value in expected.items()
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _equal_json_values(left, right)
            for left, right in zip(actual, expected, strict=True)
        )
    return bool(actual == expected)


def _declared_radial_support(root: Path, payload: dict[str, Any]) -> None:
    """Bind saved scalar support and partitions to the explicit host request."""
    requested = payload["configuration"].get("radial_support_contract")
    if requested is None:
        return
    contract = {"comparison_id": "", "interpretation": "", **requested}
    parameters = _json(root / "run_manifest.json")["parameters"]
    local_parameters = _json(root / "local_love" / "run_manifest.json")["parameters"]
    extent = parameters.get("effective_regional_extent", {})
    support = extent.get("declared_radial_support", {})
    local_extent = local_parameters.get("effective_regional_extent", {})
    rings = payload["rings"]
    count = int(float(payload["configuration"]["love"]["max_ring"]))
    start = payload["local"]["basin"]["diameter_m"] / 2
    end = float(
        payload["configuration"].get("reveals", {}).get("region_cutoff_m", 100_000)
    )
    cursor = start
    gaps = []
    overrun = []
    for ring in rings:
        low, high = ring["inner_m"], ring["outer_m"]
        if cursor < end and low > cursor:
            gaps.append([cursor, min(low, end)])
        if high > end:
            overrun.append([max(low, end), high])
        cursor = high
    if cursor < end:
        gaps.append([cursor, end])
    expected_rings = [
        {
            "inner_m": row["inner_m"],
            "outer_m": row["outer_m"],
            "ring_index": index + 1,
            "within_max_ring": index < count,
        }
        for index, row in enumerate(rings)
    ]
    expected_partitions = [
        {
            "output_ring_index": index + 1,
            "local_ring_index_range_inclusive": [1, index + 1],
            "regional_ring_index_range_inclusive": [index + 2, len(rings)],
        }
        for index in range(count)
    ]
    expected_support = {
        "contract": contract,
        "scope": "scalar radii only; origin identity does not prove geographic overlap or physical kernel completeness",
        "local_boundary_m": start,
        "regional_cutoff_m": end,
        "evaluated_ring_count": count,
        "rings": expected_rings,
        "per_output_partitions": expected_partitions,
        "uncovered_intervals_m": gaps,
        "beyond_cutoff_intervals_m": overrun,
    }
    if (
        not _equal_json_values(parameters.get("radial_support_contract"), contract)
        or parameters.get("input_ownership") != "snapshot"
        or local_parameters.get("input_ownership") != "parent-snapshot"
        or not _equal_json_values(local_extent.get("declared_radial_support"), support)
        or not _equal_json_values(support, expected_support)
        or (contract["mode"] == "matched-radii-v1" and (gaps or overrun))
    ):
        raise ValueError("Saved radial support differs from request")


def _declared_paired_pollen(root: Path, payload: dict[str, Any]) -> None:
    """Bind saved stage declarations and draw identities to the host request."""
    configuration = payload["configuration"]
    if not any(
        f"{stage}_pollen_draws" in configuration for stage in ("regional", "local")
    ):
        return
    parent = _json(root / "run_manifest.json")
    parent_identity = {
        key: value for key, value in parent.items() if key != "generated_at_utc"
    }
    if not _equal_json_values(
        parent_identity, _json(root.parent / "scientific_manifest.json")
    ):
        raise ValueError("Saved paired pollen parent differs from product identity")
    parameters = parent["parameters"]
    if parameters.get("input_ownership") != "snapshot":
        raise ValueError("Saved paired pollen custody differs from request")
    for stage, directory, child_key in (
        ("regional", "regional_reveals", "pollen_draws"),
        ("local", "local_love", "local_count_draws"),
    ):
        draws_key, contract_key = f"{stage}_pollen_draws", f"{stage}_pollen_contract"
        child = _json(root / directory / "run_manifest.json")
        child_identity = {
            key: value for key, value in child.items() if key != "generated_at_utc"
        }
        child_hash = hashlib.sha256(
            json.dumps(
                child_identity,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        if (
            child["parameters"].get("input_ownership") != "parent-snapshot"
            or parameters.get(f"{stage}_child_manifest_sha256") != child_hash
        ):
            raise ValueError("Saved paired pollen child custody differs from request")
        if draws_key not in configuration:
            if (
                contract_key in configuration
                or contract_key in parameters
                or draws_key in parent["inputs"]
                or "supplied_pollen_contract" in child["parameters"]
                or child_key in child["inputs"]
            ):
                raise ValueError("Saved paired pollen stage differs from request")
            continue
        encoded = json.dumps(
            configuration[draws_key],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        expected = hashlib.sha256(encoded).hexdigest()
        if (
            parameters.get(contract_key) != configuration[contract_key]
            or parent["inputs"].get(draws_key) != expected
            or child["parameters"].get("supplied_pollen_contract")
            != configuration[contract_key]
            or child["inputs"].get(child_key) != expected
        ):
            raise ValueError(
                "Saved paired pollen declaration or draw identity differs from request"
            )


def validate_numerical_tables(directory: Path, payload: dict[str, Any]) -> None:
    """Check primary table axes/types while preserving source-declared missingness.

    This verifies saved CSV shape, not ecological accuracy or a recomputation of
    estimates. Binary Monte Carlo arrays retain byte-inventory verification.
    """
    numerical = directory / "numerical"
    operation = payload["operation"]
    series_keys: dict[Path, str] = {}
    if operation == "reveals":
        coordinates = [
            sample["coordinate"] for sample in payload["regional"]["samples"]
        ]
        stages = [(numerical, "reveals", coordinates)]
    elif operation == "love":
        stages = [(numerical, "love", [])]
    elif operation == "lra":
        _declared_radial_support(numerical, payload)
        _declared_paired_pollen(numerical, payload)
        coordinates = [
            sample["coordinate"] for sample in payload["regional"]["samples"]
        ]
        stages = [
            (numerical / "regional_reveals", "reveals", coordinates),
            (numerical / "local_love", "love", coordinates),
        ]
    elif operation == "series":
        requested_support = payload["configuration"].get("radial_support_contract")
        if requested_support is not None:
            series_parameters = _json(numerical / "run_manifest.json")["parameters"]
            expected_contract = {
                "comparison_id": "",
                "interpretation": "",
                **requested_support,
            }
            if (
                not _equal_json_values(
                    series_parameters.get("radial_support_contract"), expected_contract
                )
                or series_parameters.get("input_ownership") != "snapshot"
            ):
                raise ValueError("Saved series radial support differs from request")
        index = _json(numerical / "series_index.json")
        coordinates = [sample["coordinate"] for sample in payload["local"]["samples"]]
        if (
            not isinstance(index, list)
            or (requested_support is not None and not index)
            or [_number(str(row["coordinate"])) for row in index] != coordinates
        ):
            raise ValueError("Series index differs from requested coordinates")
        stages = []
        seen: set[str] = set()
        for row in index:
            relative = Path(row["path"])
            if (
                relative.is_absolute()
                or ".." in relative.parts
                or relative.as_posix() in seen
            ):
                raise ValueError("Invalid or duplicate series stage path")
            seen.add(relative.as_posix())
            coordinate = float(row["coordinate"])
            series_keys[numerical / relative] = str(row["coordinate"])
            _declared_radial_support(numerical / relative, payload)
            stages.extend(
                [
                    (
                        numerical / relative / "regional_reveals",
                        "reveals",
                        [coordinate],
                    ),
                    (numerical / relative / "local_love", "love", [coordinate]),
                ]
            )
    else:
        raise ValueError("Unsupported saved numerical operation")
    for root, kind, stage_coordinates in stages:
        contract = _json(root / "result_contract.json")
        if kind == "love" and (directory / "scientific_manifest.json").is_file():
            local_identity = _run_identity(root / "run_manifest.json")
            outer = _json(directory / "scientific_manifest.json")
            if not isinstance(outer, dict):
                raise ValueError("Saved scientific manifest is invalid")
            if operation == "love":
                if local_identity != outer:
                    raise ValueError(
                        "Saved LOVE run identity differs from scientific manifest"
                    )
            else:
                parent_identity = _run_identity(root.parent / "run_manifest.json")
                if _run_parameters(parent_identity).get(
                    "local_child_manifest_sha256"
                ) != _run_digest(local_identity):
                    raise ValueError(
                        "Saved LOVE child identity differs from paired manifest"
                    )
                if operation == "lra" and parent_identity != outer:
                    raise ValueError(
                        "Saved paired run identity differs from scientific manifest"
                    )
                if operation == "series" and _run_parameters(outer).get(
                    "run_manifest_sha256", {}
                ).get(series_keys[root.parent]) != _run_digest(parent_identity):
                    raise ValueError(
                        "Saved paired run identity differs from series manifest"
                    )
        run_parameters = (
            _run_parameters(_run_identity(root / "run_manifest.json"))
            if kind == "love"
            else {}
        )
        witnessed = (
            run_parameters.get("effective_options_contract")
            == "love-effective-options.v1"
        )
        primary = "reconstruction.csv" if kind == "reveals" else "cover_mean.csv"
        units = {
            "cover": "percent" if kind == "reveals" else "fraction",
            "distance": "metre",
        }
        if kind == "love":
            units["pollen_percentages"] = "percent"
        if (
            not isinstance(contract, dict)
            or contract.get("schema_version")
            != (
                "1.2.0"
                if kind == "love" and witnessed
                else "1.1.0"
                if kind == "love"
                and payload["configuration"]["love"].get("ring_identity_profile")
                == "ordered-ring-id-v1"
                else "1.0.0"
            )
            or contract.get("result_type") != kind
            or contract.get("primary_artifact") != primary
            or contract.get("units") != units
        ):
            raise ValueError("Unsupported saved numerical result contract")
        if kind == "reveals":
            _regional(root, payload, stage_coordinates)
        else:
            if witnessed:
                love = payload["configuration"]["love"]
                method = normalized_engine_enum(love.get("method", "analytical"))
                kernel_default = (
                    "gpm neutral"
                    if payload["schema_version"] == "lra-regional-draw-love-request.v1"
                    else "lsm unstable"
                )
                kernel = normalized_engine_enum(
                    love.get("distance_weighting", kernel_default)
                )
                expected = {
                    "schema_version": "love-effective-options.v1",
                    "method": method,
                    "max_ring": int(love["max_ring"]),
                    "distance_weighting": kernel,
                    "analytical_cover_policy": love.get(
                        "analytical_cover_policy", "clip-and-renormalize"
                    )
                    if method == "analytical"
                    else None,
                    "optimized_output_policy": love.get(
                        "optimized_output_policy", "source-compatible-v1"
                    )
                    if method == "optimized"
                    else None,
                }
                actual = contract.get("effective_options")
                if (
                    not isinstance(actual, dict)
                    or type(actual.get("max_ring")) is not int
                    or type(run_parameters.get("max_ring")) is not int
                    or actual != expected
                    or any(
                        run_parameters.get(key) != expected[key]
                        for key in (
                            "method",
                            "max_ring",
                            "distance_weighting",
                            "analytical_cover_policy"
                            if method == "analytical"
                            else "optimized_output_policy",
                        )
                    )
                ):
                    raise ValueError(
                        "Saved LOVE effective options differ from execution or request"
                    )
            if payload["configuration"]["love"].get(
                "ring_identity_profile"
            ) == "ordered-ring-id-v1" and (
                contract.get("ring_identity_profile") != "ordered-ring-id-v1"
                or contract.get("ring_geometry_artifact") != "aux_ring_geometry.csv"
                or contract.get("ring_identity_scope") != "ordered-input-geometry"
                or contract.get("ring_indexed_samples")
                != {
                    name: {"axis": 1, "geometry_rows": "within_max_ring in order"}
                    for name in (
                        ("cover", "pollen_percentages")
                        if contract.get("method") == "optimized"
                        else ("cover", "raw_cover")
                    )
                    if payload["configuration"]["love"].get("retain_samples", False)
                }
                or (
                    contract.get("method") == "optimized"
                    and contract.get("optimizer_diagnostics_axis")
                    != "aux_optimizer_axis.csv"
                )
            ):
                raise ValueError(
                    "Saved LOVE ring identity contract differs from request"
                )
            if contract.get("method") != normalized_engine_enum(
                payload["configuration"]["love"].get("method", "analytical")
            ):
                raise ValueError("Saved LOVE method differs from request")
            if contract.get("method") == "optimized" and contract.get(
                "optimized_output_policy"
            ) != payload["configuration"]["love"].get(
                "optimized_output_policy", "source-compatible-v1"
            ):
                raise ValueError("Saved optimized output policy differs from request")
            if (
                contract.get("method") == "analytical"
                and "analytical_cover_policy" not in contract
            ):
                raise ValueError("Saved LOVE cover policy is unavailable")
            policy = contract.get("analytical_cover_policy", "source-raw")
            if policy not in {"source-raw", "clip-and-renormalize"}:
                raise ValueError("Unsupported saved LOVE cover policy")
            if "analytical_cover_policy" in contract and policy != payload[
                "configuration"
            ]["love"].get("analytical_cover_policy", "clip-and-renormalize"):
                raise ValueError("Saved LOVE cover policy differs from request")
            _local(root, payload, cover_policy=policy)
