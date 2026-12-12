"""Admission boundaries for the publication bootstrap weighting witness."""

from dataclasses import replace

import numpy as np
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    ValidationError,
    run_reveals_multisite,
)


def test_publication_pooling_admits_repeated_sites_but_refuses_bad_draws(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    config = PublicationRevealsConfig("synthetic-bp-v1")
    # Resampling is with replacement: a repeated site is a valid draw.
    draws = np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))
    result = run_reveals_multisite(
        publication_inputs, config, bootstrap_indices={"recent": draws}
    )
    assert np.isfinite(result.cover.to_numpy()).all()
    with pytest.raises(ValidationError, match="1000,eligible_sites"):
        run_reveals_multisite(
            publication_inputs, config, bootstrap_indices={"recent": draws[:-1]}
        )
    unavailable = draws.copy()
    unavailable[0, 0] = 2
    with pytest.raises(ValidationError, match="unavailable or unknown"):
        run_reveals_multisite(
            publication_inputs, config, bootstrap_indices={"recent": unavailable}
        )


def test_publication_pooling_rejects_duplicate_owners_and_missing_mass(
    publication_inputs: MultisiteRevealsInput,
) -> None:
    with pytest.raises(ValidationError, match="site_ids must be unique"):
        replace(publication_inputs, site_ids=("small", "small"))
    zero_mass = publication_inputs.counts.copy()
    zero_mass[0, 0] = 0
    with pytest.raises(ValidationError, match="positive totals"):
        replace(publication_inputs, counts=zero_mass)
    missing = publication_inputs.counts.copy()
    missing[0, 0, 0] = np.nan
    with pytest.raises(ValidationError, match="positive totals"):
        replace(publication_inputs, counts=missing)
