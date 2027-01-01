"""Exact semantic approvals for contextual reference-grade statements.

Each tuple independently binds a reviewed reader, field, context and statement
bytes. A digest identifies text; it does not prove meaning or grant scientific
admission. Any addition or change requires substantive scientific review.
"""

REVIEWED_REFERENCE_GRADE_CONTEXTS = frozenset(
    {
        (
            "docs/report/animal_atlas_readiness.md",
            "unsupported_claim",
            "denial",
            "b4e33fd45d685d3d075df085b9abf0a7b814b10d1ce560730c1def8fa4bce7f8",
        ),
        (
            "docs/report/animal_foundation_review.md",
            "supported_claim",
            "denial",
            "b919583d232e81e20f849a65fff01c425b3fc4c983d4c539320d319d0bf85156",
        ),
        (
            "docs/report/animal_sample_database_review.md",
            "unsupported_claim",
            "denial",
            "c98d1012006c06e59f14af250b330322377be81280fee617652ebfa85a326b84",
        ),
        (
            "docs/report/animal_foundation_review.md",
            "unsupported_claim",
            "denial",
            "b4eb7c5c023cbd2a29c4c54fb9f8bc6f648e43772c656e770f760c56aafa36df",
        ),
        (
            "docs/report/animal_foundation_review.md",
            "precise_next_acceptance_route",
            "future_requirement",
            "0554b8206cf62096e0ee8f20b6a1c788aed622b7ad37bae2ab89b2c929caab80",
        ),
        (
            "docs/report/animal_foundation_validation.md",
            "unsupported_claim",
            "denial",
            "5b6986e7114230f1513777a3d44fdce817b3f7799ed51022205553183cd5cc36",
        ),
        (
            "docs/report/animal_output_audit.md",
            "unsupported_claim",
            "denial",
            "b02e04fe14b963a3fdbdf5214d44579841e0802d86a609bd3af16b559992926c",
        ),
        (
            "docs/report/animal_publication_release_gate.md",
            "supported_claim",
            "denial",
            "1e91577039e8b9b26cebeeb68062e91083d88ed0eb5ec577f628fae9334e6572",
        ),
        (
            "docs/report/animal_publication_release_gate.md",
            "unsupported_claim",
            "denial",
            "0df3621b2b52315017658b82f9a8829b9a63dbd1fdaeeb5f2d9c0ba62b84fa5f",
        ),
        (
            "docs/report/animal_publication_release_gate.md",
            "precise_next_acceptance_route",
            "future_requirement",
            "bd9550a8b4c43a46c1338f831eb606e5ed3dc0a33eb93cb9aa89713422cbf0fb",
        ),
    }
)
