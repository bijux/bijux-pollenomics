"""The gate and shard consumers share one authoritative formal registry."""

from dataclasses import replace

import pytest

from bijux_pollenomics_dev.ci.formal import gate, registry


def test_gate_reexports_the_authoritative_registry() -> None:
    assert gate.Audit is registry.Audit
    assert gate.Checker is registry.Checker
    assert gate.AUDITS is registry.AUDITS
    assert gate.CHECKERS is registry.CHECKERS
    assert gate.CHECKER_ENV is registry.CHECKER_ENV
    assert gate.CONSUMER_ARGS is registry.CONSUMER_ARGS
    assert gate.REQUIRED_CHECKER_TESTS is registry.REQUIRED_CHECKER_TESTS
    assert gate.REQUIRED_CONSUMER_TESTS is registry.REQUIRED_CONSUMER_TESTS
    assert gate.validate_audits is registry.validate_audits
    assert gate.validate_checker_ownership is registry.validate_checker_ownership


@pytest.mark.parametrize("defect", ("missing", "duplicate", "stale-theorem"))
def test_gate_refuses_incomplete_or_stale_audit_registry(defect: str) -> None:
    """The gate must use the authored audit inventory and named theorems."""
    audits: tuple[registry.Audit, ...]
    if defect == "missing":
        audits = registry.AUDITS[1:]
    elif defect == "duplicate":
        audits = (*registry.AUDITS, registry.AUDITS[0])
    else:
        audits = (
            replace(registry.AUDITS[0], theorem="Pollenomics.unregistered_theorem"),
            *registry.AUDITS[1:],
        )
    with pytest.raises(ValueError, match="audit"):
        gate.validate_audits(gate.ROOT / "formal", audits)
