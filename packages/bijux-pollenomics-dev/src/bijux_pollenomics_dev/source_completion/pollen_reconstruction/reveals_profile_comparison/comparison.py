"""Compare one-bin source and per-site delta outputs on declared site support."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.models.publication import (
    PUBLICATION_PROFILE,
    SINGLE_SITE_DELTA_PROFILE,
)


@dataclass(frozen=True)
class ProfileComparison:
    """Outputs for one represented bin, with no asserted empirical equivalence."""

    time_bin_profile: str
    declared_draw_law: str
    source_profile: str
    delta_profile: str
    source_input_identities: tuple[tuple[str, str], ...]
    delta_input_identities: tuple[tuple[tuple[str, str], ...], ...]
    site_ids: tuple[str, ...]
    physical_site_groups: tuple[str, ...]
    taxon_ids: tuple[str, ...]
    source_cover: tuple[float, ...]
    source_standard_error: tuple[float, ...]
    delta_site_cover: tuple[tuple[float, ...], ...]
    delta_site_standard_error: tuple[tuple[float, ...], ...]
    equal_site_mean_diagnostic: tuple[float, ...]


def compare_profiles(
    inputs: MultisiteRevealsInput,
    groups: Mapping[str, str],
    bootstrap_indices: Mapping[str, object],
    *,
    time_bin_profile: str,
    draw_law: str,
) -> ProfileComparison:
    """Evaluate admitted source and single-site profiles under stated premises.

    One common bin with all supplied sites available is required. Distinct
    caller-declared physical groups are mandatory but are not authenticated.
    The equal-site mean is a diagnostic, not a publication-profile estimator.
    The input snapshot is sequential, not atomic against concurrent mutation.
    """
    if type(inputs) is not MultisiteRevealsInput:
        raise ValueError("standard publication input required")
    site_ids = tuple(inputs.site_ids)
    declared = dict(groups)
    if set(declared) != set(site_ids) or any(
        type(value) is not str or not value.strip() or value != value.strip()
        for value in declared.values()
    ):
        raise ValueError("a physical-site group is required for each site")
    physical = tuple(declared[site] for site in site_ids)
    if len(set(physical)) != len(physical):
        raise ValueError("physical-site aliases cannot be treated as independent")
    if draw_law != "source_site_bootstrap_fixed_ppe":
        raise ValueError("unsupported comparison draw law")
    snapshot = replace(inputs)
    if len(snapshot.bin_ids) != 1 or not snapshot.availability.all():
        raise ValueError("one bin with all declared sites supported is required")
    source = run_reveals_multisite(
        snapshot,
        PublicationRevealsConfig(time_bin_profile),
        bootstrap_indices=bootstrap_indices,
    )
    points = []
    errors = []
    delta_inputs = []
    for index, site in enumerate(snapshot.site_ids):
        single = replace(
            snapshot,
            site_ids=(site,),
            counts=snapshot.counts[index : index + 1],
            availability=snapshot.availability[index : index + 1],
            basin_radius_m=snapshot.basin_radius_m[index : index + 1],
            basin_type=snapshot.basin_type[index : index + 1],
        )
        delta = run_reveals_multisite(
            single,
            PublicationRevealsConfig(
                time_bin_profile, profile=SINGLE_SITE_DELTA_PROFILE
            ),
            bootstrap_indices={},
        )
        points.append(tuple(float(x) for x in delta.cover.iloc[0]))
        errors.append(tuple(float(x) for x in delta.standard_error.iloc[0]))
        delta_inputs.append(tuple(sorted(delta.manifest.inputs.items())))
    return ProfileComparison(
        time_bin_profile=time_bin_profile,
        declared_draw_law=draw_law,
        source_profile=PUBLICATION_PROFILE,
        delta_profile=SINGLE_SITE_DELTA_PROFILE,
        source_input_identities=tuple(sorted(source.manifest.inputs.items())),
        delta_input_identities=tuple(delta_inputs),
        site_ids=site_ids,
        physical_site_groups=physical,
        taxon_ids=tuple(snapshot.taxon_ids),
        source_cover=tuple(float(x) for x in source.cover.iloc[0]),
        source_standard_error=tuple(float(x) for x in source.standard_error.iloc[0]),
        delta_site_cover=tuple(points),
        delta_site_standard_error=tuple(errors),
        equal_site_mean_diagnostic=tuple(float(x) for x in np.mean(points, axis=0)),
    )
