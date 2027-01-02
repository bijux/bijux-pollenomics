"""Check the source tokens and fixed-support figure in a reviewer supplement."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
import io
import json
from math import fsum, isclose, isfinite
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

SOURCE_SHA = "d460bd6a17dc55b21e6e1c6f213db51ac0cc60b8ac09e95fabb80bdc8c60c03e"
TRAJECTORY_SHA = "17299c41e317053eb3a2a3e68640f0e083b1c34023aed61f017deeff6b207750"
COMPONENT_SHA = "5258691ab3768331ca87ce0139c550b85031e285714510b78da90bf5abc7696f"
FIGURE_SHA = "9eac121672532a7d5c349a564b2010c4d2c352a9e849390628f1c5be794f3147"
GRIDS = ("779", "829", "830", "831", "832", "878", "880", "882")
WINDOWS = ("100-350 BP", "0-100 BP")
SVG = "{http://www.w3.org/2000/svg}"


def marginal_sd_bounds(terms: list[tuple[Fraction, str]]) -> tuple[Fraction, Fraction]:
    """Bound a linear contrast SD over all positive-semidefinite correlations."""
    lengths = []
    for coefficient, token in terms:
        try:
            se = Fraction(token)
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("Missing or invalid standard error") from exc
        if se < 0:
            raise ValueError("Invalid standard error")
        lengths.append(abs(coefficient) * se)
    if not lengths:
        raise ValueError("No standard error terms")
    total = sum(lengths, Fraction())
    return max(Fraction(), 2 * max(lengths) - total), total


def gram_contrast_variance(
    terms: list[tuple[Fraction, str]], factors: list[tuple[Fraction, ...]]
) -> Fraction:
    """Check marginal SDs and calculate a represented Gram covariance contrast.

    Factor vectors define covariance by dot products, so its contrast variance
    is the squared norm of their signed weighted sum and is nonnegative. The
    declared marginal standard deviations must equal the factor norms. No
    dependence of unavailable source inputs is inferred by this calculation.
    """
    if (
        not terms
        or len(terms) != len(factors)
        or not isinstance(factors[0], tuple)
        or not factors[0]
    ):
        raise ValueError("matching nonempty terms and factor vectors required")
    dimension = len(factors[0])
    for (coefficient, token), factor in zip(terms, factors, strict=True):
        if (
            type(coefficient) is not Fraction
            or not isinstance(factor, tuple)
            or len(factor) != dimension
            or any(type(value) is not Fraction for value in factor)
        ):
            raise ValueError("exact signed coefficients and aligned factors required")
        try:
            sd = Fraction(token)
        except (ValueError, ZeroDivisionError, TypeError) as exc:
            raise ValueError("invalid standard error") from exc
        if sd < 0 or sum((value * value for value in factor), Fraction()) != sd * sd:
            raise ValueError("factor norm differs from declared standard error")
    combined = tuple(
        sum(
            (
                coefficient * factor[j]
                for (coefficient, _), factor in zip(terms, factors, strict=True)
            ),
            Fraction(),
        )
        for j in range(dimension)
    )
    return sum((value * value for value in combined), Fraction())


def _outward_six(value: Fraction, *, upper: bool) -> str:
    scaled = value * 1_000_000
    integer = scaled.numerator // scaled.denominator
    if upper and scaled.denominator != 1:
        integer += 1
    return f"{integer // 1_000_000}.{integer % 1_000_000:06d}"


def verify_evidence(
    cells_bytes: bytes,
    trajectory_bytes: bytes,
    figure_bytes: bytes,
    component_bytes: bytes,
) -> dict[str, Any]:
    """Reconcile exact retained inputs, paired source tokens and rendered coordinates."""
    for value, expected in (
        (cells_bytes, SOURCE_SHA),
        (trajectory_bytes, TRAJECTORY_SHA),
        (figure_bytes, FIGURE_SHA),
        (component_bytes, COMPONENT_SHA),
    ):
        if hashlib.sha256(value).hexdigest() != expected:
            raise ValueError("LandClim reviewer input identity differs")
    cells = list(csv.DictReader(io.StringIO(cells_bytes.decode("utf-8"))))
    if len(cells) != 16 or {(r["grid_id"], r["window_bp1950"]) for r in cells} != {
        (grid, window) for grid in GRIDS for window in WINDOWS
    }:
        raise ValueError("LandClim paired source membership differs")
    index = {(r["grid_id"], r["window_bp1950"]): r for r in cells}
    weighted: dict[str, dict[str, float]] = {}
    for window in WINDOWS:
        rows = [index[grid, window] for grid in GRIDS]
        if any(row["quality"] != "high" for row in rows):
            raise ValueError("LandClim paired source quality differs")
        weights = [float(row["weight_km2"]) for row in rows]
        if any(not isfinite(w) or w <= 0 for w in weights):
            raise ValueError("LandClim paired weights invalid")
        values = {
            name: [float(row[name]) for row in rows]
            for name in ("OL", "AL", "Secale", "Cerealia.t")
        }
        if any(not isfinite(v) or v < 0 for group in values.values() for v in group):
            raise ValueError("LandClim paired value invalid")
        if any(
            not isclose(a, b + c, abs_tol=1e-8, rel_tol=0)
            for a, b, c in zip(
                values["AL"], values["Secale"], values["Cerealia.t"], strict=True
            )
        ):
            raise ValueError("LandClim cereal components differ")
        weighted[window] = {
            key: fsum(w * v for w, v in zip(weights, numbers, strict=True))
            / fsum(weights)
            for key, numbers in values.items()
        }
    if any(
        not isclose(
            float(index[g, WINDOWS[0]]["weight_km2"]),
            float(index[g, WINDOWS[1]]["weight_km2"]),
            abs_tol=1e-8,
            rel_tol=0,
        )
        for g in GRIDS
    ):
        raise ValueError("LandClim matched weights differ")
    exact_weights = [Fraction(index[g, WINDOWS[0]]["weight_km2"]) for g in GRIDS]
    if any(
        Fraction(index[g, WINDOWS[1]]["weight_km2"]) != weight
        for g, weight in zip(GRIDS, exact_weights, strict=True)
    ):
        raise ValueError("LandClim exact matched weights differ")
    denominator = sum(exact_weights, Fraction())
    terms = [
        (sign * weight / denominator, index[g, window].get("OL_se", ""))
        for window, sign in ((WINDOWS[0], -1), (WINDOWS[1], 1))
        for g, weight in zip(GRIDS, exact_weights, strict=True)
    ]
    lower, upper = marginal_sd_bounds(terms)
    spatial_ranges = {
        window: [
            min(float(index[g, window]["OL"]) for g in GRIDS),
            max(float(index[g, window]["OL"]) for g in GRIDS),
        ]
        for window in WINDOWS
    }
    trajectories = list(csv.DictReader(io.StringIO(trajectory_bytes.decode("utf-8"))))
    rows = sorted(
        (
            r
            for r in trajectories
            if r["band_count"] == "5"
            and r["band_index"] == "0"
            and r["policy"] == "fixed_recent"
            and r["weighting"] == "area"
            and int(r["older_bp"]) <= 3200
        ),
        key=lambda r: int(r["younger_bp"]),
    )
    if len(rows) != 8 or any(
        json.loads(row["grid_ids"]) != list(GRIDS) for row in rows
    ):
        raise ValueError("LandClim fixed recent support differs")
    expected_windows = [
        (0, 100),
        (100, 350),
        (350, 700),
        (700, 1200),
        (1200, 1700),
        (1700, 2200),
        (2200, 2700),
        (2700, 3200),
    ]
    if [
        (int(row["younger_bp"]), int(row["older_bp"])) for row in rows
    ] != expected_windows:
        raise ValueError("LandClim fixed recent windows differ")
    gap = sorted(
        (
            r
            for r in trajectories
            if r["band_count"] == "5"
            and r["band_index"] == "3"
            and r["policy"] == "fixed_recent"
            and r["weighting"] == "area"
            and int(r["older_bp"]) <= 3200
        ),
        key=lambda r: int(r["younger_bp"]),
    )
    if [
        (int(row["younger_bp"]), int(row["older_bp"])) for row in gap
    ] != expected_windows or any(
        row["count"] != "0"
        or row["status"] != "unavailable"
        or row["source_OL_mean"]
        or row["cereals_mean"]
        for row in gap
    ):
        raise ValueError("LandClim missing fixed-support windows differ")
    components = [
        r
        for r in csv.DictReader(io.StringIO(component_bytes.decode("utf-8")))
        if r["band_count"] == "5"
        and r["band_index"] == "0"
        and r["policy"] == "fixed_recent"
        and r["weighting"] == "area"
        and r["source_window"] in WINDOWS
    ]
    if len(components) != 2 or {r["source_window"] for r in components} != set(WINDOWS):
        raise ValueError("LandClim component source windows differ")
    for row in components:
        if json.loads(row["grid_ids"]) != list(GRIDS):
            raise ValueError("LandClim component support differs")
        for source, field in (
            ("Secale", "rye_mean"),
            ("Cerealia.t", "other_cereals_mean"),
        ):
            if not isclose(
                weighted[row["source_window"]][source],
                float(row[field]),
                abs_tol=1e-8,
                rel_tol=0,
            ):
                raise ValueError("LandClim component source tokens differ")
    for window, i in ((WINDOWS[1], 0), (WINDOWS[0], 1)):
        if rows[i]["source_window"] != window:
            raise ValueError("LandClim paired source window differs")
        for source, field in (("OL", "source_OL_mean"), ("AL", "cereals_mean")):
            if not isclose(
                weighted[window][source], float(rows[i][field]), abs_tol=1e-8, rel_tol=0
            ):
                raise ValueError("LandClim source tokens differ from figure input")
    svg = ET.fromstring(figure_bytes)
    if not any(
        "No common valid grids" in "".join(node.itertext())
        for node in svg.iter(SVG + "text")
    ):
        raise ValueError("LandClim figure hides the fixed-support gap")
    for color, field, ceiling in (
        ("#25874c", "source_OL_mean", 100),
        ("#e38d22", "cereals_mean", 25),
    ):
        lines = [
            p
            for p in svg.iter(SVG + "path")
            if "stroke: " + color in p.get("style", "")
            and "stroke-width: 2.1" in p.get("style", "")
        ]
        if not lines:
            raise ValueError("LandClim figure line missing")
        line = lines[0]
        match = re.fullmatch(r"url\(#([^)]*)\)", line.get("clip-path", ""))
        if not match:
            raise ValueError("LandClim figure axis unavailable")
        clip = next(
            (p for p in svg.iter(SVG + "clipPath") if p.get("id") == match.group(1)),
            None,
        )
        rectangle = None if clip is None else clip.find(SVG + "rect")
        if rectangle is None:
            raise ValueError("LandClim figure clip unavailable")
        x0, y0, width, height = (
            float(rectangle.get(key, "nan")) for key in ("x", "y", "width", "height")
        )
        coordinates = re.findall(r"[ML]\s+([-\d.]+)\s+([-\d.]+)", line.get("d", ""))
        if len(coordinates) != len(rows):
            raise ValueError("LandClim figure support differs")
        for row, (x, y) in zip(rows, coordinates, strict=True):
            midpoint = (int(row["younger_bp"]) + int(row["older_bp"])) / 2
            if not isclose(
                float(x), x0 + width * (3200 - midpoint) / 3200, abs_tol=1e-5, rel_tol=0
            ) or not isclose(
                float(y),
                y0 + height * (1 - float(row[field]) / ceiling),
                abs_tol=1e-5,
                rel_tol=0,
            ):
                raise ValueError("LandClim plotted value differs from figure input")
    return {
        "grid_count": 8,
        "ol_contrast_sd_bounds_pp": [
            _outward_six(lower, upper=False),
            _outward_six(upper, upper=True),
        ],
        "ol_spatial_ranges_pp": spatial_ranges,
        "changes_pp": {
            name: weighted[WINDOWS[1]][name] - weighted[WINDOWS[0]][name]
            for name in ("OL", "AL", "Secale", "Cerealia.t")
        },
    }


def write_evidence(
    repository: Path,
    output: Path,
    *,
    study: Path | None = None,
    figures: Path | None = None,
    indicators: Path | None = None,
    source_tokens: Path | None = None,
) -> dict[str, Any]:
    """Export one verified supplemental packet beside the canonical paper PDF."""
    root = Path(repository).resolve()
    expected_module = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/reader_reports/landclim_evidence.py"
    )
    if (
        expected_module.is_symlink()
        or Path(__file__).resolve() != expected_module.resolve()
    ):
        raise ValueError("LandClim verifier does not belong to this checkout")
    canonical = root / "reports/science/swedish-landscape-history"
    if any(
        value is not None for value in (study, figures, indicators, source_tokens)
    ) and not all(value is not None for value in (study, figures, indicators)):
        raise ValueError("all LandClim evidence directories must be supplied together")
    study = canonical if study is None else Path(study)
    figures = canonical / "figures" if figures is None else Path(figures)
    indicators = (
        canonical / "agricultural-indicators"
        if indicators is None
        else Path(indicators)
    )
    sources = {
        "source-token-cells.csv": canonical / "paired-source-cells.csv"
        if source_tokens is None
        else Path(source_tokens),
        "trajectories.csv": study / "trajectories.csv",
        "recent-trajectories.svg": figures / "recent-trajectories.svg",
        "component-trajectories.csv": indicators / "trajectories.csv",
    }
    if any(path.is_symlink() or not path.is_file() for path in sources.values()):
        raise ValueError("LandClim supplemental source missing or unsafe")
    data = {name: path.read_bytes() for name, path in sources.items()}
    result = verify_evidence(
        data["source-token-cells.csv"],
        data["trajectories.csv"],
        data["recent-trajectories.svg"],
        data["component-trajectories.csv"],
    )
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    for name, value in data.items():
        (output / name).write_bytes(value)
    script = Path(__file__).read_bytes()
    (output / "verify.py").write_bytes(script)
    receipt = {
        "schema_version": "landclim-reviewer-evidence.v1",
        "source_token_sha256": SOURCE_SHA,
        "trajectory_sha256": TRAJECTORY_SHA,
        "figure_sha256": FIGURE_SHA,
        "component_trajectory_sha256": COMPONENT_SHA,
        "verifier_sha256": hashlib.sha256(script).hexdigest(),
        **result,
    }
    (output / "manifest.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output / "README.md").write_text(
        """# LandClim Swedish matched-cell evidence\n\nRun `python3.12 verify.py` in this directory to check the source-token table, fixed-support trajectory table, plotted southern-panel coordinates and figure identity, and to reproduce the weighted changes. This checks retained derived data; it does not rerun or authenticate the full historical archive.\n\nThe eight Swedish-centre one-degree cells represent modeled REVEALS cover, not measured vegetation or national land area. The comparison is 100–350 to 0–100 BP; the source defines present using coring support. For the same eight cells, the younger-minus-older OL point change is −11.316 percentage points. Treating the reported marginal SEs as exact marginal SDs, the contrast SD lies within the outward-rounded moment bounds [0.000000, 28.418637] percentage points over all positive-semidefinite correlations. The spatial ranges are 33.838–83.688% (older) and 26.188–89.838% (younger). For absolute coefficient-times-SE terms, the upper endpoint is their sum and the lower is the larger of zero and twice their maximum minus the sum. These bounds do not correct the source SEs and are not a confidence interval, an independence assumption or an established ecological joint law. Figure shading is spatial minimum–maximum, not a confidence interval. Missing windows and the 64–67°N common-support gap remain missing. Cereal estimates are not proof of cultivation or absence. Historical inputs, scientific acceptance and independent vegetation validation remain unresolved.\n\nData: Fyfe et al. (2021), PANGAEA 937075, https://doi.org/10.1594/PANGAEA.937075, CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Methods: Githumbi et al. (2022), https://doi.org/10.5194/essd-14-1581-2022. The figure is the existing repository export; the check compares its displayed values to the canonical trajectory data rather than claiming a new rendering.\n""",
        encoding="utf-8",
    )
    return receipt


def main() -> None:
    """Verify the standalone packet without a repository or external packages."""
    here = Path(__file__).resolve().parent
    print(
        json.dumps(
            verify_evidence(
                (here / "source-token-cells.csv").read_bytes(),
                (here / "trajectories.csv").read_bytes(),
                (here / "recent-trajectories.svg").read_bytes(),
                (here / "component-trajectories.csv").read_bytes(),
            ),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
