"""Independently assess retained analytical LOVE draw populations and means."""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any, NamedTuple
from zipfile import BadZipFile, ZipFile

_MAX_DRAW_BYTES = 128 * 1024 * 1024
_MAX_DRAW_CELLS = 2_000_000
_BINARY64_UNIT_ROUNDOFF = 2.0**-53


class LoveRingPopulation(NamedTuple):
    """One supported ring's attempted and surviving complete draws."""

    ring: str
    attempted: int
    valid: int
    zero_positive_mass: int
    mean_absolute_error_bound: float | None


class LoveDrawMeanAssessment(NamedTuple):
    """A bounded mean consistency result and its explicitly checked population."""

    path: str
    status: str
    populations: tuple[LoveRingPopulation, ...]


def _table(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream, strict=True))
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("LOVE draw evidence table is malformed")
    return rows[0], rows[1:]


def assess_love_draw_means(
    root: Path, payload: dict[str, Any], contract: dict[str, Any]
) -> tuple[str, tuple[LoveRingPopulation, ...]]:
    """Check retained raw/conditioned draws against their reported population mean.

    The population-specific binary64 summation bound is exposed per ring.
    This is internal consistency, not source authentication, an estimator
    replay, or ecological validation.
    Other output statistics and profiles are not checked by this function.
    """
    archive = root / "monte_carlo_samples.npz"
    if not archive.is_file():
        return "unverified_draws_unavailable", ()
    if (
        contract.get("method") != "analytical"
        or contract.get("analytical_cover_policy") != "clip-and-renormalize"
    ):
        return "unverified_profile_not_supported", ()
    try:
        import numpy as np
    except ImportError:
        return "unverified_numeric_reader_unavailable", ()
    try:
        with ZipFile(archive) as bundle:
            entries = bundle.infolist()
            if (
                len(entries) > 32
                or sum(entry.file_size for entry in entries) > _MAX_DRAW_BYTES
            ):
                return "unverified_draw_resource_limit", ()
            names = [entry.filename for entry in entries]
            if len(set(names)) != len(names) or not {
                "cover.npy",
                "raw_cover.npy",
            }.issubset(names):
                raise ValueError("Retained LOVE draw archive is incomplete")
            for name in ("cover.npy", "raw_cover.npy"):
                with bundle.open(name) as stream:
                    version = np.lib.format.read_magic(stream)
                    if version == (1, 0):
                        shape, _, dtype = np.lib.format.read_array_header_1_0(stream)
                    elif version == (2, 0):
                        shape, _, dtype = np.lib.format.read_array_header_2_0(stream)
                    else:
                        raise ValueError("Unsupported LOVE draw array format")
                    if (
                        len(shape) != 3
                        or any(type(size) is not int or size < 1 for size in shape)
                        or dtype.kind != "f"
                        or dtype.itemsize > 8
                        or math.prod(shape) * dtype.itemsize > _MAX_DRAW_BYTES
                    ):
                        raise ValueError("Retained LOVE draw array exceeds safe bounds")
                    if math.prod(shape) > _MAX_DRAW_CELLS:
                        return "unverified_draw_work_limit", ()
        with np.load(archive, allow_pickle=False) as arrays:
            cover = arrays["cover"]
            raw = arrays["raw_cover"]
            if (
                cover.dtype.kind != "f"
                or raw.dtype.kind != "f"
                or cover.dtype.itemsize > 8
                or raw.dtype.itemsize > 8
                or cover.ndim != 3
                or raw.shape != cover.shape
                or cover.shape[0] < 1
                or cover.shape[1] < 1
                or cover.shape[2] < 1
                or cover.shape[0]
                != payload["configuration"]["love"].get("repeats", 100)
                or cover.shape[1] != int(payload["configuration"]["love"]["max_ring"])
                or cover.shape[2] != len(payload["taxa"])
            ):
                raise ValueError("Retained LOVE draw axes or numeric types differ")
            if cover.dtype.itemsize != 8 or raw.dtype.itemsize != 8:
                return "unverified_numeric_representation", ()
            return _assess_arrays(root, payload, raw, cover)
    except (BadZipFile, KeyError, OSError, EOFError) as exc:
        raise ValueError("Retained LOVE draw archive is invalid") from exc


def _assess_arrays(
    root: Path, payload: dict[str, Any], raw: Any, cover: Any
) -> tuple[str, tuple[LoveRingPopulation, ...]]:
    import numpy as np

    draws, rings, taxa = cover.shape
    repeats = payload["configuration"]["love"].get("repeats", 100)
    if (
        type(repeats) not in (int, float)
        or not math.isfinite(repeats)
        or repeats < 1
        or int(repeats) != repeats
        or draws != int(repeats)
    ):
        raise ValueError("LOVE retained draw population differs from the request")
    header, statuses = _table(root / "aux_cover_draw_status.csv")
    if (
        header != ["draw", *[f"ring_{i + 1}" for i in range(rings)]]
        or len(statuses) != draws
    ):
        raise ValueError("LOVE draw status axes differ from retained draws")
    if [row[0] for row in statuses] != [str(i) for i in range(draws)]:
        raise ValueError("LOVE draw identities differ from retained draws")
    mean_header, means = _table(root / "cover_mean.csv")
    if mean_header[1:] != payload["taxa"] or len(means) != rings:
        raise ValueError("LOVE mean axes differ from retained draws")
    account_header, accounting = _table(root / "aux_cover_draw_accounting.csv")
    if (
        account_header
        != [
            "index",
            "ring",
            "radius_m",
            "supported",
            "attempted",
            "valid",
            "zero_positive_mass",
            "nonfinite",
            "failed",
        ]
        or len(accounting) != rings
    ):
        raise ValueError("LOVE draw accounting axes differ from retained draws")
    try:
        diameter = float(payload["local"]["basin"]["diameter_m"])
        inner_radii = [float(item["inner_m"]) for item in payload["rings"][:rings]]
        profile = payload["configuration"]["love"].get("analytical_deposition_profile")
    except (KeyError, TypeError, ValueError, OverflowError):
        return "unverified_source_support_unavailable", ()
    if (
        profile
        not in (
            None,
            "source-compatible-v1",
            "finite-positive-v1",
            "ordered-radial-partition-v1",
        )
        or not math.isfinite(diameter)
        or diameter <= 0
        or len(inner_radii) != rings
        or any(not math.isfinite(value) or value < 0 for value in inner_radii)
    ):
        return "unverified_source_support_unavailable", ()
    partitioned = profile == "ordered-radial-partition-v1"
    populations: list[LoveRingPopulation] = []
    incomplete = False
    for ring in range(rings):
        ring_status = [row[ring + 1] for row in statuses]
        account = accounting[ring]
        supported = set(ring_status) != {"unsupported"}
        source_supported = (
            inner_radii[ring] >= diameter / 2
            if partitioned
            else inner_radii[ring] > diameter / 2
        )
        if supported != source_supported:
            raise ValueError("LOVE draw status contradicts source ring support")
        expected = LoveRingPopulation(
            f"ring_{ring + 1}",
            draws if supported else 0,
            ring_status.count("valid"),
            ring_status.count("zero_positive_mass"),
            None,
        )
        if (
            account[0] != str(ring)
            or account[1] != expected.ring
            or float(account[2]) != float(payload["rings"][ring]["mean_m"])
            or (
                means[ring][0] != expected.ring
                if mean_header[0] == "ring_id"
                else float(means[ring][0]) != float(account[2])
            )
            or account[3] != str(supported)
            or account[4:]
            != [
                str(expected.attempted),
                str(expected.valid),
                str(expected.zero_positive_mass),
                "0",
                str(expected.zero_positive_mass),
            ]
        ):
            raise ValueError("LOVE draw accounting differs from retained population")
        if set(ring_status) == {"unsupported"}:
            if (
                not np.isnan(raw[:, ring, :]).all()
                or not np.isnan(cover[:, ring, :]).all()
                or any(value for value in means[ring][1:])
            ):
                raise ValueError("Unsupported LOVE ring has claimed values")
            populations.append(expected)
            continue
        if any(status not in {"valid", "zero_positive_mass"} for status in ring_status):
            raise ValueError("LOVE draw population has unresolved status")
        selected: list[list[float]] = []
        for draw, status in enumerate(ring_status):
            native = [float(value) for value in raw[draw, ring, :]]
            actual = [float(value) for value in cover[draw, ring, :]]
            if not all(math.isfinite(value) for value in native):
                raise ValueError("LOVE raw draw is nonfinite")
            positive = [max(value, 0.0) for value in native]
            scale = max(positive)
            if scale == 0:
                if status != "zero_positive_mass" or not all(
                    math.isnan(value) for value in actual
                ):
                    raise ValueError("LOVE zero positive mass is not refused")
                continue
            if status != "valid":
                raise ValueError("LOVE valid draw has a conflicting status")
            scaled = [value / scale for value in positive]
            total = math.fsum(scaled)
            expected_values = [value / total for value in scaled]
            rounding_steps = taxa + 6
            error_factor = rounding_steps * _BINARY64_UNIT_ROUNDOFF
            if error_factor >= 1:
                return "unverified_numeric_error_bound", tuple(populations)
            closure_bound = error_factor / (1 - error_factor)
            if any(
                not math.isfinite(got)
                or (want > 0 and got <= 0)
                or not math.isclose(got, want, rel_tol=0, abs_tol=closure_bound)
                for got, want in zip(actual, expected_values, strict=True)
            ):
                raise ValueError("LOVE conditioned draw differs from its raw source")
            selected.append(actual)
        if not selected:
            if any(value for value in means[ring][1:]):
                raise ValueError(
                    "LOVE ring has no surviving positive draw population for its claimed mean"
                )
            incomplete = True
            populations.append(expected)
            continue
        rounding_steps = len(selected) + 2
        error_factor = rounding_steps * _BINARY64_UNIT_ROUNDOFF
        if error_factor >= 1:
            return "unverified_numeric_error_bound", tuple(populations)
        gamma = error_factor / (1 - error_factor)
        bounds = []
        for taxon in range(taxa):
            expected_mean = math.fsum(row[taxon] for row in selected) / len(selected)
            mean_abs = math.fsum(abs(row[taxon]) for row in selected) / len(selected)
            bound = gamma * mean_abs + 2 * math.ulp(expected_mean)
            bounds.append(bound)
            reported = float(means[ring][taxon + 1])
            if not math.isfinite(reported) or not math.isclose(
                reported, expected_mean, rel_tol=0, abs_tol=bound
            ):
                raise ValueError(
                    "LOVE saved mean differs from retained conditioned draws"
                )
        populations.append(expected._replace(mean_absolute_error_bound=max(bounds)))
    return (
        "unverified_no_surviving_draws"
        if incomplete
        else "consistent_retained_draw_means",
        tuple(populations),
    )
