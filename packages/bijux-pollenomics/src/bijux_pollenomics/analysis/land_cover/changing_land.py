"""Decompose mean cover across changing physical land support."""

from fractions import Fraction


def decompose(
    common: Fraction,
    exited: Fraction,
    entered: Fraction,
    common_before: Fraction,
    common_after: Fraction,
    exited_cover: Fraction | None,
    entered_cover: Fraction | None,
) -> tuple[Fraction, Fraction, Fraction, Fraction, Fraction, Fraction]:
    """Return old/new means and common change, reweighting, entry and exit."""
    values = (common, exited, entered, common_before, common_after)
    if (
        any(type(x) is not Fraction for x in values)
        or common <= 0
        or exited < 0
        or entered < 0
        or not 0 <= common_before <= 1
        or not 0 <= common_after <= 1
        or (
            exited > 0
            and (type(exited_cover) is not Fraction or not 0 <= exited_cover <= 1)
        )
        or (
            entered > 0
            and (type(entered_cover) is not Fraction or not 0 <= entered_cover <= 1)
        )
        or (exited == 0 and exited_cover is not None)
        or (entered == 0 and entered_cover is not None)
    ):
        raise ValueError("positive common area and compatible exact cover are required")
    exited_mass = exited * exited_cover if exited_cover is not None else Fraction()
    entered_mass = entered * entered_cover if entered_cover is not None else Fraction()
    before_area = common + exited
    after_area = common + entered
    before = (common * common_before + exited_mass) / before_area
    after = (common * common_after + entered_mass) / after_area
    local_change = common * (common_after - common_before) / before_area
    reweight = common * common_after * (1 / after_area - 1 / before_area)
    entry = entered_mass / after_area
    exit_effect = -exited_mass / before_area
    return before, after, local_change, reweight, entry, exit_effect
