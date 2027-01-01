"""Exact geometric atom accounting and normalized kernel overlap."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Coverage:
    """Geographic union, summed support, and repeated area in square units."""

    union: Fraction
    summed: Fraction
    repeated: Fraction


@dataclass(frozen=True, slots=True)
class ReceiverSupport:
    """Declared receiver, geometry revision, time support and atom membership."""

    receiver: str
    geometry_revision: str
    period: str
    atoms: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class ReceiverKernel:
    """One declared normalized density on the corresponding receiver support."""

    receiver: str
    geometry_revision: str
    period: str
    version: str
    unit: str
    density: tuple[Fraction, ...]


def coverage(
    areas: tuple[Fraction, ...], supports: tuple[tuple[bool, ...], ...]
) -> Coverage:
    """Count each disjoint atom once for union and once per containing support."""
    if not areas or any(type(a) is not Fraction or a <= 0 for a in areas):
        raise ValueError("positive exact atom areas are required")
    if not supports or any(
        len(row) != len(areas) or any(type(v) is not bool for v in row)
        for row in supports
    ):
        raise ValueError("nonempty supports must align with the atom areas")
    multiplicities = tuple(sum(row[j] for row in supports) for j in range(len(areas)))
    union = sum(
        (a for a, m in zip(areas, multiplicities, strict=True) if m), Fraction()
    )
    summed = sum(
        (a * m for a, m in zip(areas, multiplicities, strict=True)), Fraction()
    )
    return Coverage(union, summed, summed - union)


def kernel_overlap(
    areas: tuple[Fraction, ...], left: tuple[Fraction, ...], right: tuple[Fraction, ...]
) -> Fraction:
    """Integrate the smaller of two nonnegative, area-normalized atom densities."""
    if not areas or any(type(a) is not Fraction or a <= 0 for a in areas):
        raise ValueError("positive exact atom areas are required")
    if any(
        not isinstance(k, tuple)
        or len(k) != len(areas)
        or any(type(v) is not Fraction or v < 0 for v in k)
        for k in (left, right)
    ):
        raise ValueError("kernel densities must align with the atom areas")
    if any(
        sum((a * v for a, v in zip(areas, k, strict=True)), Fraction()) != 1
        for k in (left, right)
    ):
        raise ValueError("each density must integrate to one")
    return sum(
        (a * min(x, y) for a, x, y in zip(areas, left, right, strict=True)), Fraction()
    )


def supported_kernel_overlap(
    areas: tuple[Fraction, ...],
    left: ReceiverSupport,
    right: ReceiverSupport,
    left_kernel: ReceiverKernel | None,
    right_kernel: ReceiverKernel | None,
) -> Fraction | None:
    """Return a dimensionless overlap or None when a kernel is unavailable.

    Areas are square kilometres and densities are inverse square kilometres.
    Declared identities bind the rows; they do not authenticate source data.
    """
    for support in (left, right):
        if not isinstance(support, ReceiverSupport) or any(
            type(x) is not str or not x or x != x.strip()
            for x in (support.receiver, support.geometry_revision, support.period)
        ):
            raise ValueError("complete receiver support identity required")
    if left.geometry_revision != right.geometry_revision or left.period != right.period:
        raise ValueError("receiver geometry revision and period must match")
    coverage(areas, (left.atoms, right.atoms))
    for support, kernel in ((left, left_kernel), (right, right_kernel)):
        if kernel is None:
            continue
        if (
            not isinstance(kernel, ReceiverKernel)
            or (kernel.receiver, kernel.geometry_revision, kernel.period)
            != (support.receiver, support.geometry_revision, support.period)
            or type(kernel.version) is not str
            or not kernel.version
            or kernel.version != kernel.version.strip()
            or kernel.unit != "km^-2"
            or not isinstance(kernel.density, tuple)
            or len(kernel.density) != len(areas)
            or any(type(x) is not Fraction or x < 0 for x in kernel.density)
            or any(
                value and not inside
                for value, inside in zip(kernel.density, support.atoms, strict=True)
            )
            or sum(
                (
                    area * value
                    for area, value in zip(areas, kernel.density, strict=True)
                ),
                Fraction(),
            )
            != 1
        ):
            raise ValueError("kernel identity, support, units or normalization invalid")
    if left_kernel is None or right_kernel is None:
        return None
    return kernel_overlap(areas, left_kernel.density, right_kernel.density)
