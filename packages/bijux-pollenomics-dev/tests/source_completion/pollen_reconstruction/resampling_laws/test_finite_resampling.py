"""Exercise declared resampling laws and the retained pooled consumer."""

from fractions import Fraction as F
from itertools import product
import json
from math import comb
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.grain_resampling import (
    grain_resampling,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.resampling_laws import (
    bokesjon,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.resampling_laws.bokesjon import (
    run_bokesjon,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.resampling_laws.finite import (
    Core,
    Member,
    clumped_counts,
    finite_bootstrap,
    seeded_draws,
)


def test_clumped_grains_have_declared_covariance_and_conserve_mass() -> None:
    p, groups, size = F(2, 5), 3, 4
    clumped = clumped_counts(
        owner="sample-a", probability=p, groups=groups, grains_per_group=size
    ).outcomes
    independent = clumped_counts(
        owner="sample-a", probability=p, groups=groups * size, grains_per_group=1
    ).outcomes
    assert sum((mass for _, mass in clumped), F()) == 1
    mean = sum((count * mass for count, mass in clumped), F())
    variance = sum(((count - mean) ** 2 * mass for count, mass in clumped), F())
    independent_variance = sum(
        ((count - mean) ** 2 * mass for count, mass in independent), F()
    )
    assert mean == groups * size * p
    assert variance == groups * size**2 * p * (1 - p)
    assert independent_variance == groups * size * p * (1 - p)
    assert [mass for _, mass in independent] == [
        F(comb(groups * size, k)) * p**k * (1 - p) ** (groups * size - k)
        for k in range(groups * size + 1)
    ]
    assert (
        clumped_counts(
            owner="sample-a", probability=F(0), groups=1, grains_per_group=1
        ).outcomes[0][1]
        == 1
    )
    with pytest.raises(ValueError):
        clumped_counts(owner="sample-a", probability=F(2), groups=1, grains_per_group=1)


def test_independent_grain_comparator_matches_maintained_consumer() -> None:
    """A binary64-exact small panel gives the same declared independent law."""
    maintained = grain_resampling([2, 2], [1.0, 1.0], [1.0, 1.0])
    assert maintained["first_probability_binary64"] == (0.5).hex()
    independent = clumped_counts(
        owner="sample-a", probability=F(1, 2), groups=4, grains_per_group=1
    )
    mean = sum((count * mass for count, mass in independent.outcomes), F())
    variance = sum(
        ((count - mean) ** 2 * mass for count, mass in independent.outcomes), F()
    )
    assert F(maintained["betula_mean_percent"]["lower"]) == mean * 25
    assert (
        F(maintained["betula_population_variance_percent_squared"]["lower"])
        == variance * 625
    )
    assert maintained["seeded_replay"]["draws"] == 64


def test_nonuniform_owner_and_unequal_core_ratio_match_exhaustive_oracle() -> None:
    cores = (
        Core("one", (Member("a", (1, 0)), Member("b", (0, 1)))),
        Core("two", (Member("c", (8, 0)),)),
    )
    weights = (("one", F(1, 2)), ("two", F(1, 2)))
    outcomes = finite_bootstrap(cores, unit="physical_core", weights=weights, draws=2)
    counts = {"one": (1, 1), "two": (8, 0)}
    expected = sum(
        (
            F(1, 4)
            * F(
                sum(counts[name][0] for name in pair),
                sum(sum(counts[name]) for name in pair),
            )
            for pair in product(counts, repeat=2)
        ),
        F(),
    )
    assert sum((row.probability for row in outcomes), F()) == 1
    assert (
        sum((row.probability * row.first_fraction for row in outcomes), F()) == expected
    )
    assert expected != F(
        9, 10
    )  # Ratio of expected pooled counts is not the expected ratio.
    owner_weights = (("a", F(1, 2)), ("b", F(1, 4)), ("c", F(1, 4)))
    nonuniform = finite_bootstrap(
        cores, unit="sample_owner", weights=owner_weights, draws=2
    )
    uniform = finite_bootstrap(
        cores,
        unit="sample_owner",
        weights=tuple((name, F(1, 3)) for name in ("a", "b", "c")),
        draws=2,
    )
    assert sum(
        (row.probability * row.first_fraction for row in nonuniform), F()
    ) != sum((row.probability * row.first_fraction for row in uniform), F())
    assert sum((row.probability for row in nonuniform), F()) == 1


def test_owner_identity_order_and_seed_controls() -> None:
    first = Core("one", (Member("b", (0, 1)), Member("a", (1, 0))))
    second = Core("two", (Member("c", (8, 0)),))
    weights = (("a", F(1, 2)), ("b", F(1, 4)), ("c", F(1, 4)))
    expected = seeded_draws(
        (first, second),
        seed=19,
        unit="sample_owner",
        weights=weights,
        draws=2,
        replicates=30,
    )
    assert expected == seeded_draws(
        (second, Core("one", tuple(reversed(first.members)))),
        seed=19,
        unit="sample_owner",
        weights=weights,
        draws=2,
        replicates=30,
    )
    assert expected != seeded_draws(
        (first, second),
        seed=20,
        unit="sample_owner",
        weights=weights,
        draws=2,
        replicates=30,
    )
    with pytest.raises(ValueError, match="Duplicate physical core"):
        finite_bootstrap(
            (first, first), unit="physical_core", weights=(("one", F(1)),), draws=1
        )
    with pytest.raises(ValueError, match="Duplicate sample owner"):
        seeded_draws(
            (first, Core("other", (Member("a", (1, 1)),))),
            seed=1,
            unit="sample_owner",
            weights=weights,
            draws=2,
            replicates=30,
        )
    with pytest.raises(ValueError, match="identities"):
        finite_bootstrap(
            (first, second),
            unit="sample_owner",
            weights=(("x", F(1)), ("b", F(0)), ("c", F(0))),
            draws=1,
        )


def test_retained_single_core_replays_actual_pooled_reconstruction(
    tmp_path: Path,
) -> None:
    root = Path(__file__).resolve().parents[6]
    result = run_bokesjon(root, tmp_path / "source-host", seed=19, replicates=12)
    assert result["population"].identity == "neotoma:collection-unit:39241"
    assert len(result["population"].members) == 3
    assert result["seed"] == 19 and len(result["draws"]) == 12
    reordered = Core(
        result["population"].identity, tuple(reversed(result["population"].members))
    )
    canonical_draws = seeded_draws(
        (reordered,),
        unit="sample_owner",
        weights=tuple(reversed(result["probabilities"])),
        draws=3,
        replicates=12,
        seed=19,
    )
    assert canonical_draws == tuple(row["sample_owners"] for row in result["draws"])
    assert len(result["product_manifests"]) == 4
    assert all(len(row["sample_owners"]) == 3 for row in result["draws"])
    assert all(sum(row["pooled_counts"]) > 0 for row in result["draws"])
    assert {law.owner for law in result["clumped_owner_examples"]} == {
        member.owner for member in result["population"].members
    }
    assert len(result["core_block_outcomes"]) == 1
    assert result["core_block_outcomes"][0].probability == 1
    weights = tuple(
        (member.owner, F(index + 1, 6))
        for index, member in enumerate(result["population"].members)
    )
    changed = run_bokesjon(
        root,
        tmp_path / "source-host-nonuniform",
        seed=20,
        replicates=12,
        owner_weights=weights,
    )
    assert changed["source_sha256"] == result["source_sha256"]
    assert changed["population"] == result["population"]
    assert changed["draws"] != result["draws"]
    assert (
        changed["exact_declared_adjusted_fraction"]
        != changed["exact_uniform_adjusted_fraction"]
    )
    assert "no multisite" in result["scope"].lower()


def test_receipt_entry_point_serializes_source_draws(tmp_path: Path) -> None:
    """The actual command preserves the declared population and draw receipt."""
    root = Path(__file__).resolve().parents[6]
    output = tmp_path / "receipt-host"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.resampling_laws",
            "--repository",
            str(root),
            "--output",
            str(output),
            "--seed",
            "19",
            "--replicates",
            "4",
            "--owner-weight",
            "552419=1/2",
            "--owner-weight",
            "552422=1/3",
            "--owner-weight",
            "552421=1/6",
        ],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    receipt = json.loads((output / "resampling-receipt.json").read_bytes())
    assert receipt["population"]["identity"] == "neotoma:collection-unit:39241"
    assert receipt["seed"] == 19 and len(receipt["draws"]) == 4
    assert receipt["probabilities"][0][1] == {"numerator": 1, "denominator": 2}
    assert receipt["draws"][0]["sample_owners"]


@pytest.mark.parametrize("bad", [[float("nan"), 0.0], [50.0, float("nan")]])
def test_source_draw_rejects_nonfinite_engine_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad: list[float]
) -> None:
    """The draw boundary requires finite output on both named taxon axes."""
    root = Path(__file__).resolve().parents[6]
    monkeypatch.setattr(bokesjon, "reveals_cover", lambda *_args, **_kwargs: bad)
    with pytest.raises(ValueError, match="Pooled draw differs"):
        bokesjon.run_bokesjon(root, tmp_path / "bad-draw", seed=19, replicates=1)
