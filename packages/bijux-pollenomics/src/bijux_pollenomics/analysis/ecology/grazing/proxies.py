"""Finite grazing/fire histories with explicitly coupled proxy responses."""

from dataclasses import dataclass
from fractions import Fraction
from html import escape


@dataclass(frozen=True, slots=True)
class History:
    """One joint state and its stated response and shared chronology."""

    identity: str
    site: str
    chronology: str
    initial_open: Fraction
    retention: Fraction
    grazing: tuple[Fraction, ...]
    fire: tuple[Fraction, ...]
    climate: tuple[Fraction, ...]
    fungal_productivity: Fraction
    shared_recovery: Fraction
    charcoal_background: Fraction

    def predictions(
        self,
    ) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], tuple[Fraction, ...]]:
        """Return open fraction, fungal signal and charcoal for each period."""
        if (
            any(
                not isinstance(x, str) or not x or x != x.strip()
                for x in (self.identity, self.site, self.chronology)
            )
            or any(
                type(x) is not Fraction
                for x in (
                    self.initial_open,
                    self.retention,
                    self.fungal_productivity,
                    self.shared_recovery,
                    self.charcoal_background,
                )
            )
            or not 0 <= self.initial_open <= 1
            or not 0 <= self.retention <= 1
            or not 0 <= self.shared_recovery <= 1
            or self.fungal_productivity < 0
            or self.charcoal_background < 0
            or not self.grazing
            or len(self.fire) != len(self.grazing)
            or len(self.climate) != len(self.grazing)
            or any(
                type(x) is not Fraction or x < 0
                for seq in (self.grazing, self.fire, self.climate)
                for x in seq
            )
        ):
            raise ValueError("a named, exact, nonnegative joint history is required")
        current = self.initial_open
        states = []
        for grazing, fire, climate in zip(
            self.grazing, self.fire, self.climate, strict=True
        ):
            current = self.retention * current + grazing + fire + climate
            if not 0 <= current <= 1:
                raise ValueError("an open-cover state falls outside [0,1]")
            states.append(current)
        dung = tuple(
            self.shared_recovery * self.fungal_productivity * value
            for value in self.grazing
        )
        charcoal = tuple(
            self.shared_recovery * value + self.charcoal_background
            for value in self.fire
        )
        return tuple(states), dung, charcoal


@dataclass(frozen=True, slots=True)
class ProxyBounds:
    """Sharp extrema and all witnesses in the admitted finite joint family."""

    histories: tuple[History, ...]
    grazing_min: Fraction
    grazing_max: Fraction
    fire_min: Fraction
    fire_max: Fraction


def bound_histories(
    histories: tuple[History, ...],
    *,
    site: str,
    chronology: str,
    openness: tuple[tuple[Fraction, Fraction] | None, ...],
    dung: tuple[tuple[Fraction, Fraction] | None, ...],
    charcoal: tuple[tuple[Fraction, Fraction] | None, ...],
) -> ProxyBounds | None:
    """Enumerate joint witnesses matching every represented proxy and period.

    None in an observation array denotes unavailable support, not zero. None
    returned for the entire family means that no supplied joint history fits.
    No independence between proxies is inferred from their different labels.
    """
    if (
        not histories
        or not isinstance(site, str)
        or not isinstance(chronology, str)
        or not site
        or not chronology
        or site != site.strip()
        or chronology != chronology.strip()
    ):
        raise ValueError("a named site, chronology and finite histories are required")
    # Validate identities before hashing and preserve each complete joint state.
    for history in histories:
        history.predictions()
    if len({h.identity for h in histories}) != len(histories):
        raise ValueError("history identities must be distinct")
    n = len(histories[0].grazing)
    for values in (openness, dung, charcoal):
        if len(values) != n:
            raise ValueError("all observations must have the same period support")
        for interval in values:
            if interval is not None and (
                type(interval) is not tuple
                or len(interval) != 2
                or any(type(x) is not Fraction for x in interval)
                or not 0 <= interval[0] <= interval[1]
            ):
                raise ValueError(
                    "proxy bounds must be ordered nonnegative rational intervals"
                )
    accepted = []
    for history in histories:
        prediction = history.predictions()
        if (
            history.site != site
            or history.chronology != chronology
            or len(history.grazing) != n
        ):
            raise ValueError(
                "histories must share the named site, chronology and period support"
            )
        if all(
            bound is None or bound[0] <= value <= bound[1]
            for predicted, observed in zip(
                prediction, (openness, dung, charcoal), strict=True
            )
            for value, bound in zip(predicted, observed, strict=True)
        ):
            accepted.append(history)
    if not accepted:
        return None
    grazing = [sum(h.grazing, Fraction()) for h in accepted]
    fire = [sum(h.fire, Fraction()) for h in accepted]
    return ProxyBounds(
        tuple(accepted), min(grazing), max(grazing), min(fire), max(fire)
    )


def synthetic_sensitivity_svg() -> str:
    """Render computed grazing ranges for the public synthetic two-proxy case."""
    half, quarter = Fraction(1, 2), Fraction(1, 4)

    def state(
        name: str, grazing: Fraction, fire: Fraction, productivity: Fraction
    ) -> History:
        return History(
            name,
            "synthetic-lake",
            "shared-clock",
            Fraction(),
            Fraction(),
            (grazing,),
            (fire,),
            (Fraction(),),
            productivity,
            Fraction(1),
            Fraction(),
        )

    histories = (
        state("high", half, Fraction(), Fraction(1)),
        state("low", quarter, quarter, Fraction(2)),
    )
    observed = ((half, half),)
    broad = bound_histories(
        histories,
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=observed,
        charcoal=(None,),
    )
    qualified = bound_histories(
        histories,
        site="synthetic-lake",
        chronology="shared-clock",
        openness=observed,
        dung=observed,
        charcoal=((Fraction(), Fraction()),),
    )
    if broad is None or qualified is None:
        raise ValueError("synthetic comparison unexpectedly has no witness")

    def marker(x: Fraction) -> str:
        return format(float(80 + 400 * x), ".4g")

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="420" height="170" viewBox="0 0 420 170" role="img" aria-label="Synthetic grazing-proxy sensitivity">
<rect width="420" height="170" fill="white"/><path d="M80 20 V130 H360" fill="none" stroke="black"/>
<path d="M{marker(broad.grazing_min)} 60 H{marker(broad.grazing_max)} M{marker(qualified.grazing_min)} 100 H{marker(qualified.grazing_max)}" stroke="#275d40" stroke-width="5"/>
<circle cx="{marker(qualified.grazing_min)}" cy="100" r="4" fill="#275d40"/>
<text x="10" y="16" font-size="13">Synthetic cumulative grazing bounds</text>
<text x="84" y="55" font-size="12">unknown productivity: {escape(str(broad.grazing_min))}–{escape(str(broad.grazing_max))}</text>
<text x="84" y="95" font-size="12">qualified charcoal: {escape(str(qualified.grazing_min))}</text>
</svg>\n'''


if __name__ == "__main__":
    print(synthetic_sensitivity_svg(), end="")
