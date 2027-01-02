"""Independent exhaustive checker for a small hybrid rotation certificate."""

from itertools import product

from .hybrid import History, RotationFrame


def check(frame: RotationFrame, claimed: tuple[History, ...]) -> None:
    """Verify complete history membership by enumerating the full Cartesian frame.

    This checker independently evaluates every annual mode and climate tuple;
    it does not consume the producer's traversal or its feasibility decisions.
    An empty accepted claim is therefore an exclusion only for this finite model.
    """
    accepted = set()
    for modes in product(*frame.allowed):
        if not frame.minimum <= modes.count("C") <= frame.maximum:
            continue
        if any(
            left == "A" and right != "A"
            for left, right in zip(modes, modes[1:], strict=False)
        ):
            continue
        for climate in product((0, 1), repeat=len(frame.years)):
            level = 2
            levels = []
            for mode, weather in zip(modes, climate, strict=True):
                if mode == "C":
                    level -= 1
                elif mode == "F":
                    level = min(2, level + weather)
                if level < 0:
                    break
                levels.append(level)
            else:
                accepted.add(History(modes, climate, tuple(levels)))
    if len(set(claimed)) != len(claimed) or set(claimed) != accepted:
        raise ValueError(
            "Certificate does not exactly match the finite admissible histories"
        )
