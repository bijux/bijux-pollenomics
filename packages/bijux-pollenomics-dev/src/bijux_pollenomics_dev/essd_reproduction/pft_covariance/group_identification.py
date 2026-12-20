"""Identify archive groupings with exact, independently checkable separation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

import numpy as np
from scipy.linalg import qr

from bijux_pollenomics_dev.essd_reproduction import pft_crosswalk as source

TOLERANCE_DENOMINATOR = 10**9
PRECONDITIONER_SCALE = 10**12
TAXA = 31
GROUPS = 16


@dataclass(frozen=True, slots=True)
class Window:
    """One source-bound, paired mean/SE window in native source order."""

    number: int
    header: tuple[str, ...]
    ids: tuple[str, ...]
    means: tuple[tuple[Decimal, ...], ...]
    errors: tuple[tuple[Decimal, ...], ...]


def _literal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Archive contains a non-decimal value") from exc
    exponent = parsed.as_tuple().exponent
    if not parsed.is_finite() or not isinstance(exponent, int) or abs(exponent) > 100:
        raise ValueError("Archive contains an unbounded or nonfinite value")
    return parsed


def read_archive(repository: Path) -> tuple[Window, ...]:
    """Read one digest-pinned archive buffer without changing its source."""
    path = repository / source.ARCHIVE
    if path.is_symlink() or not path.is_file():
        raise ValueError("LandClim archive is missing or linked")
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != source.PINNED[source.ARCHIVE]:
        raise ValueError("LandClim archive digest differs from its source owner")
    windows: list[Window] = []
    expected_header: list[str] | None = None
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = source._members(archive)
        for number in range(1, 26):
            header, means = source._records(
                archive, members["mean"][number], expected_header
            )
            expected_header = header
            _, errors = source._records(archive, members["se"][number], header)
            if header[:3] != ["LCGRID_ID", "lonDD", "latDD"] or header[-3:] != [
                "ET",
                "ST",
                "OL",
            ]:
                raise ValueError("LandClim archive column roles differ")
            if any(
                [left[k] for k in header[:3]] != [right[k] for k in header[:3]]
                for left, right in zip(means, errors, strict=True)
            ):
                raise ValueError("Mean and SE grid identities or coordinates differ")
            mean_values = tuple(
                tuple(_literal(row[k]) for k in header[3:]) for row in means
            )
            error_values = tuple(
                tuple(_literal(row[k]) for k in header[3:]) for row in errors
            )
            if any(value < 0 for row in error_values for value in row):
                raise ValueError("Standard-error values must be nonnegative")
            windows.append(
                Window(
                    number,
                    tuple(header),
                    tuple(row["LCGRID_ID"] for row in means),
                    mean_values,
                    error_values,
                )
            )
    return tuple(windows)


def _scale(values: tuple[tuple[Decimal, ...], ...]) -> int:
    digits: int = 9
    for row in values:
        for value in row:
            exponent = value.as_tuple().exponent
            if not isinstance(exponent, int):
                raise ValueError("Decimal source values must be finite")
            digits = max(digits, -exponent)
    return int(10**digits)


def _integers(values: tuple[tuple[Decimal, ...], ...], scale: int) -> list[list[int]]:
    converted: list[list[int]] = []
    for row in values:
        exact = [Fraction(value) * scale for value in row]
        if any(value.denominator != 1 for value in exact):
            raise ValueError("Decimal source values do not fit the declared scale")
        converted.append([value.numerator for value in exact])
    return converted


def propose(window: Window) -> dict[str, object]:
    """Propose binary groups and a preconditioner; exact checks decide validity."""
    data = np.array([[float(v) for v in row] for row in window.means], dtype=np.float64)
    matrix, targets = data[:, :TAXA], data[:, TAXA:]
    fits, _, rank, _ = np.linalg.lstsq(matrix, targets, rcond=None)
    if rank != TAXA or not np.isfinite(fits).all():
        raise ValueError("Source columns do not provide a finite full-rank proposal")
    bits = np.rint(fits).astype(int)
    if np.any((bits != 0) & (bits != 1)):
        raise ValueError("Proposed source grouping is not binary")
    _, _, pivots = qr(matrix.T, pivoting=True, mode="economic")
    selected = [int(i) for i in pivots[:TAXA]]
    inverse = np.linalg.inv(matrix[selected, :])
    if not np.isfinite(inverse).all():
        raise ValueError("Preconditioner proposal is not finite")
    preconditioner = [
        [int(round(v * PRECONDITIONER_SCALE)) for v in row] for row in inverse
    ]
    scale = _scale(window.means)
    integers = _integers(window.means, scale)
    return {
        "window": window.number,
        "selected_rows": selected,
        "selected_grid_ids": [window.ids[i] for i in selected],
        "decimal_scale": scale,
        "matrix": [integers[i][:TAXA] for i in selected],
        "preconditioner": preconditioner,
        "scale": scale * PRECONDITIONER_SCALE,
        "tolerance": scale // TOLERANCE_DENOMINATOR,
        "groups": [
            {
                "target": [integers[i][TAXA + j] for i in selected],
                "bits": [int(bits[k, j]) for k in range(TAXA)],
            }
            for j in range(GROUPS)
        ],
    }


def _integer_vector(value: object, size: int) -> bool:
    return (
        isinstance(value, list)
        and len(value) == size
        and all(type(item) is int for item in value)
    )


def _integer_matrix(value: object, size: int) -> bool:
    return (
        isinstance(value, list)
        and len(value) == size
        and all(_integer_vector(row, size) for row in value)
    )


def verify_source_fit(
    window: Window, proposal: dict[str, object]
) -> tuple[list[list[int]], Fraction]:
    """Reopen every printed row and bind witness axes before calling Lean."""
    if (
        len(window.header) != 50
        or len(window.ids) != 420
        or len(set(window.ids)) != 420
        or len(window.means) != 420
        or len(window.errors) != 420
        or any(len(row) != TAXA + GROUPS for row in (*window.means, *window.errors))
    ):
        raise ValueError("Complete unique source rows and axes are required")
    selected = proposal["selected_rows"]
    groups = proposal["groups"]
    if not _integer_matrix(proposal.get("matrix"), TAXA) or not _integer_matrix(
        proposal.get("preconditioner"), TAXA
    ):
        raise ValueError("Certificate matrices require exact integer source dimensions")
    if any(
        type(proposal.get(name)) is not int
        for name in ("window", "decimal_scale", "scale", "tolerance")
    ):
        raise ValueError("Certificate identities and scales require integers")
    if (
        not isinstance(selected, list)
        or len(selected) != TAXA
        or any(type(i) is not int or not 0 <= i < len(window.ids) for i in selected)
        or len(set(selected)) != TAXA
    ):
        raise ValueError("Selected source rows must be distinct and present")
    if proposal["window"] != window.number or proposal["selected_grid_ids"] != [
        window.ids[i] for i in selected
    ]:
        raise ValueError("Selected grid identities differ from the source")
    scale = _scale(window.means)
    ints = _integers(window.means, scale)
    if (
        proposal["decimal_scale"] != scale
        or proposal["matrix"] != [ints[i][:TAXA] for i in selected]
        or proposal["scale"] != scale * PRECONDITIONER_SCALE
        or proposal["tolerance"] != scale // TOLERANCE_DENOMINATOR
    ):
        raise ValueError("Certificate source values or scale differ")
    if not isinstance(groups, list) or len(groups) != GROUPS:
        raise ValueError("All source output groups are required")
    result: list[list[int]] = []
    max_residual = 0
    for j, group in enumerate(groups):
        if not isinstance(group, dict) or set(group) != {"target", "bits"}:
            raise ValueError("Invalid group certificate")
        bits = group["bits"]
        if (
            not isinstance(bits, list)
            or len(bits) != TAXA
            or any(type(v) is not int or v not in (0, 1) for v in bits)
        ):
            raise ValueError("Source groups require one binary bit per taxon")
        if not _integer_vector(group["target"], TAXA):
            raise ValueError("Group targets require exact integer source values")
        if group["target"] != [ints[i][TAXA + j] for i in selected]:
            raise ValueError("Group targets differ from source rows")
        for row in ints:
            residual = abs(sum(row[k] * bits[k] for k in range(TAXA)) - row[TAXA + j])
            if residual > scale // TOLERANCE_DENOMINATOR:
                raise ValueError("Binary grouping does not fit every source row")
            max_residual = max(max_residual, residual)
        result.append(bits)
    return result, Fraction(max_residual, scale)


def _ratio(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def assess_errors(window: Window, groups: list[list[int]]) -> dict[str, object]:
    """Check printed squared SEs and a hypothetical common-correlation interval."""
    scale = _scale(window.errors)
    ints = _integers(window.errors, scale)
    tolerance = scale * scale // TOLERANCE_DENOMINATOR
    max_residual = 0
    comparisons = 0
    lower, upper = Fraction(-1, TAXA - 1), Fraction(1)
    informative = 0
    for j, bits in enumerate(groups):
        count = sum(bits)
        if count > 1:
            lower = max(lower, Fraction(-1, count - 1))
        for row in ints:
            components = [row[k] for k, bit in enumerate(bits) if bit]
            squares = sum(value * value for value in components)
            residual = row[TAXA + j] ** 2 - squares
            if abs(residual) > tolerance:
                raise ValueError("Printed squared SEs differ beyond tolerance")
            max_residual = max(max_residual, abs(residual))
            comparisons += 1
            cross = sum(components) ** 2 - squares
            if cross > 0:
                informative += 1
                lower = max(lower, Fraction(residual - tolerance, cross))
                upper = min(upper, Fraction(residual + tolerance, cross))
    if lower > upper:
        raise ValueError("No common correlation meets the declared conditions")
    return {
        "comparisons": comparisons,
        "maximum_squared_residual": _ratio(Fraction(max_residual, scale * scale)),
        "common_correlation_lower": _ratio(lower),
        "common_correlation_upper": _ratio(upper),
        "correlation_informative_rows": informative,
    }


def check_with_lean(proposals: list[dict[str, object]], checker: Path) -> None:
    """Check exact source-derived matrices with the supplied compiled binary."""
    certificates = [
        {
            key: item[key]
            for key in ("matrix", "preconditioner", "scale", "tolerance", "groups")
        }
        for item in proposals
    ]
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(certificates).encode(),
        capture_output=True,
        check=False,
        timeout=180,
    )
    if (result.returncode, result.stdout) != (0, b"accepted\n"):
        raise ValueError("Lean grouping checker refused the source certificates")


def analyze(repository: Path, checker: Path) -> dict[str, object]:
    """Qualify all archive windows under one explicit printed-value tolerance."""
    windows = read_archive(repository)
    proposals = [propose(window) for window in windows]
    results = []
    all_groups: list[list[list[int]]] = []
    lowers: list[Fraction] = []
    uppers: list[Fraction] = []
    for window, proposal in zip(windows, proposals, strict=True):
        groups, mean_residual = verify_source_fit(window, proposal)
        all_groups.append(groups)
        error_result = assess_errors(window, groups)
        lowers.append(Fraction(str(error_result["common_correlation_lower"])))
        uppers.append(Fraction(str(error_result["common_correlation_upper"])))
        results.append(
            {
                "window": window.number,
                "rows": len(window.ids),
                "maximum_mean_residual": _ratio(mean_residual),
                "squared_se": error_result,
                "selected_grid_ids": proposal["selected_grid_ids"],
                "output_groups": [
                    {
                        "name": window.header[TAXA + 3 + j],
                        "taxa": [
                            window.header[3 + k]
                            for k, bit in enumerate(groups[j])
                            if bit
                        ],
                    }
                    for j in range(GROUPS)
                ],
            }
        )
    check_with_lean(proposals, checker)
    common_lower = max(lowers)
    common_upper = min(uppers)
    if common_lower > common_upper:
        raise ValueError("No one common correlation meets all window conditions")
    return {
        "schema_version": "landclim-binary-group-identification.v1",
        "source_sha256": source.PINNED[source.ARCHIVE],
        "tolerance": "1/1000000000",
        "input_taxa": list(windows[0].header[3:34]),
        "grouping_equal_across_windows": all(
            groups == all_groups[0] for groups in all_groups
        ),
        "common_correlation_lower": _ratio(common_lower),
        "common_correlation_upper": _ratio(common_upper),
        "windows": results,
        "source_certificates": proposals,
    }


def verify_archive(repository: Path, product: dict[str, object], checker: Path) -> None:
    """Reopen pinned inputs and verify a saved certificate without reproposing it."""
    if set(product) != {
        "schema_version",
        "source_sha256",
        "tolerance",
        "input_taxa",
        "grouping_equal_across_windows",
        "common_correlation_lower",
        "common_correlation_upper",
        "windows",
        "source_certificates",
    }:
        raise ValueError("Grouping product fields differ")
    if (
        product.get("schema_version") != "landclim-binary-group-identification.v1"
        or product.get("source_sha256") != source.PINNED[source.ARCHIVE]
        or product.get("tolerance") != "1/1000000000"
    ):
        raise ValueError("Grouping product source or policy differs")
    windows = read_archive(repository)
    proposals = product.get("source_certificates")
    results = product.get("windows")
    if (
        not isinstance(proposals, list)
        or not isinstance(results, list)
        or len(proposals) != 25
        or len(results) != 25
    ):
        raise ValueError("All 25 source window certificates are required")
    if product.get("input_taxa") != list(windows[0].header[3:34]):
        raise ValueError("Taxon source axis differs")
    all_groups = []
    lowers, uppers = [], []
    for window, proposal, result in zip(windows, proposals, results, strict=True):
        if not isinstance(proposal, dict) or not isinstance(result, dict):
            raise ValueError("Grouping window records must be objects")
        groups, residual = verify_source_fit(window, proposal)
        expected_groups = [
            {
                "name": window.header[TAXA + 3 + j],
                "taxa": [
                    window.header[3 + k] for k, bit in enumerate(groups[j]) if bit
                ],
            }
            for j in range(GROUPS)
        ]
        expected_error = assess_errors(window, groups)
        if result != {
            "window": window.number,
            "rows": len(window.ids),
            "maximum_mean_residual": _ratio(residual),
            "squared_se": expected_error,
            "selected_grid_ids": proposal["selected_grid_ids"],
            "output_groups": expected_groups,
        }:
            raise ValueError("Saved grouping result differs from source replay")
        all_groups.append(groups)
        lowers.append(Fraction(str(expected_error["common_correlation_lower"])))
        uppers.append(Fraction(str(expected_error["common_correlation_upper"])))
    if (
        product.get("grouping_equal_across_windows")
        is not all(groups == all_groups[0] for groups in all_groups)
        or product.get("common_correlation_lower") != _ratio(max(lowers))
        or product.get("common_correlation_upper") != _ratio(min(uppers))
        or max(lowers) > min(uppers)
    ):
        raise ValueError("Saved cross-window grouping or correlation differs")
    check_with_lean(proposals, checker)


def write_verified_product(repository: Path, checker: Path, output: Path) -> None:
    """Write a new source-checked product and a compact scientific summary."""
    if output.exists() or output.is_symlink():
        raise ValueError("Grouping output must be a new directory")
    product = analyze(repository, checker)
    verify_archive(repository, product, checker)
    encoded = (
        json.dumps(product, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode()
    windows = product["windows"]
    if (
        not isinstance(windows, list)
        or not windows
        or not all(isinstance(item, dict) for item in windows)
    ):
        raise ValueError("Verified source windows are unavailable")
    errors = [item["squared_se"] for item in windows]
    if not all(isinstance(item, dict) for item in errors):
        raise ValueError("Verified standard-error results are unavailable")
    report = {
        "schema_version": "landclim-group-identification-summary.v1",
        "dataset_doi": "10.1594/PANGAEA.937075",
        "source_path": source.ARCHIVE.as_posix(),
        "source_sha256": product["source_sha256"],
        "mean_tolerance": product["tolerance"],
        "squared_se_tolerance": product["tolerance"],
        "window_count": len(windows),
        "rows_per_window": 420,
        "input_taxa_count": TAXA,
        "output_group_count": GROUPS,
        "squared_se_comparisons": sum(int(item["comparisons"]) for item in errors),
        "max_mean_residual": _ratio(
            max(Fraction(str(item["maximum_mean_residual"])) for item in windows)
        ),
        "max_squared_se_residual": _ratio(
            max(Fraction(str(item["maximum_squared_residual"])) for item in errors)
        ),
        "grouping_equal_across_windows": product["grouping_equal_across_windows"],
        "output_groups": windows[0]["output_groups"],
        "common_correlation_lower": product["common_correlation_lower"],
        "common_correlation_upper": product["common_correlation_upper"],
        "certificate_product": {
            "path": "certificates.json",
            "bytes": len(encoded),
            "sha256": hashlib.sha256(encoded).hexdigest(),
        },
        "historical_transform_authenticated": False,
        "ecological_grouping_authenticated": False,
        "historical_independence_authenticated": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "certificates.json").write_bytes(encoded)
    (output / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )


def main() -> None:
    """Expose a source-bound, non-overwriting report generation command."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    write_verified_product(arguments.repository, arguments.checker, arguments.output)


if __name__ == "__main__":
    main()
