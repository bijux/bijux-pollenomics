"""Repository audits for declared distribution boundaries."""

from .declared import DependencyViolation, audit_declared_dependencies

__all__ = ["DependencyViolation", "audit_declared_dependencies"]
