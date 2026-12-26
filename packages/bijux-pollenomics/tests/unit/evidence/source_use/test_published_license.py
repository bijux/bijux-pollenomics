"""A published source licence is not a reviewer identity or a blanket grant."""

from dataclasses import replace
from hashlib import sha256

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    MaterializationPlan,
    SourceUseRefusal,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
    assess_published_license,
)


def grant(source, use):
    return PublishedLicenseGrant(
        f"license:{use}",
        "source-publisher",
        "https://example.org/licence",
        "a" * 64,
        "b" * 64,
        UseRequest(source, "counts", use, "internal-review"),
        (("attribution", "required"),),
    )


def test_published_licence_is_separate_from_review_and_fails_closed():
    source = SourceIdentity("source:1", "c" * 64, sha256(b"23").hexdigest())
    request = UseRequest(source, "counts", "analysis", "internal-review")
    record = grant(source, "analysis")
    assert not assess_published_license(
        request, (record,), context={"attribution": "required"}, verify=None
    ).allowed
    assert not assess_published_license(
        request, (record,), context={}, verify=lambda _: True
    ).allowed
    assert assess_published_license(
        request, (record,), context={"attribution": "required"}, verify=lambda _: True
    ).allowed
    stale = replace(source, source_revision_sha256="d" * 64)
    assert not assess_published_license(
        replace(request, source=stale),
        (record,),
        context={"attribution": "required"},
        verify=lambda _: True,
    ).allowed
    assert not assess_published_license(
        replace(request, data_class="coordinates"),
        (record,),
        context={"attribution": "required"},
        verify=lambda _: True,
    ).allowed


def test_scoped_license_can_authorize_internal_bytes_but_not_override_denial():
    source = SourceIdentity("source:1", "c" * 64, sha256(b"23").hexdigest())
    plan = MaterializationPlan((source,), ("counts",), "internal-review")
    grants = (grant(source, "analysis"), grant(source, "internal"))
    args = {
        "context": {"attribution": "required"},
        "verify": None,
        "license_grants": grants,
        "verify_license": lambda _: True,
        "load_source": lambda _: b"23",
        "compute": lambda data: int(data["source:1"]),
    }
    result = materialize_internal(plan, (), **args)
    assert result.value == 23
    assert result.authorities == grants
    assert all(
        authority.issuer == "source-publisher" for authority in result.authorities
    )
    deny = DecisionRecord(
        "review-denial",
        UseRequest(source, "counts", "analysis", "internal-review"),
        "deny",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "review-evidence",
    )
    with pytest.raises(SourceUseRefusal):
        materialize_internal(plan, (deny,), **args)
    with pytest.raises(SourceUseRefusal):
        materialize_internal(plan, (), **{**args, "verify_license": None})


def test_private_composite_requires_every_derivative_and_export_authority():
    first = SourceIdentity("source:1", "c" * 64, sha256(b"23").hexdigest())
    second = SourceIdentity("source:2", "d" * 64, sha256(b"11").hexdigest())
    plan = MaterializationPlan((first, second), ("counts",), "internal-review")
    grants = tuple(
        replace(grant(source, use), grant_id=f"{source.native_key}:{use}")
        for source in (first, second)
        for use in ("analysis", "internal", "derivative")
    )

    def export(source):
        return PublishedLicenseGrant(
            f"export:{source.native_key}",
            "source-publisher",
            "https://example.org/licence",
            "a" * 64,
            "b" * 64,
            UseRequest(source, "exports", "internal", "internal-review"),
            (("attribution", "required"),),
        )

    contents = {first.native_key: b"23", second.native_key: b"11"}
    loads = []

    def load(source):
        loads.append(source.native_key)
        return contents[source.native_key]

    args = {
        "context": {"attribution": "required"},
        "verify": None,
        "verify_license": lambda _: True,
        "load_source": load,
        "compute": lambda values: sum(int(v) for v in values.values()),
        "additional_requirements": (("exports", "internal"),),
    }
    with pytest.raises(SourceUseRefusal):
        materialize_internal(plan, (), license_grants=grants + (export(first),), **args)
    assert not loads
    result = materialize_internal(
        plan, (), license_grants=grants + (export(first), export(second)), **args
    )
    assert result.value == 34
    assert len(result.authorities) == 8
