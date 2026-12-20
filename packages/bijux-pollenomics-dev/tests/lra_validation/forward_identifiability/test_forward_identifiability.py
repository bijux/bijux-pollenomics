"""Fixed-response inversion and conditional confounding through LOVE owners."""

from dataclasses import replace
from fractions import Fraction as F
import math
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.forward_identifiability.model import (
    ForwardProfile,
    NamedComposition,
    capture_forward,
    coefficients,
    forward,
    invert,
    rescale_product,
    two_zero_exchange,
    verify_forward,
)
from bijux_pollenomics_lra.reconstruction.forward import forward_deposition
from bijux_pollenomics_lra.reconstruction.optimized import tf


def _profile(regional: tuple[F, ...], local: tuple[F, ...]) -> ForwardProfile:
    taxa = tuple(chr(ord("a") + i) for i in range(len(regional)))
    return ForwardProfile(
        taxa, ("ring-a",), regional, tuple(F(1) for _ in taxa), (local,), (F(1),)
    )


def _host(profile: ForwardProfile, cover: NamedComposition) -> np.ndarray:
    return forward_deposition(
        [float(x) for x in cover.values],
        [float(x) for x in profile.regional],
        [[float(x) for x in row] for row in profile.kernels],
        [float(x) for x in profile.terrestrial],
        [float(x) for x in profile.ppe],
    ).pollen_fraction


def _objective(
    profile: ForwardProfile, cover: NamedComposition, observed: tuple[float, ...]
) -> float:
    return tf(
        [float(x) for x in cover.values],
        [float(x) for x in profile.regional],
        [[float(x) for x in row] for row in profile.kernels],
        [float(x) for x in profile.terrestrial],
        observed,
        [float(x) for x in profile.ppe],
    )


def test_positive_coefficients_are_injective_and_host_axes_match() -> None:
    profile = _profile((F(1, 4), F(1, 2)), (F(1), F(2)))
    for cover in ((F(1, 2), F(1, 2)), (F(0), F(1)), (F(1), F(0))):
        named = NamedComposition(profile.taxa, cover)
        pollen = forward(profile, named)
        assert invert(profile, pollen) == named
        np.testing.assert_allclose(
            _host(profile, named), [float(x) for x in pollen.values], rtol=1e-14, atol=0
        )
    with pytest.raises(ValueError, match="axes differ"):
        coefficients(replace(profile, rings=("ring-a", "ring-b")))
    with pytest.raises(ValueError, match="taxon axis"):
        forward(
            profile, NamedComposition(tuple(reversed(profile.taxa)), (F(1, 2), F(1, 2)))
        )
    with pytest.raises(ValueError, match="simplex"):
        forward(profile, NamedComposition(profile.taxa, (F(1), F(1))))
    with pytest.raises(ValueError, match="inconsistent|simplex"):
        invert(profile, NamedComposition(profile.taxa, (F(1), F(0))))


def test_single_zero_response_can_remain_injective_with_regional_anchor() -> None:
    profile = _profile((F(1), F(1)), (F(0), F(1)))
    original = NamedComposition(profile.taxa, (F(1, 4), F(3, 4)))
    changed = NamedComposition(profile.taxa, (F(1, 2), F(1, 2)))
    pollen = forward(profile, original)
    assert invert(profile, pollen) == original
    assert pollen != forward(profile, changed)
    np.testing.assert_allclose(
        _host(profile, original), [float(x) for x in pollen.values], rtol=1e-14
    )
    assert math.isfinite(_objective(profile, original, (0.25, 0.75)))
    with pytest.raises(ValueError, match="not covered"):
        invert(profile, NamedComposition(profile.taxa, (F(0), F(1))))


def test_hidden_exchange_preserves_forward_output_and_actual_objective() -> None:
    profile = _profile((F(1), F(1), F(1)), (F(1), F(0), F(0)))
    original = NamedComposition(profile.taxa, (F(1, 2), F(1, 4), F(1, 4)))
    alternate = two_zero_exchange(profile, original)
    assert alternate != original and forward(profile, alternate) == forward(
        profile, original
    )
    np.testing.assert_array_equal(_host(profile, original), _host(profile, alternate))
    assert _objective(profile, original, (0.25, 0.5, 0.25)) == _objective(
        profile, alternate, (0.25, 0.5, 0.25)
    )
    with pytest.raises(ValueError, match="not covered"):
        invert(profile, forward(profile, original))
    with pytest.raises(ValueError, match="positive hidden mass"):
        two_zero_exchange(profile, NamedComposition(profile.taxa, (F(1), F(0), F(0))))


def test_one_zero_unanchored_witness_has_infinite_log_objective() -> None:
    profile = _profile((F(0), F(0)), (F(0), F(1)))
    one = NamedComposition(profile.taxa, (F(1, 4), F(3, 4)))
    two = NamedComposition(profile.taxa, (F(1, 2), F(1, 2)))
    assert forward(profile, one) == forward(profile, two)
    assert math.isinf(_objective(profile, one, (0.0, 1.0)))
    with pytest.raises(ValueError, match="not covered"):
        invert(profile, forward(profile, one))
    with pytest.raises(ValueError, match="positive"):
        forward(profile, NamedComposition(profile.taxa, (F(1), F(0))))


def test_ppe_kernel_product_confounding_is_conditional() -> None:
    profile = _profile((F(1), F(1)), (F(2), F(1)))
    cover = NamedComposition(profile.taxa, (F(1, 2), F(1, 2)))
    altered = rescale_product(profile, taxon="a", scale=F(2))
    assert altered != profile and coefficients(altered) == coefficients(profile)
    assert forward(profile, cover) == forward(altered, cover)
    witness = capture_forward(profile, cover)
    verify_forward(profile, witness)
    with pytest.raises(ValueError, match="profile identity"):
        verify_forward(altered, witness)
    with pytest.raises(ValueError, match="profile identity"):
        verify_forward(replace(profile, rings=("changed",)), witness)
    with pytest.raises(ValueError, match="values differ"):
        verify_forward(
            profile,
            replace(witness, pollen=NamedComposition(profile.taxa, (F(1), F(0)))),
        )
    np.testing.assert_array_equal(_host(profile, cover), _host(altered, cover))
    assert _objective(profile, cover, (0.5, 0.5)) == _objective(
        altered, cover, (0.5, 0.5)
    )
    with pytest.raises(ValueError):
        rescale_product(profile, taxon="a", scale=F(0))


def test_pinned_geometry_gpm_symmetry_and_changed_source_refusal(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.lra_validation.forward_identifiability.gpm_source import (
        GEOMETRY,
        REQUEST,
        source_geometry_witness,
    )

    root = Path(__file__).resolve().parents[5]
    witness = source_geometry_witness(root)
    if (
        witness.distance_unit != "m"
        or witness.speed_unit != "m/s"
        or witness.collection_unit_id != 39241
    ):
        pytest.fail("Pinned source identity or units differ", pytrace=False)
    if not np.allclose(
        witness.original, witness.rescaled, rtol=2e-15, atol=0
    ) or not np.allclose(
        witness.original, witness.diffusion_wind_rescaled, rtol=2e-15, atol=0
    ):
        pytest.fail("Represented source geometry scaling differs", pytrace=False)
    r1, r2 = witness.distances_m[1:]
    s1, s2 = witness.original[1:]
    power = math.log((-math.log(s1)) / (-math.log(s2))) / math.log(r1 / r2)
    ratio = (-math.log(s1)) * (2 * power) * math.sqrt(math.pi) / (4 * r1**power)
    if (
        abs(2 * power - witness.turbulence_parameter) > 1e-12
        or abs(ratio - witness.fall_over_wind_diffusion) > 1e-12
    ):
        pytest.fail("Represented GPM coefficient recovery differs", pytrace=False)
    for relative in (REQUEST, GEOMETRY):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / relative).read_bytes())
    (tmp_path / REQUEST).write_bytes((tmp_path / REQUEST).read_bytes() + b" ")
    with pytest.raises(ValueError, match="identity differs"):
        source_geometry_witness(tmp_path)


def test_pinned_optimizer_objective_owner_and_reference() -> None:
    import csv
    from hashlib import sha256

    root = Path(__file__).resolve().parents[5]
    reference = (
        root
        / "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0022.csv"
    )
    raw = reference.read_bytes()
    if (
        sha256(raw).hexdigest()
        != "56971cc1a8cdfc2c45d1941fcf1bb6b5d80b41d0061643eca7b75970e6dfbf6f"
    ):
        pytest.fail("Pinned objective source differs", pytrace=False)
    import io

    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    if len(rows) != 1 or rows[0]["kind"] != "numeric":
        pytest.fail("Pinned objective row differs", pytrace=False)
    candidate = np.linspace(0.1, 0.9, 10)
    region = np.linspace(0.02, 0.11, 10)
    kernel = np.vstack([np.linspace(0.1, 0.3, 10), np.linspace(0.2, 0.4, 10)])
    fraction = np.array([0.5, 1.0])
    observed = np.linspace(0.03, 0.12, 10)
    ppe = np.linspace(0.5, 2.0, 10)
    if (
        abs(
            tf(candidate, region, kernel, fraction, observed, ppe)
            - float(rows[0]["value"])
        )
        > 3e-10
    ):
        pytest.fail("Maintained objective differs from pinned reference", pytrace=False)
