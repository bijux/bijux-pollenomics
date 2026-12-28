"""Check the source-bound author qualification and exact finite-law witness."""

from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.method_certification import (
    author_site_ppe_qualification as qualification,
)
from bijux_pollenomics_dev.source_completion.method_certification.ppe_law_sensitivity import (
    compare_positive_laws,
)


def test_exact_equal_moment_counterexample() -> None:
    witness = compare_positive_laws(Fraction(2), Fraction(1), Fraction(1), Fraction(1))
    assert witness["absolute_difference"] == "1/120"
    assert witness["range_over_these_two_laws"] == ["11/30", "3/8"]
    laws = witness["laws"]
    assert isinstance(laws, list)
    for law in laws:
        atoms = [(Fraction(a["ppe"]), Fraction(a["probability"])) for a in law["atoms"]]
        assert all(value > 0 and weight > 0 for value, weight in atoms)
        assert tuple(
            sum(weight * value**power for value, weight in atoms) for power in range(3)
        ) == (1, 2, 5)
    assert laws[0]["expected_cover"] != laws[1]["expected_cover"]


def test_author_moments_rejoin_permuted_native_covariance_labels() -> None:
    inputs = {
        qualification.MEANS: b"label,ppe\nUlmus,3\nBetula,2\n",
        qualification.COVARIANCE: b"label,Ulmus,Betula\nBetula,0.5,1\nUlmus,2,0.5\n",
    }
    means, covariance = qualification._moments(inputs, ("Betula", "Ulmus"))
    np.testing.assert_array_equal(means, [2.0, 3.0])
    np.testing.assert_array_equal(covariance, [[1.0, 0.5], [0.5, 2.0]])
    inputs[qualification.COVARIANCE] = inputs[qualification.COVARIANCE].replace(
        b"label,Ulmus,Betula", b"label,Ulmus,Ulmus"
    )
    with pytest.raises(ValueError, match="source axes differ"):
        qualification._moments(inputs, ("Betula", "Ulmus"))


def test_author_site_ppe_qualification_replays_exact_retained_draws() -> None:
    source = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if source is None:
        pytest.skip("An authorized author-reference root was not selected")
    repository = Path(__file__).resolve().parents[5]
    retained = json.loads(
        (repository / qualification.ACCOUNT / "report.json").read_bytes()
    )
    result = qualification.qualify(Path(source), repository)
    assert result["verified_source_member_count"] == 13
    assert result["site_ids"] == retained["site_ids"]
    assert result["parameter_taxon_axis"] == retained["source_parameter_targets"]
    assert result["replicates"] == 1024
    assert result["minimum_log_argument"] == "1"
    assert result["gaussian_covariance_status"] == "exact_nonnegative_diagonal"
    assert result["deterministic_ppe_taxa"] == ["Poaceae"]
    assert result["fixed_reference_taxon"] == "Poaceae"
    assert result["shared_ppe_vectors"] == result["replicates"]
    assert result["draws_sha256"] == retained["draws_sha256"]
    assert result["cover_draws_sha256"] == retained["cover_draws_sha256"]
    sensitivity = result["conditional_sensitivity"]
    assert isinstance(sensitivity, dict)
    assert sensitivity["site"] == "BROADOWN" and sensitivity["taxon"] == "Betula"
    assert sensitivity["absolute_difference_display"] == pytest.approx(
        1.4689089761110927e-7
    )
    assert result["scientific_admission"] is False
