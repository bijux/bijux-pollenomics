from __future__ import annotations

import math


def cross_proxy_posture(*, sead_count: int, human_count: int, animal_count: int) -> str:
    if sead_count and human_count and animal_count:
        return "pollen_archaeology_human_animal_context"
    if sead_count and human_count:
        return "pollen_archaeology_human_context"
    if sead_count and animal_count:
        return "pollen_archaeology_animal_context"
    if sead_count:
        return "pollen_archaeology_context"
    if human_count or animal_count:
        return "pollen_adna_context"
    return "pollen_model_only"


def number(value) -> float:  # type: ignore[no-untyped-def]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Modeled source value must be a finite number")
    try:
        converted = float(value)
    except OverflowError as exc:
        raise ValueError("Modeled source value must be a finite number") from exc
    if not math.isfinite(converted):
        raise ValueError("Modeled source value must be a finite number")
    return round(converted, 6)


def context_without_pollen(
    *, sead_count: int, human_count: int, animal_count: int
) -> str:
    kinds = [
        label
        for label, count in (
            ("archaeology", sead_count),
            ("human", human_count),
            ("animal", animal_count),
        )
        if count
    ]
    return f"{'_'.join(kinds)}_context" if kinds else "no_cross_proxy_context"
