# Common chronology support

`common_chronology_support` accepts the same locality summaries used by the
propagation chronology score. It groups each admitted, sample-owned closed BP
interval by represented species and returns both pairwise and all-species
intersections, retaining each source family, sample namespace and ID, and
locality identity. It never substitutes the locality display hull. An absent
admitted species support yields `None` for the associated comparisons; an
empty tuple means the represented interval unions are disjoint. Those outcomes
do not establish biological absence. The existing score remains pairwise.

For two intervals, a point belongs to both exactly when it lies in
`[max(younger), min(older)]`; that interval is empty when its first endpoint
exceeds its second. Intersections distribute over finite unions, so taking all
nonempty interval-pair intersections and repeating this operation over the
species roster gives membership exactly when every represented species union
contains the point. The empty returned union therefore has no common point.
The existing `Pollenomics.SeadCommonSupport.common_support` theorem establishes
this result for represented closed natural-number labels. The optional
`checked_common_chronology_support` bridge sends the represented species
families and each ordered pairwise and all-species intersection to the existing
Lean checker, comparing the represented sample owners and intervals with a
caller-held snapshot first. The caller authenticates that snapshot; the checker
does not prove source ownership, Python decoding or omitted chronologies.
The bridge reports `complete` only when every represented species has support;
`partial` and `no_comparisons` identify incomplete checker coverage.
Taxon identification and source correctness also remain premises. A common
point is possible represented support, not a realized sample date or co-occurrence.

The related SEAD coverage checker independently recomputes source-account
support before checking its request. Its input containers are captured for each
operation before this validation; that capture is sequential rather than atomic,
so callers must not mutate them during acquisition. The extra source expansion
is retained to keep the checker request independent of a caller-provided
summary; a synthetic long interval is not evidence of a workload bottleneck.
