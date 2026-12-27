"""Source, rights and indirect donor changes cannot reuse stale receiver products."""

from dataclasses import replace

import pytest

from bijux_pollenomics.analysis.lra.completeness.dependencies import (
    ProductDependency,
    changed_products,
    dependency_states,
)


def nodes() -> tuple[ProductDependency, ...]:
    base = ProductDependency(
        "pollen",
        (("native-owner", "a" * 64),),
        "b" * 64,
        "c" * 64,
        "d" * 64,
        True,
        figures=("depth-figure",),
    )
    regional = replace(
        base, product_id="regional", parents=("pollen",), figures=("regional-figure",)
    )
    local = replace(
        base,
        product_id="local",
        parents=("regional",),
        figures=("local-figure",),
        claims=("local-claim",),
    )
    comparison = replace(
        base,
        product_id="comparison",
        sources=(("KK10-source-mask", "e" * 64),),
        parents=("local",),
        figures=("comparison-figure",),
    )
    return base, regional, local, comparison


@pytest.mark.parametrize(
    "field",
    ["sources", "configuration_sha256", "code_sha256", "effective_rights_sha256"],
)
def test_changed_regional_donor_invalidates_indirect_receivers(field: str) -> None:
    original = nodes()
    variants = {
        "sources": replace(original[1], sources=(("native-owner", "f" * 64),)),
        "configuration_sha256": replace(original[1], configuration_sha256="f" * 64),
        "code_sha256": replace(original[1], code_sha256="f" * 64),
        "effective_rights_sha256": replace(
            original[1], effective_rights_sha256="f" * 64
        ),
    }
    current = (original[0], variants[field], *original[2:])
    delta = changed_products(dependency_states(original), dependency_states(current))
    assert delta["changed"] == ["comparison", "local", "regional"]
    assert delta["reusable"] == ["pollen"]
    assert "local-claim" in delta["affected_claims"]


def test_kk10_change_preserves_independent_pollen_and_model_products() -> None:
    original = nodes()
    current = (
        *original[:3],
        replace(original[3], sources=(("KK10-source-mask", "f" * 64),)),
    )
    delta = changed_products(dependency_states(original), dependency_states(current))
    assert delta["changed"] == ["comparison"]
    assert delta["reusable"] == ["local", "pollen", "regional"]


def test_revoked_rights_propagate_without_erasing_the_status_route() -> None:
    original = nodes()
    current = (
        replace(original[0], permitted=False, effective_rights_sha256="f" * 64),
        *original[1:],
    )
    delta = changed_products(dependency_states(original), dependency_states(current))
    assert delta["rights_withheld"] == ["comparison", "local", "pollen", "regional"]
    assert delta["reusable"] == []
    assert len(dependency_states(current)) == 4


def test_reordering_prior_edition_restore_and_add_remove_are_explicit() -> None:
    original = nodes()
    first = dependency_states(original)
    assert first == dependency_states(original[::-1])
    changed = dependency_states(
        (replace(original[0], sources=(("native-owner", "f" * 64),)), *original[1:])
    )
    assert changed_products(changed, first)["changed"] == [
        "comparison",
        "local",
        "pollen",
        "regional",
    ]
    delta = changed_products(first, dependency_states(original[:3]))
    assert delta["removed"] == ["comparison"]
    assert delta["affected_figures"] == ["comparison-figure"]


def test_duplicate_missing_and_cyclic_dependencies_refuse() -> None:
    original = nodes()
    with pytest.raises(ValueError, match="repeated"):
        dependency_states((original[0], original[0]))
    with pytest.raises(ValueError, match="undeclared"):
        dependency_states((original[1],))
    with pytest.raises(ValueError, match="cycle"):
        dependency_states((replace(original[0], parents=("pollen",)),))


def test_deep_dependencies_and_removed_claim_links_remain_accounted() -> None:
    base = nodes()[0]
    chain = tuple(
        replace(
            base,
            product_id=f"product:{index}",
            parents=(f"product:{index - 1}",) if index else (),
        )
        for index in range(1001)
    )
    assert len(dependency_states(chain[::-1])) == 1001
    old = dependency_states(nodes())
    current = dependency_states(
        (*nodes()[:2], replace(nodes()[2], claims=()), nodes()[3])
    )
    assert changed_products(old, current)["affected_claims"] == ["local-claim"]
