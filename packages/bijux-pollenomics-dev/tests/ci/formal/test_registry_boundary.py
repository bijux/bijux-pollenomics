"""The gate and shard consumers share one authoritative formal registry."""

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
