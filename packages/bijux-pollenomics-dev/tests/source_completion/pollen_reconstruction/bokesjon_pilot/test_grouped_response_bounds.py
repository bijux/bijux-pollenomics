"""Check attaining grouped-cover bounds and two fixed-response losses."""

import csv
from fractions import Fraction as F
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.rounding_correspondence import (
    PINS,
    ROOT,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.grouped_response import (
    grouped_correction,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.grouped_response_bounds import (
    group_bounds,
    retained_bokesjon_bounds,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def test_attaining_cover_and_distinct_minimax_losses() -> None:
    """One-hot endpoints attain the range and each loss has its own optimum."""
    result = group_bounds(("A", "B"), (F(2), F(6)), F(4), F(2))
    assert (result.minimum_mass, result.maximum_mass) == (F(2, 3), F(2))
    assert (result.minimum_share, result.maximum_share) == (F(1, 4), F(1, 2))
    assert result.minimum_mass_witnesses == (
        "B",
    ) and result.maximum_mass_witnesses == ("A",)
    assert result.absolute_loss_response == F(3)
    assert result.absolute_loss_worst == F(2, 3)
    assert result.relative_loss_response == F(4)
    assert result.relative_loss_worst == F(1, 2)
    for a in range(11):
        first = F(a, 10)
        mass = 4 * (first / 2 + (1 - first) / 6)
        share = mass / (2 + mass)
        assert result.minimum_mass <= mass <= result.maximum_mass
        assert result.minimum_share <= share <= result.maximum_share
    for fixed in (F(2), F(5, 2), F(3), F(4), F(6)):
        worst_absolute = max(abs(F(4) / fixed - value) for value in (F(2, 3), F(2)))
        worst_relative = max(
            abs(F(4) / fixed - value) / value for value in (F(2, 3), F(2))
        )
        assert worst_absolute >= result.absolute_loss_worst
        assert worst_relative >= result.relative_loss_worst


def test_equal_responses_zero_support_and_admission() -> None:
    """Equal responses collapse the range; zero mass has no effective choice."""
    equal = group_bounds(("A", "B"), (F(3), F(3)), F(3), F(0))
    assert equal.minimum_share == equal.maximum_share == 1
    assert equal.absolute_loss_response == equal.relative_loss_response == 3
    assert equal.absolute_loss_worst == equal.relative_loss_worst == 0
    assert equal.minimum_mass_witnesses == equal.maximum_mass_witnesses == ("A", "B")
    empty = group_bounds(("A", "B"), (F(3), F(4)), F(0), F(2))
    assert empty.minimum_share == empty.maximum_share == 0
    assert empty.absolute_loss_response is None and empty.relative_loss_response is None
    assert empty.minimum_mass_witnesses == empty.maximum_mass_witnesses == ("A", "B")
    with pytest.raises(ValueError, match="zero total"):
        group_bounds(("A",), (F(3),), F(0), F(0))
    with pytest.raises(ValueError, match="identities"):
        group_bounds(("A", "A"), (F(1), F(2)), F(1), F(1))
    with pytest.raises(ValueError, match="positive"):
        group_bounds(("A",), (F(0),), F(1), F(1))
    with pytest.raises(TypeError, match="exact fractions"):
        group_bounds(("A",), (F(1),), F(1), True)  # type: ignore[arg-type]


@pytest.mark.parametrize("changed", tuple(PINS))
def test_retained_bokesjon_owner_and_reveals_consumer(
    tmp_path: Path, changed: str
) -> None:
    """Bind represented source owners without publishing derived values."""
    repository = Path(__file__).resolve().parents[6]
    base = repository / ROOT
    raw = {name: (base / name).read_bytes() for name in PINS}
    if any(sha256(raw[name]).hexdigest() != digest for name, digest in PINS.items()):
        pytest.fail("Retained source identity differs", pytrace=False)
    request = json.loads(raw["request.json"])
    names = request["taxa"]
    sample = request["regional"]["samples"][0]
    counts = sample["counts"]
    ppe = [float(row["ppe"]) for row in request["parameters"]]
    factors = [
        float(row["K"])
        for row in csv.DictReader(
            StringIO(raw["numerical/deposition_factors.csv"].decode())
        )
    ]
    responses = tuple(
        F.from_float(p) * F.from_float(k) for p, k in zip(ppe, factors, strict=True)
    )
    result = retained_bokesjon_bounds(repository, (names[0], names[1]))
    if (
        result.source is None
        or result.source.site_id != sample["site_id"]
        or result.source.sample_id != sample["sample_id"]
        or result.source.bin_id != sample["bin_id"]
        or result.source.raw_evidence_id != sample["raw_evidence_id"]
        or result.source.sha256 != tuple(sorted(PINS.items()))
    ):
        pytest.fail("Retained source owner or receipt differs", pytrace=False)
    original = grouped_correction(
        tuple(F(count) for count in counts), responses, (0, 1), responses[0]
    )
    outside = F(counts[2]) / responses[2]
    share = original.constituent_mass / (outside + original.constituent_mass)
    actual = reveals_cover(counts, ppe, factors, round_digits=None)
    if (
        result.members != tuple(names[:2])
        or not result.minimum_share <= share <= result.maximum_share
        or not np.isclose(
            float(share) * 100, float(actual[0] + actual[1]), atol=1e-10, rtol=0
        )
    ):
        pytest.fail(
            "Retained grouped response or consumer correspondence differs",
            pytrace=False,
        )
    if result.absolute_loss_response == result.relative_loss_response:
        pytest.fail(
            "Retained example does not distinguish the declared losses", pytrace=False
        )
    destination = tmp_path / ROOT
    for name, payload in raw.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload + (b"\n" if name == changed else b""))
    with pytest.raises(ValueError, match="source identity"):
        retained_bokesjon_bounds(tmp_path, (names[0], names[1]))
    with pytest.raises(ValueError, match="distinct retained"):
        retained_bokesjon_bounds(repository, (names[0], names[0]))
