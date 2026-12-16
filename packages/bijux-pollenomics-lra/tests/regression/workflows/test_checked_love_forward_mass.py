"""Check exact forward mass witnesses against retained C0024 consumer calls."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any, cast

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.optimization.solver import ReplayOptimizer
from bijux_pollenomics_lra.reconstruction import optimized
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.resources.examples import load_love_example

ROOT = Path(__file__).resolve().parents[5]
PINS = {
    "packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz": "ea496ae82807b52c9dd3d4b39b4dfa294bfac4068e20184ce56187bff70caf5c",
    "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0024.csv": "5088190e1ad924945bb1fbb26aec2699cf835856cba1895652d795c9250b6447",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexamplePollen.json": "40e94bd1b261097ba6417054975f60a6d525b239cf3604079030e0929f0e0fcc",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexampleParams.json": "34e861280b7a6ee4bc2d938f2f7c891ea057c44cdc3bfd60e5c27eadca915430",
    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexampleRings.json": "bd574247e704e446dd2d3d70895aeefeae6d6d9f067436e289692cf3a5048445",
}


def flatten(value: Any) -> np.ndarray:
    if isinstance(value, dict):
        return np.concatenate([flatten(item) for item in value.values()])
    return np.asarray(value).ravel(order="F")


def encode(value: float) -> Fraction:
    if not np.isfinite(value) or value < 0:
        raise ValueError("forward inputs must be finite and nonnegative")
    return Fraction.from_float(float(value))


def request(
    cover: np.ndarray,
    regional: np.ndarray,
    kernels: np.ndarray,
    fractions: np.ndarray,
    ppe: np.ndarray,
    taxa: list[str],
    rings: list[str],
) -> dict[str, Any]:
    """Encode each binary64 input at S and regional mass at S**4."""
    if (
        not taxa
        or not rings
        or len(set(taxa)) != len(taxa)
        or len(set(rings)) != len(rings)
    ):
        raise ValueError("declared axes must be nonempty and unique")
    if (
        cover.shape != (len(taxa),)
        or regional.shape != cover.shape
        or ppe.shape != cover.shape
        or fractions.shape != (len(rings),)
        or kernels.shape != (len(rings), len(taxa))
    ):
        raise ValueError("forward axis shape differs")
    values = [
        encode(float(value))
        for array in (cover, regional, kernels, fractions, ppe)
        for value in array.flat
    ]
    scale = math.lcm(*(value.denominator for value in values))

    def integer(value: float, factor: int) -> int:
        scaled = encode(value) * factor
        assert scaled.denominator == 1
        return scaled.numerator

    ring_fractions = [integer(float(fraction), scale) for fraction in fractions]
    ring_rows = [
        {"name": name, "fraction": fraction}
        for name, fraction in zip(rings, ring_fractions, strict=True)
    ]
    taxon_rows = []
    masses = []
    for index, name in enumerate(taxa):
        c = integer(float(cover[index]), scale)
        p = integer(float(ppe[index]), scale)
        reg = integer(float(regional[index]), scale**4)
        k = [integer(float(value), scale) for value in kernels[:, index]]
        taxon_rows.append(
            {"name": name, "cover": c, "productivity": p, "regional": reg, "kernels": k}
        )
        masses.append(
            reg
            + c
            * p
            * sum(
                fraction * kernel
                for fraction, kernel in zip(ring_fractions, k, strict=True)
            )
        )
    return {
        "rings": ring_rows,
        "taxa": taxon_rows,
        "masses": masses,
        "denominator": sum(masses),
    }


def require_source_axes(
    payload: dict[str, Any], expected_taxa: list[str], expected_rings: list[str]
) -> None:
    """Bind declared ordered labels to independently loaded source axes."""
    if [row["name"] for row in payload["taxa"]] != expected_taxa or [
        row["name"] for row in payload["rings"]
    ] != expected_rings:
        raise ValueError("declared source axis differs")


def require_source_kernel(supplied: np.ndarray, original: np.ndarray) -> None:
    if supplied.shape != original.shape or not np.array_equal(supplied, original):
        raise ValueError("source kernel axis differs")


def checked(executable: Path, payload: object) -> bool:
    result = subprocess.run(
        [str(executable)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (result.returncode, result.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("forward checker returned an invalid response")
    return result.returncode == 0


def split_hypothetical_shell(
    kernels: np.ndarray,
    fractions: np.ndarray,
    ring_names: list[str],
    index: int,
    areas: tuple[Fraction, Fraction, Fraction],
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Split a represented kernel exactly under an explicit positive-area premise."""
    parent, left, right = areas
    if min(parent, left, right) <= 0 or left + right != parent:
        raise ValueError("Hypothetical shell areas must be positive and additive")
    if not 0 <= index < len(ring_names) or len(ring_names) != len(fractions):
        raise ValueError("Shell axis differs")
    half = kernels[index] / 2
    if any(
        Fraction.from_float(float(value)) * 2 != Fraction.from_float(float(original))
        for value, original in zip(half, kernels[index], strict=True)
    ):
        raise ValueError("Shell kernel split is not exactly represented")
    split_kernels = np.concatenate(
        (kernels[:index], half[None, :], half[None, :], kernels[index + 1 :]), axis=0
    )
    split_fractions = np.concatenate(
        (
            fractions[:index],
            fractions[index : index + 1],
            fractions[index : index + 1],
            fractions[index + 1 :],
        )
    )
    split_names = (
        ring_names[:index]
        + [ring_names[index] + ":left", ring_names[index] + ":right"]
        + ring_names[index + 1 :]
    )
    return split_kernels, split_fractions, split_names


def test_c0024_forward_mass_and_axis_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    checker = os.environ.get("BIJUX_LRA_FORWARD_MASS_CHECKER")
    if checker is None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            pytest.fail("hosted forward check requires the compiled checker")
        pytest.skip("compiled forward checker not supplied")
    for name, digest in PINS.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    local, regional_data, parameters, rings_df = load_love_example()
    assert local.columns.tolist() == regional_data.columns.tolist()
    pollen_source = json.loads(
        (
            ROOT
            / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexamplePollen.json"
        ).read_bytes()
    )
    ring_source = json.loads(
        (
            ROOT
            / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/resources/data/LOVEexampleRings.json"
        ).read_bytes()
    )
    taxa = pollen_source["LOVEexamplePollen"]["columns"]
    source_rings = ring_source["LOVEexampleRings"]["index"]
    assert local.columns[1:].tolist() == taxa
    assert len(taxa) == len(set(taxa)) == 10
    assert rings_df.index.tolist() == source_rings
    captures = []
    owner = cast(Any, optimized)._deposition_components

    def observe(*args: Any) -> tuple[np.ndarray, np.ndarray]:
        local_mass, total_mass = owner(*args)
        captures.append(
            (
                [np.asarray(arg).copy() for arg in args],
                local_mass.copy(),
                total_mass.copy(),
            )
        )
        return local_mass, total_mass

    monkeypatch.setattr(optimized, "_deposition_components", observe)
    params = dict(parameters)
    params["error"] = False
    candidates = np.array([np.full(10, 0.5), np.linspace(0.1, 0.9, 10)])
    with pytest.warns(UserWarning, match="Terrestrial area"):
        result = optimized.LOVEoptim(
            local,
            regional_data,
            params,
            rings_df,
            10,
            repeats=2,
            stochastic=False,
            return_samples=True,
            optimizer=ReplayOptimizer(candidates),
        )
    monkeypatch.setattr(optimized, "_deposition_components", owner)
    actual = flatten(
        {
            "cover": result["cover"],
            "pollenpercentages": result["pollenpercentages"],
            "mBestValue": result["mBestValue"],
        }
    )
    with (
        ROOT
        / "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0024.csv"
    ).open(newline="") as stream:
        expected = np.asarray([float(row["value"]) for row in csv.DictReader(stream)])
    assert actual.shape == expected.shape == (620,)
    np.testing.assert_array_equal(np.isnan(actual), np.isnan(expected))
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=3e-8, equal_nan=True)
    assert len(captures) == 32
    executable = Path(checker)
    admitted_public = refused_public = 0
    split_checked = False
    for arrays, actual_local, actual_total in captures:
        cover, regional, kernels, fractions, ppe = arrays
        ring_names = source_rings[: len(fractions)]
        payload = request(cover, regional, kernels, fractions, ppe, taxa, ring_names)
        require_source_axes(payload, taxa, ring_names)
        assert checked(executable, payload)
        exact_mass = [
            Fraction(value, payload["denominator"]) for value in payload["masses"]
        ]
        independently_computed = [
            encode(float(regional[t]))
            + encode(float(cover[t]))
            * encode(float(ppe[t]))
            * sum(
                (
                    encode(float(kernels[r, t])) * encode(float(fractions[r]))
                    for r in range(len(fractions))
                ),
                Fraction(),
            )
            for t in range(len(taxa))
        ]
        assert all(value >= 0 for value in independently_computed)
        assert exact_mass == [
            value / sum(independently_computed, Fraction())
            for value in independently_computed
        ]
        assert sum(exact_mass, Fraction()) == 1
        assert all(value >= 0 for value in exact_mass)
        np.testing.assert_allclose(
            np.asarray([float(value) for value in exact_mass]),
            actual_total / actual_total.sum(),
            rtol=1e-12,
            atol=1e-15,
        )
        assert np.isfinite(actual_local).all()
        if np.all(fractions <= 1):
            public = forward_deposition(cover, regional, kernels, fractions, ppe)
            np.testing.assert_allclose(
                public.local_deposition, actual_local, rtol=1e-12, atol=1e-15
            )
            np.testing.assert_allclose(
                public.pollen_fraction,
                np.asarray([float(value) for value in exact_mass]),
                rtol=1e-12,
                atol=1e-15,
            )
            admitted_public += 1
            if not split_checked and np.any(
                (fractions > 0) & np.any(kernels > 0, axis=1)
            ):
                shell = int(
                    np.flatnonzero((fractions > 0) & np.any(kernels > 0, axis=1))[0]
                )
                split_k, split_f, split_names = split_hypothetical_shell(
                    kernels,
                    fractions,
                    ring_names,
                    shell,
                    (Fraction(2), Fraction(1), Fraction(1)),
                )
                split_payload = request(
                    cover, regional, split_k, split_f, ppe, taxa, split_names
                )
                require_source_axes(split_payload, taxa, split_names)
                assert checked(executable, split_payload)
                split_exact = [
                    Fraction(value, split_payload["denominator"])
                    for value in split_payload["masses"]
                ]
                assert split_exact == exact_mass
                split_result = forward_deposition(
                    cover, regional, split_k, split_f, ppe
                )
                np.testing.assert_allclose(
                    split_result.pollen_fraction,
                    public.pollen_fraction,
                    rtol=1e-12,
                    atol=1e-15,
                )
                changed_split = deepcopy(split_payload)
                changed_split["taxa"][0]["kernels"][shell] += 1
                assert not checked(executable, changed_split)
                with pytest.raises(ValueError, match="positive and additive"):
                    split_hypothetical_shell(
                        kernels,
                        fractions,
                        ring_names,
                        shell,
                        (Fraction(1), Fraction(0), Fraction(1)),
                    )
                split_checked = True
        else:
            with pytest.raises(ValidationError, match="terrestrial_fraction"):
                forward_deposition(cover, regional, kernels, fractions, ppe)
            refused_public += 1
    assert admitted_public and refused_public and split_checked
    # These synthetic kernels deliberately violate the additive split premise.
    synthetic_cover = np.array([0.5, 0.5])
    synthetic_regional = np.array([0.0, 0.0])
    synthetic_ppe = np.array([1.0, 1.0])
    parent = forward_deposition(
        synthetic_cover,
        synthetic_regional,
        np.array([[2.0, 1.0]]),
        np.array([1.0]),
        synthetic_ppe,
    )
    nonadditive = forward_deposition(
        synthetic_cover,
        synthetic_regional,
        np.array([[1.0, 0.5], [1.0, 1.0]]),
        np.array([1.0, 1.0]),
        synthetic_ppe,
    )
    assert not np.allclose(parent.pollen_fraction, nonadditive.pollen_fraction)
    original_synthetic = request(
        synthetic_cover,
        synthetic_regional,
        np.array([[2.0, 1.0]]),
        np.array([1.0]),
        synthetic_ppe,
        ["a", "b"],
        ["shell"],
    )
    changed_synthetic = request(
        synthetic_cover,
        synthetic_regional,
        np.array([[1.0, 0.5], [1.0, 1.0]]),
        np.array([1.0, 1.0]),
        synthetic_ppe,
        ["a", "b"],
        ["left", "right"],
    )
    assert checked(executable, original_synthetic) and checked(
        executable, changed_synthetic
    )
    assert [
        Fraction(value, original_synthetic["denominator"])
        for value in original_synthetic["masses"]
    ] != [
        Fraction(value, changed_synthetic["denominator"])
        for value in changed_synthetic["masses"]
    ]
    first = captures[0][0]
    original = request(
        first[0],
        first[1],
        first[2],
        first[3],
        first[4],
        taxa,
        source_rings[: len(first[3])],
    )
    assert original["rings"][0]["fraction"] == 0
    zero_gate = deepcopy(original)
    for taxon in zero_gate["taxa"]:
        taxon["kernels"][0] += 1
    assert checked(executable, zero_gate)
    changed = deepcopy(original)
    changed["taxa"][0]["regional"] += 1
    assert not checked(executable, changed)
    changed = deepcopy(original)
    changed["rings"].pop()
    assert not checked(executable, changed)
    changed = deepcopy(original)
    changed["denominator"] = 0
    assert not checked(executable, changed)
    changed = deepcopy(original)
    changed["taxa"][0]["name"] = ""
    assert not checked(executable, changed)
    changed = deepcopy(original)
    changed["taxa"][0], changed["taxa"][1] = changed["taxa"][1], changed["taxa"][0]
    changed["masses"][0], changed["masses"][1] = (
        changed["masses"][1],
        changed["masses"][0],
    )
    assert checked(executable, changed)
    with pytest.raises(ValueError, match="source axis"):
        require_source_axes(changed, taxa, source_rings[: len(captures[0][0][3])])
    square = np.array([[1.0, 2.0], [3.0, 5.0]])
    square_request = request(
        np.array([0.5, 0.5]),
        np.array([0.2, 0.4]),
        square,
        np.array([1.0, 0.5]),
        np.array([1.0, 2.0]),
        ["a", "b"],
        ["r0", "r1"],
    )
    assert checked(executable, square_request)
    zero_shell = deepcopy(square_request)
    zero_shell["rings"].append({"name": "r2", "fraction": 1})
    for taxon in zero_shell["taxa"]:
        taxon["kernels"].append(0)
    assert checked(executable, zero_shell)
    nonzero_shell = deepcopy(zero_shell)
    nonzero_shell["taxa"][0]["kernels"][-1] = 1
    assert not checked(executable, nonzero_shell)
    transposed = deepcopy(square_request)
    transposed["taxa"][0]["kernels"], transposed["taxa"][1]["kernels"] = (
        [transposed["taxa"][0]["kernels"][0], transposed["taxa"][1]["kernels"][0]],
        [transposed["taxa"][0]["kernels"][1], transposed["taxa"][1]["kernels"][1]],
    )
    assert not checked(executable, transposed)
    with pytest.raises(ValueError, match="kernel axis"):
        require_source_kernel(square.T, square)
    for name, digest in PINS.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest


def test_retained_zero_shell_compact_evidence() -> None:
    report_path = (
        ROOT
        / "docs/report/pollen-reconstruction/author-lra-constrained/ring-support/report.json"
    )
    content = report_path.read_bytes()
    assert (
        hashlib.sha256(content).hexdigest()
        == "73e872e39f961de805c875a2a40d194a44befac3ab0edffb5d94f7ba6a2e7d29"
    )
    report = json.loads(content)
    geometry = report["geometry_proofs"]
    assert len(geometry) == len({row["record_id"] for row in geometry}) == 15
    assert all(
        row["source_lower_distance_m"] == row["source_upper_distance_m"] == 1000
        and row["conditional_kernel_value"] == 0
        and row["forward_inputs_equal_under_zero_row"] is True
        and row["homogeneous_same_cover_required"] is True
        for row in geometry
    )
    requests = report["request_equivalences"]
    assert (
        len(requests) == len({row["original_request_sha256"] for row in requests}) == 39
    )
    assert all(row["ring0_equals_ring1_cover"] is True for row in requests)
    assert report["summary"]["nominal_probability_value_projections"] == 675
    assert report["summary"]["new_forward_calls"] == 0
    assert report["summary"]["new_prediction_manifests_executed"] is False


def test_retained_zero_shell_external_trace() -> None:
    configured = os.environ.get("BIJUX_RING_SUPPORT_TRACE")
    if not configured:
        pytest.skip("retained detailed source trace not supplied")
    content = Path(configured).read_bytes()
    assert (
        hashlib.sha256(content).hexdigest()
        == "fa83a2d16b86c9fa81b957ce5110cf7f17b381e542a75238b60d3612e00babbf"
    )
    trace = json.loads(content)
    bridges = trace["request_bridges"]
    selections = trace["selected_support_compositions"]
    assert len(bridges) == len(selections) == 39
    assert {row["original_request_sha256"] for row in bridges} == {
        row["original_request_sha256"] for row in selections
    }
    assert len({tuple(row["composition"]) for row in selections}) == 1
    assert all(
        len(row["composition"]) == 30
        and all(
            math.isfinite(value) and value >= 0 for value in row["composition"].values()
        )
        and math.isclose(sum(row["composition"].values()), 1, abs_tol=1e-12)
        for row in selections
    )
    assert all(
        row["ring0_objective_arguments_equal"] is True
        and row["ring0_jacobian_arguments_equal"] is True
        and len(row["raw_regional_sha256"]) == 64
        for row in bridges
    )
    assert trace["new_forward_calls"] == trace["new_optimizer_calls"] == 0
