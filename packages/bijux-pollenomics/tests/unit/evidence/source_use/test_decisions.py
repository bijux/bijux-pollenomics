"""Review declarations remain scoped, revision-bound and fail closed."""

from dataclasses import replace

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
    assess_use,
)

SOURCE = SourceIdentity("neotoma:dataset:42", "a" * 64, "b" * 64)
REQUEST = UseRequest(SOURCE, "counts", "analysis", "swedish-count-review")
DECISION = DecisionRecord(
    "decision-one",
    REQUEST,
    "allow",
    "preparer",
    "reviewer",
    "independent_reviewer",
    "source-review",
    (("workspace", "private"),),
)


def verify(_record):
    return True


def test_declaration_requires_authority_exact_scope_and_conditions():
    assert (
        assess_use(REQUEST, [DECISION], context={"workspace": "private"}).reason
        == "review_authority_unverified"
    )
    assert (
        assess_use(REQUEST, [DECISION], context={}, verify=verify).reason
        == "conditions_not_satisfied"
    )
    assert assess_use(
        REQUEST, [DECISION], context={"workspace": "private"}, verify=verify
    ).allowed
    assert not assess_use(
        REQUEST, [DECISION], context={"workspace": "private"}, verify=lambda _: 1
    ).allowed
    for changed in (
        replace(REQUEST, use="public"),
        replace(REQUEST, data_class="coordinates"),
        replace(REQUEST, purpose="other"),
    ):
        assert (
            assess_use(
                changed, [DECISION], context={"workspace": "private"}, verify=verify
            ).reason
            == "no_decision"
        )


def test_changed_native_revision_or_evidence_cannot_inherit_a_signed_decision():
    for changed in (
        replace(SOURCE, source_revision_sha256="c" * 64),
        replace(SOURCE, evidence_sha256="d" * 64),
    ):
        outcome = assess_use(
            replace(REQUEST, source=changed),
            [DECISION],
            context={"workspace": "private"},
            verify=verify,
        )
        assert not outcome.allowed and outcome.reason == "stale_source_or_evidence"
    foreign = replace(REQUEST, source=replace(SOURCE, native_key="neotoma:dataset:43"))
    assert (
        assess_use(
            foreign, [DECISION], context={"workspace": "private"}, verify=verify
        ).reason
        == "no_decision"
    )


def test_superseded_approval_cannot_override_pending_review():
    pending = replace(
        DECISION, decision_id="decision-two", state="pending", supersedes="decision-one"
    )
    assert (
        assess_use(
            REQUEST,
            [pending, DECISION],
            context={"workspace": "private"},
            verify=verify,
        ).reason
        == "decision_pending"
    )
    new = replace(DECISION, decision_id="decision-three", supersedes="decision-two")
    assert assess_use(
        REQUEST,
        [pending, new, DECISION],
        context={"workspace": "private"},
        verify=verify,
    ).allowed
    fork = replace(DECISION, decision_id="fork", supersedes="decision-one")
    with pytest.raises(ValueError, match="forks"):
        assess_use(REQUEST, [DECISION, pending, fork], context={}, verify=verify)
    foreign = replace(
        DECISION,
        decision_id="foreign",
        request=replace(REQUEST, use="public"),
        supersedes="decision-one",
    )
    with pytest.raises(ValueError, match="foreign scope"):
        assess_use(REQUEST, [DECISION, foreign], context={}, verify=verify)


def test_ambiguous_independent_heads_and_bad_reviewers_are_not_approvals():
    other = replace(DECISION, decision_id="other")
    assert (
        assess_use(
            REQUEST, [DECISION, other], context={"workspace": "private"}, verify=verify
        ).reason
        == "ambiguous_decision_history"
    )
    with pytest.raises(ValueError):
        replace(DECISION, reviewer_id="preparer")
    with pytest.raises(ValueError):
        replace(DECISION, reviewer_role="preparer")
    with pytest.raises(ValueError):
        replace(
            DECISION, conditions=(("workspace", "private"), ("workspace", "public"))
        )
    with pytest.raises(ValueError):
        SourceIdentity("neotoma:dataset:42", "not-a-hash", "b" * 64)


def test_changed_model_evidence_stales_only_its_own_decision():
    other_source = SourceIdentity("neotoma:dataset:43", "a" * 64, "c" * 64)
    other_request = replace(REQUEST, source=other_source)
    other_decision = replace(
        DECISION, decision_id="other-source-decision", request=other_request
    )
    records = [DECISION, other_decision]
    changed = replace(REQUEST, source=replace(SOURCE, evidence_sha256="d" * 64))
    assert (
        assess_use(
            changed, records, context={"workspace": "private"}, verify=verify
        ).reason
        == "stale_source_or_evidence"
    )
    assert assess_use(
        other_request, records, context={"workspace": "private"}, verify=verify
    ).allowed
