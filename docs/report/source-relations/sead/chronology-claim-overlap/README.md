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
