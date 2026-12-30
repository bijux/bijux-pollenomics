# SEAD chronology claim compatibility

The retained SEAD chronology review contains 5,825 eligible dendrochronology
claims and 7,345 eligible dating-range claims with finite captured BP endpoints.
This account groups claims by source site UUID and both captured endpoints. All
5,825 dendrochronology rows have at least one dating-range candidate; 3,978 have
more than one. The largest possible one-to-one matching under this key contains
5,825 pairs. Another 750 dating-range rows have no matching dendrochronology key.

These are **possible matches**, not identified measurements. In particular, a
site and date can match while the recorded physical-sample identities differ.
The account retains each source row, analysis entity and physical sample, as
well as native age values. It does not collapse equal dates or assert that the
candidate rows are copies, independent assays or evidence of a dated event.
Eligible claims with a missing endpoint remain separately inspectable and can
be withdrawn, but cannot contribute a match. Propagation remains refused by
the underlying review.

Withdrawing either complete source table leaves no cross-table pairings; this
does not say that the remaining table has no chronological support. The same
account can withdraw one identified claim, which is a different ownership unit.
The retained geochronology source also contains 43 rows labelled `AAR-1511`
and six labelled `St-5703`. Their analysis entities resolve to 43 and six
distinct recorded physical-sample IDs, respectively. A repeated laboratory
number alone establishes neither independent assays nor a copied measurement.
Each laboratory row's entity and physical sample are checked against the
captured tables before its recorded owner is included.

To reproduce the machine-readable account with all identified candidate groups
and laboratory rows, provide a checkout containing the retained SEAD source
epoch and run:

```sh
python -m bijux_pollenomics_dev.source_completion.sead.chronology_overlap \
  . artifacts/sead-claim-overlap.json
```

The reader checks the exact source-byte digests and the normalized claim
bundle's acquisition-table digests before joining the review. It refuses changed
or duplicate source identities, native-owner discrepancies, and review/source
endpoint disagreements. The output includes its source digests and scope ID;
it is a derivation from the retained capture, not a new provider retrieval or
an authentication of the underlying dating interpretation.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-key compatibility and recorded sample ownership do not establish independent assays or dated events.

**Supported claim.** For the retained SEAD source capture, site UUID and finite BP endpoints identify possible compatibility between dendrochronology and dating-range claims; recorded sample owners remain distinguishable.

**Unsupported claim.** Matching endpoints and sites do not establish a shared measurement, independent assays, a dated event or scientific propagation.

**Actual verification performed.** The source-bound retained replay checked source digests, claim identities, endpoint agreement and native ownership; six focused controls exercised matching, withdrawal and recorded laboratory ownership. The linked claims CSV is input population evidence, not an independent proof of the derived matching or laboratory-owner results.

**Remaining input or review.** Source-specific interpretation, assay independence and scientific admission require qualified review; the retained capture is not a fresh provider retrieval.

**Cause category.** Source-key agreement is weaker than measurement identity or scientific chronology admission.

**Consequence.** Candidate overlap cannot be counted as independent measurements or propagated as events.

**Precise next acceptance route.** Reproduce the source-bound account from the pinned retained tables, review the candidate identities and native laboratory records, and obtain source-specific scientific decisions before changing propagation.

**Negative or refused result.** Withdrawing either complete source table leaves no cross-table pairs; claims without both endpoints cannot be matched, and propagation remains refused.

**Matched denominator.** Of 5,825 eligible finite-endpoint dendrochronology claims and 7,345 eligible finite-endpoint dating-range claims, 5,825 dendro claims have a candidate, 3,978 have multiple candidates, and 750 range claims have no matching key; maximum one-to-one pairing is 5,825. The retained laboratory groups have 43 and six distinct recorded physical-sample IDs.

- [Retained qualification evidence: docs/report/source-relations/sead/chronology-claim-review/claims.csv](../chronology-claim-review/claims.csv) (SHA-256 `e3ec1cc2c01cb9addea5247a1d116b4009b436fdab9f062efcb4ffde0a9c6546`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
