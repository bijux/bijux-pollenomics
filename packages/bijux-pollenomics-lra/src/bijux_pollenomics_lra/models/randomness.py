"""Record generated entropy actually consumed by numerical workflow stages."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

import numpy as np

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LoveMethod,
    RegionalDrawLoveConfig,
)


def stage_entropy(
    seed: Any, *, required: bool
) -> tuple[Any, Callable[[], dict[str, object]]]:
    """Capture consumed entropy without changing the requested seed.

    The returned generator is the same object passed into the numerical owner.
    A receipt is emitted only when that owner advances its random state.
    This covers numerical randomness, not unrelated external callbacks.
    """
    if seed is not None or not required:
        return seed, dict
    entropy = cast(int, np.random.SeedSequence().entropy)
    generator = np.random.default_rng(entropy)
    initial_state = generator.bit_generator.state

    def receipt() -> dict[str, object]:
        if generator.bit_generator.state == initial_state:
            return {}
        return {
            "effective_rng_entropy": entropy,
            "effective_rng_entropy_contract": "numpy-seedsequence-entropy-v1",
        }

    return generator, receipt


def love_stage_entropy(
    config: LoveConfig | RegionalDrawLoveConfig, replay_candidates: object | None
) -> tuple[Any, Callable[[], dict[str, object]]]:
    """Include randomized optimization even when model sampling is deterministic."""
    random_optimizer = (
        config.method == LoveMethod.OPTIMIZED.value
        and isinstance(config, LoveConfig)
        and config.optimizer_backend == "scipy.differential_evolution"
        and replay_candidates is None
    )
    return stage_entropy(config.seed, required=config.stochastic or random_optimizer)
