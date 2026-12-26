"""Conflicting source owners do not share evidence by an ambiguous key."""

from bijux_pollenomics.analysis.fieldwork.svar_ownership import (
    SvarOwner,
    native_owner_text,
    reconcile_svar_owners,
)


def test_conflicts_and_uuid_only_are_order_independent() -> None:
    owners = (
        SvarOwner("A", "uuid-a"),
        SvarOwner("A", "uuid-b"),
        SvarOwner("B", "uuid-c"),
        SvarOwner("", "uuid-d"),
        SvarOwner("", "uuid-e"),
        SvarOwner("", ""),
    )
    expected = (
        "conflicting_registry_id",
        "conflicting_registry_id",
        "registry_id",
        "uuid_only",
        "uuid_only",
        "identity_unresolved",
    )
    assert reconcile_svar_owners(owners) == expected
    assert reconcile_svar_owners(owners[::-1]) == expected[::-1]
    assert native_owner_text(None) == ""
    assert native_owner_text(False) == ""
    assert native_owner_text("  A  ") == "A"


def test_duplicate_uuid_is_unresolved_even_with_distinct_registry_ids() -> None:
    assert reconcile_svar_owners((SvarOwner("A", "same"), SvarOwner("B", "same"))) == (
        "conflicting_registry_uuid",
        "conflicting_registry_uuid",
    )
