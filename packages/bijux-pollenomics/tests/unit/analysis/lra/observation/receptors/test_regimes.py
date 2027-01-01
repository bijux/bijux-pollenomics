from fractions import Fraction as Q

import pytest

from bijux_pollenomics.analysis.lra.observation.receptors.regimes import (
    Request,
    Response,
    classify,
)


def test_mixed_history_does_not_inherit_lake_response():
    requests = (
        Request("lake-period", "a", "lake", Q(0), Q(1)),
        Request("peat-period", "a", "peat", Q(1), Q(2)),
    )
    responses = (
        Response("lake-model", "a", "lake", Q(0), Q(2), "source"),
        Response("foreign-peat", "b", "peat", Q(0), Q(2), "source"),
    )
    assert classify(requests, responses) == (
        ("lake-period", "supported", ("lake-model",)),
        ("peat-period", "unsupported", ()),
    )
    ambiguous = responses + (
        Response("lake-alternative", "a", "lake", Q(0), Q(1), "other-source"),
    )
    assert classify(requests, ambiguous)[0] == (
        "lake-period",
        "ambiguous",
        ("lake-alternative", "lake-model"),
    )


def test_partial_interval_and_duplicate_identity_do_not_prove_support():
    request = Request("a", "basin", "lake", Q(0), Q(2))
    response = Response("r", "basin", "lake", Q(0), Q(1), "source")
    assert classify((request,), (response,)) == (("a", "unsupported", ()),)
    with pytest.raises(ValueError):
        classify((request, request), (response,))
