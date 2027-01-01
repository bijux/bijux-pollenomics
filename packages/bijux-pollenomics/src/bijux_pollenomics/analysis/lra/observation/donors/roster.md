# Dispositions for a declared donor roster

A finite candidate roster contains source identity, independently established
physical identity, distance on one declared metric and a qualified eligibility
status. The target's known aliases are excluded first. Candidates outside the
chosen extent are excluded; missing physical identity or eligibility remains
unresolved. Known ineligible candidates are withheld. The remaining candidates
are sorted by distance and literal source ID. Only the first qualified source
per physical basin remains eligible; other representations receive a
`duplicate-physical` disposition. The declared cap is then applied;
every supplied source receives exactly one terminal disposition. A cap of zero
or an empty candidate roster produces no selected source and never restores a
target alias. The priority order is a reporting convention, not evidence that
one rejection was the sole possible reason.

The exact synthetic controls include a target alias, equal-distance ties, an
unresolved candidate, a cap exclusion and an empty roster. A physical identity
or eligibility flag is a caller assertion: the function cannot authenticate
site aliases, spatial distances, time overlap, taxon support, source rights or
the completeness of the external search. Exhaustiveness applies only to the
supplied candidate set. This advances roster disposition in #2149; it does
not qualify Bökesjön, Krageholmssjön or any Swedish donor route.

Selection is conditional on currently qualified candidates: an unresolved
candidate may later prove eligible and change the ordering or displace a
selected source. An unresolved record is not counted as an independent donor
and an eligible selection is not a robustness certificate against resolution
of missing evidence.
