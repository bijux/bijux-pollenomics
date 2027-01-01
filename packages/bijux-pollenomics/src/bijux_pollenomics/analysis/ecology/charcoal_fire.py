"""Finite joint fire, forest and charcoal observation histories."""

from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class FireHistory:
    """One joint source-support and response state, with dimensionless amounts."""

    identity: str
    site: str
    chronology: str
    sample_ids: tuple[str, ...]
    initial_forest: Fraction
    fire: tuple[Fraction, ...]
    climate_loss: tuple[Fraction, ...]
    grazing_loss: tuple[Fraction, ...]
    background: tuple[Fraction, ...]
    charcoal_per_fire: Fraction

    def predictions(self) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...]]:
        """Return pollen proxy (forest fraction) and charcoal under this state."""
        n = len(self.sample_ids)
        if (
            any(
                not isinstance(v, str) or not v.strip()
                for v in (self.identity, self.site, self.chronology, *self.sample_ids)
            )
            or not n
            or len(set(self.sample_ids)) != n
            or any(
                len(values) != n
                for values in (
                    self.fire,
                    self.climate_loss,
                    self.grazing_loss,
                    self.background,
                )
            )
            or any(
                type(x) is not Fraction or x < 0
                for x in (
                    self.initial_forest,
                    self.charcoal_per_fire,
                    *self.fire,
                    *self.climate_loss,
                    *self.grazing_loss,
                    *self.background,
                )
            )
            or self.initial_forest > 1
        ):
            raise ValueError(
                "A named, nonnegative joint history with aligned support is required"
            )
        forest = self.initial_forest
        pollen = []
        for fire, climate, grazing in zip(
            self.fire, self.climate_loss, self.grazing_loss, strict=True
        ):
            forest -= fire + climate + grazing
            if forest < 0:
                raise ValueError("The stated forest response leaves [0, 1]")
            pollen.append(forest)
        charcoal = tuple(
            background + self.charcoal_per_fire * fire
            for background, fire in zip(self.background, self.fire, strict=True)
        )
        return tuple(pollen), charcoal


Interval = tuple[Fraction, Fraction] | None


def _compatible(
    values: tuple[Fraction, ...], observations: tuple[Interval, ...]
) -> bool:
    if len(values) != len(observations):
        raise ValueError("Observations must match sample support")
    for interval in observations:
        if interval is None:
            continue
        lo, hi = interval
        if type(lo) is not Fraction or type(hi) is not Fraction or lo < 0 or lo > hi:
            raise ValueError("Observation intervals must be nonnegative exact bounds")
    return all(
        interval is None or interval[0] <= value <= interval[1]
        for value, interval in zip(values, observations, strict=True)
    )


def compatible_histories(
    candidates: tuple[FireHistory, ...],
    *,
    site: str,
    sample_ids: tuple[str, ...],
    pollen: tuple[Interval, ...],
    charcoal: tuple[Interval, ...],
    background: tuple[Interval, ...],
) -> tuple[FireHistory, ...]:
    """Enumerate joint histories compatible with supported observations.

    Independent background evidence is represented by its own intervals;
    None means missing, not zero. Every state retains one shared chronology.
    """
    if not candidates:
        raise ValueError("A unique aligned site and sample roster is required")
    predictions = tuple(state.predictions() for state in candidates)
    if len({x.identity for x in candidates}) != len(candidates) or any(
        x.site != site or x.sample_ids != sample_ids for x in candidates
    ):
        raise ValueError("A unique aligned site and sample roster is required")
    accepted = []
    for state, (predicted_pollen, predicted_charcoal) in zip(
        candidates, predictions, strict=True
    ):
        pollen_ok = _compatible(predicted_pollen, pollen)
        charcoal_ok = _compatible(predicted_charcoal, charcoal)
        background_ok = _compatible(state.background, background)
        if pollen_ok and charcoal_ok and background_ok:
            accepted.append(state)
    return tuple(accepted)


def minimum_fire(
    states: tuple[FireHistory, ...],
) -> tuple[Fraction, FireHistory] | None:
    """Return an attained finite-family lower bound; no compatible state is None."""
    if not states:
        return None
    if any(
        state.site != states[0].site or state.sample_ids != states[0].sample_ids
        for state in states
    ):
        raise ValueError("Fire bounds require common site and sample support")
    for state in states:
        state.predictions()
    witness = min(states, key=lambda state: sum(state.fire, Fraction()))
    return sum(witness.fire, Fraction()), witness


def synthetic_sensitivity_svg() -> str:
    """Render the finite example's source-conditional minimum fire bounds."""
    quarter = Fraction(1, 4)
    histories = (
        FireHistory(
            "no-fire",
            "synthetic-lake",
            "joint-a",
            ("sample",),
            Fraction(1),
            (Fraction(0),),
            (quarter,),
            (Fraction(0),),
            (quarter,),
            Fraction(1),
        ),
        FireHistory(
            "fire",
            "synthetic-lake",
            "joint-b",
            ("sample",),
            Fraction(1),
            (quarter,),
            (Fraction(0),),
            (Fraction(0),),
            (Fraction(0),),
            Fraction(1),
        ),
        FireHistory(
            "quiet-no-fire",
            "synthetic-lake",
            "joint-c",
            ("sample",),
            Fraction(1),
            (Fraction(0),),
            (quarter,),
            (Fraction(0),),
            (Fraction(0),),
            Fraction(1),
        ),
    )

    def bound(background: tuple[Interval, ...]) -> tuple[Fraction, FireHistory] | None:
        return minimum_fire(
            compatible_histories(
                histories,
                site="synthetic-lake",
                sample_ids=("sample",),
                pollen=((Fraction(3, 4), Fraction(3, 4)),),
                charcoal=((quarter, quarter),),
                background=background,
            )
        )

    unqualified = bound((None,))
    qualified = bound(((Fraction(0), Fraction(0)),))
    if unqualified is None or qualified is None:
        raise ValueError("Synthetic sensitivity states must be compatible")
    scale = Fraction(100) / max(unqualified[0], qualified[0], Fraction(1, 4))
    first_height = float(unqualified[0] * scale)
    second_height = float(qualified[0] * scale)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="190" viewBox="0 0 480 190" role="img" aria-label="Synthetic minimum fire sensitivity">
<rect width="480" height="190" fill="white"/>
<path d="M60 25 V140 H440" fill="none" stroke="black"/>
<rect x="105" y="{140 - first_height:g}" width="80" height="{first_height:g}" fill="#a83d28"/>
<rect x="285" y="{140 - second_height:g}" width="80" height="{second_height:g}" fill="#a83d28"/>
<text x="72" y="160" font-size="13">unknown background: {unqualified[0]}</text>
<text x="260" y="160" font-size="13">background 0: {qualified[0]}</text>
<text x="65" y="20" font-size="13">minimum cumulative fire (synthetic units)</text>
</svg>\n"""


if __name__ == "__main__":
    print(synthetic_sensitivity_svg(), end="")
