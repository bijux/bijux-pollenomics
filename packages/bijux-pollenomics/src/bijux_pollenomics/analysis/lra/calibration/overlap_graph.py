"""Exact productivity identification from normalized synthetic plot laws."""

from fractions import Fraction


def identify(
    taxa: tuple[str, ...],
    coefficients: tuple[tuple[Fraction, ...], ...],
    probabilities: tuple[tuple[Fraction, ...], ...],
) -> tuple[tuple[tuple[str, Fraction], ...], ...]:
    """Return each informative graph component, normalized to its first taxon.

    Coefficients are known vegetation times receiver response. Each probability
    row is a complete plot outcome distribution, not a realized count vector.
    Singleton components include taxa unsupported in every plot.
    """
    if (
        not taxa
        or any(not isinstance(t, str) or not t or t != t.strip() for t in taxa)
        or len(set(taxa)) != len(taxa)
        or not coefficients
        or len(coefficients) != len(probabilities)
    ):
        raise ValueError(
            "distinct taxon identities and aligned nonempty plots required"
        )
    graph: list[list[tuple[int, Fraction]]] = [[] for _ in taxa]
    for coeff, prob in zip(coefficients, probabilities, strict=True):
        if (
            len(coeff) != len(taxa)
            or len(prob) != len(taxa)
            or any(type(x) is not Fraction or x < 0 for x in (*coeff, *prob))
            or sum(prob, Fraction()) != 1
            or any((a == 0) != (p == 0) for a, p in zip(coeff, prob, strict=True))
        ):
            raise ValueError("invalid probability or positive-response support")
        support = [i for i, value in enumerate(coeff) if value > 0]
        root = support[0]
        for other in support[1:]:
            ratio = (prob[other] / coeff[other]) / (prob[root] / coeff[root])
            graph[root].append((other, ratio))
            graph[other].append((root, 1 / ratio))
    seen: dict[int, Fraction] = {}
    components = []
    for root in range(len(taxa)):
        if root in seen:
            continue
        seen[root] = Fraction(1)
        pending = [root]
        members = []
        while pending:
            current = pending.pop()
            members.append(current)
            for other, ratio in graph[current]:
                proposed = seen[current] * ratio
                if other in seen:
                    if seen[other] != proposed:
                        raise ValueError("plot ratios are mutually inconsistent")
                else:
                    seen[other] = proposed
                    pending.append(other)
        components.append(tuple((taxa[i], seen[i]) for i in sorted(members)))
    return tuple(components)
