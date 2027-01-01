# Taxon relation and crosswalk controls

These finite controls distinguish exact synonymy, child-to-parent inclusion,
name similarity and uncertain ecological association. Only exact synonymy is
closed symmetrically and transitively. Child-to-parent inclusion composes
transitively through exact synonyms without reversing direction; cycles between
synonym classes are refused. Only declared inclusion propagates universal category
assertions from a parent to its descendants. Similarity and ecological
association are preserved as assertions and do not establish identity or
category membership. Cyclic inclusion and unversioned relation assertions are
refused.

A crosswalk declares its source and version, an exact hierarchy source and
version and assertion fingerprint, source labels, explicit relation kinds, and
zero or more possible hierarchy targets. A hierarchy identity or assertion
mismatch is refused. The fingerprint binds declared inputs but does not certify
their correctness or source authority. Counts are assigned to a category only for declared
exact-synonym or child-to-parent inclusion relations, and only when every
alternative supports the same single category. Similarity or ecological
association alone cannot resolve an identity. Missing targets and conflicting categories remain unresolved;
resolved plus unresolved counts equal the supplied finite population. A
comparison uses identical observations and one fixed hierarchy so that changing
a versioned mapping cannot be mistaken for an observed temporal trend. The
result records source, hierarchy and crosswalk versions, the declared relation
and category inventories, target alternatives, category alternatives and each
resolution decision. Relation inventories preserve the provenance of all
assertions; inclusion in an inventory alone does not establish source admission.

These checks are conditional on the supplied assertions. They do not qualify a
biological taxonomy, establish source or data rights, or validate Swedish pollen
identifications. The retained Neotoma classification authority with manifest
`4b26c3239272efbf38fd37e283413f9e425d7df5eea8a4a44b222380bbc854f0`
admits zero mappings; no qualified SEAD or EMPD crosswalk is asserted by this module.
Source-specific, reviewed mappings and their admissible ecological category
semantics must be established independently before applying this contract to
observations.
