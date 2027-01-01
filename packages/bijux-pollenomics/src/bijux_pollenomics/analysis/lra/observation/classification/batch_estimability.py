"""Exact temporal-contrast estimability under additive batch effects."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Sample:
    """Sample, physical lake, period and laboratory batch identifiers."""

    identity: str
    lake: str
    period: str
    batch: str


def design_matrix(
    samples: tuple[Sample, ...], reference_batch: str
) -> tuple[tuple[Fraction, ...], ...]:
    """Create intercept, late-period and nonreference batch columns."""
    if (
        not samples
        or any(
            any(
                not isinstance(x, str) or not x.strip()
                for x in (s.identity, s.lake, s.period, s.batch)
            )
            or s.period not in ("early", "late")
            for s in samples
        )
        or len({s.identity for s in samples}) != len(samples)
    ):
        raise ValueError("Named, unique samples with early/late periods are required")
    batches = sorted({s.batch for s in samples})
    if reference_batch not in batches:
        raise ValueError("The reference batch must be represented")
    nonreference = tuple(batch for batch in batches if batch != reference_batch)
    return tuple(
        (
            Fraction(1),
            Fraction(int(s.period == "late")),
            *(Fraction(int(s.batch == b)) for b in nonreference),
        )
        for s in samples
    )


def _rank(rows: tuple[tuple[Fraction, ...], ...]) -> int:
    matrix = [list(row) for row in rows]
    n, m = len(matrix), len(matrix[0])
    rank = 0
    for col in range(m):
        pivot = next((i for i in range(rank, n) if matrix[i][col]), None)
        if pivot is None:
            continue
        matrix[rank], matrix[pivot] = matrix[pivot], matrix[rank]
        scale = matrix[rank][col]
        matrix[rank] = [x / scale for x in matrix[rank]]
        for i in range(rank + 1, n):
            scale = matrix[i][col]
            matrix[i] = [
                a - scale * b for a, b in zip(matrix[i], matrix[rank], strict=True)
            ]
        rank += 1
    return rank


def temporal_contrast_estimable(
    samples: tuple[Sample, ...], reference_batch: str
) -> bool:
    """Check whether the late-minus-early coefficient lies in X's row space."""
    matrix = design_matrix(samples, reference_batch)
    contrast = (Fraction(0), Fraction(1), *(Fraction(0) for _ in matrix[0][2:]))
    return _rank(matrix) == _rank((*matrix, contrast))


def synthetic_batch_svg() -> str:
    """Render the controlled equal-data and interleaved-design comparison."""
    samples = (
        Sample("s1", "lake-1", "early", "A"),
        Sample("s2", "lake-1", "late", "B"),
        Sample("s3", "lake-1", "early", "B"),
        Sample("s4", "lake-1", "late", "A"),
    )
    rows = design_matrix(samples, "A")
    alternative = (Fraction(0), Fraction(1), Fraction(-1))
    differences = tuple(
        sum((x * b for x, b in zip(row, alternative, strict=True)), Fraction())
        for row in rows
    )
    points = " ".join(
        f"{80 + 90 * i},{100 - 50 * float(y):g}" for i, y in enumerate(differences)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="200" viewBox="0 0 480 200" role="img" aria-label="Synthetic batch and temporal contrast">
<rect width="480" height="200" fill="white"/>
<path d="M50 35 V165 H430 M50 100 H430" fill="none" stroke="black"/>
<polyline points="{points}" fill="none" stroke="#174a8b" stroke-width="3"/>
<text x="8" y="54" font-size="12">1</text><text x="8" y="104" font-size="12">0</text><text x="8" y="154" font-size="12">-1</text>
<text x="65" y="185" font-size="12">early A</text><text x="157" y="185" font-size="12">late B</text><text x="242" y="185" font-size="12">early B</text><text x="332" y="185" font-size="12">late A</text>
<text x="55" y="20" font-size="13">Expected log-ratio difference; synthetic units</text>
</svg>\n"""


if __name__ == "__main__":
    print(synthetic_batch_svg(), end="")
