"""Independent exact controls for finite synthetic kernel mixtures."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.kernel_mixtures import (
    MixtureCertificate,
    certify_mixture,
    convex_kernel,
    predict,
)


def test_nonlinear_mixture_is_not_one_family_member() -> None:
    certificate = certify_mixture(((F(0), F(1, 2)), (F(1), F(1, 2))))
    # The third component requires t=1/2, but t²=1/4 rather than 1/2.
    assert certificate.weights == (F(1, 2), F(0), F(1, 2))
    assert certificate.candidate_parameter == F(1, 2)
    assert certificate.second_moment_excess == F(1, 4)
    assert not certificate.represented_by_single_kernel
    assert certify_mixture(((F(1, 2), F(1)),)).weights == (
        F(1, 4),
        F(1, 4),
        F(1, 2),
    )


def test_one_source_can_hide_a_kernel_difference() -> None:
    mixture = certify_mixture(((F(0), F(1, 2)), (F(1), F(1, 2))))
    single = certify_mixture(((F(1, 2), F(1)),))
    assert mixture.weights != single.weights
    assert predict(mixture.weights, (F(1), F(1), F(1))) == predict(
        single.weights, (F(1), F(1), F(1))
    )
    assert predict(mixture.weights, (F(1), F(0), F(0))) != predict(
        single.weights, (F(1), F(0), F(0))
    )


def test_convex_family_and_zero_weight_controls() -> None:
    left, right = convex_kernel(F(0)), convex_kernel(F(1))
    averaged = tuple((a + b) / 2 for a, b in zip(left, right, strict=True))
    assert averaged == convex_kernel(F(1, 2))
    certificate = certify_mixture(((F(0), F(0)), (F(1, 3), F(1))))
    assert certificate.represented_by_single_kernel
    assert certificate.candidate_parameter == F(1, 3)


@pytest.mark.parametrize(
    "components",
    [
        (),
        ((F(0), F(-1)), (F(1), F(2))),
        ((F(2), F(0)), (F(1), F(1))),
        ((F(0), F(1, 2)),),
        ((0.5, F(1)),),
    ],
)
def test_invalid_mixtures_refuse(components: tuple[tuple[object, object], ...]) -> None:
    with pytest.raises(ValueError):
        certify_mixture(components)  # type: ignore[arg-type]


def test_invalid_source_or_kernel_refuses() -> None:
    with pytest.raises(ValueError):
        predict((F(1), F(0), F(0)), (F(0), F(-1), F(0)))
    with pytest.raises(ValueError):
        predict((F(1), F(1), F(0)), (F(0), F(0), F(0)))


def test_inconsistent_certificate_cannot_claim_a_single_family_member() -> None:
    with pytest.raises(ValueError, match="inconsistent"):
        MixtureCertificate((F(1, 2), F(0), F(1, 2)), F(1, 2), F(0))


def test_maintained_love_configuration_selects_one_kernel_method() -> None:
    from bijux_pollenomics_lra.models.configuration import LoveConfig
    from bijux_pollenomics_lra.models.errors import ValidationError

    for method in ("gpm neutral", "lsm unstable"):
        config = LoveConfig(
            "analytical", "lake", 300, 12.9, 1, distance_weighting=method
        )
        assert config.distance_weighting == method
    with pytest.raises(ValidationError):
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            1,
            distance_weighting=["gpm neutral", "lsm unstable"],  # type: ignore[arg-type]
        )
