"""Independent exact integral of piecewise-linear cover on oriented depth knots."""

from fractions import Fraction

Q = Fraction
Knot = tuple[Q, Q, Q]


def oriented_cover_integral(knots: tuple[Knot, ...]) -> Q:
    """Integrate cover against increasing BP age along either depth orientation.

    Each knot is (depth, age BP, cover). Age and cover are linear between
    adjacent knots. Depth may increase or decrease, but cannot reverse within
    one history; the supplied order must advance toward older BP ages.
    """
    if (
        not isinstance(knots, tuple)
        or len(knots) < 2
        or any(
            not isinstance(knot, tuple)
            or len(knot) != 3
            or any(type(value) is not Q for value in knot)
            or not 0 <= knot[2] <= 1
            for knot in knots
        )
    ):
        raise ValueError("at least two exact depth, age and cover knots are required")
    first_delta = knots[1][0] - knots[0][0]
    if not first_delta:
        raise ValueError("depth must be strictly monotone")
    for left, right in zip(knots, knots[1:], strict=False):
        if (right[0] - left[0]) * first_delta <= 0 or right[1] <= left[1]:
            raise ValueError("depth orientation and increasing BP support are required")
    return sum(
        (
            (a[2] + b[2]) * (b[1] - a[1]) / 2
            for a, b in zip(knots, knots[1:], strict=False)
        ),
        Q(0),
    )
