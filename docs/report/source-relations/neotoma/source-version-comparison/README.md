# Retained Neotoma version comparison

The native catalogue reader can compare one authenticated current response
with the retained provider-frozen response for the same declared dataset,
site and collection-unit owner. The output records both source receipts and
body identities, the native sample and chronology ID rosters, literal
geography, unit labels and datum identity availability. An overlapping
reported ID permits a comparison of selected literal fields, but does not
establish that the records represent the same physical sample or biological
concept. Missing fields and explicit nulls remain distinct; duplicate datum
identities remain ambiguous. Records are not paired by row order, depth or
name alone. When selected, the Lean checker verifies that the reported sample
and chronology IDs form the emitted exhaustive, disjoint roster partitions.
It does not prove source decoding, identity correspondence, datum values or
executable identity.

For retained dataset 12, the timed current response and provider-frozen
response were captured on 14 November 2026. Each contains 135 uniquely
identified samples and 2,580 datum rows labelled `NISP`; the two reported
sample-ID sets have no overlap. Current datum rows report 2,580 native taxon
IDs; the frozen rows have no taxon-ID field. Current chronology IDs are
25791 and 25792, while the frozen chronology ID is 5. The current geography
is a Polygon and the frozen geography is a Point with different coordinates.
Equal sample and datum totals do not establish record correspondence.

The current body SHA-256 is
`1ee29a8fbea4dc45bf39601f641bbe1acbd8a07bbc5906e1aded7fe28040624b`;
the frozen body SHA-256 is
`4dba94f8656afc1723843c00975a76b866291e3f36801704188c8c847654b633`.
The archive reader verifies the selected retained sources and their custody;
it does not verify unselected bodies. Neither version is selected as correct,
and the frozen endpoint is not assumed to reproduce an original publication.
No scientific admission, source-rights determination or ecological correction
is implied.

To print the complete bounded comparison and source receipts:

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.version_delta \
  data/neotoma/source-resources \
  --manifest-sha256 d34559cf88a41c45deadcb4e3def5a5fdf765d51092063bd29d033615cdaeaff \
  --dataset-id 12 --checker /path/to/native-roster-delta-checker
```

Without `--checker`, the output explicitly marks the formal roster partition
as unchecked. This advances [#1507](https://github.com/bijux/bijux-pollenomics/issues/1507).
Unresolved physical correspondence, other source profiles, downstream impact
and independent scientific review remain separate work.

For overlapping reported chronology IDs, the comparison also reports literal
metadata changes and compares chronology controls by `chroncontrolid`, never by
list position or depth. It preserves missing fields, explicit nulls and nested
object differences; duplicate control IDs are ambiguous, and missing or null
control rosters are unavailable. If the formal checker is selected, it also
checks the partitions of unambiguous reported control IDs when both control
rosters are available. It does not establish physical identity or prove the
field comparisons, decoding or source custody.

The retained pair for dataset 21790 has overlapping chronology IDs 12503 and
12504, with respectively six and seven overlapping control IDs. All 13 controls
have literal field differences; these include missing-versus-null
representation and do not by themselves establish a changed date or scientific
correction. Their source body hashes are
`f5308ff526fdc375edc3a2605ca7092bea12ddd697dcdba8e7f8dec86f20d174` (current)
and `659c19153b3f71a61a7dbcdab0817b7407e5a01b5b8a29512b1f042e98580516`
(provider-frozen). Use the command above with `--dataset-id 21790` to inspect
individual changes and source receipts.

A qualified frozen dataset can include an explicit null chronology wrapper.
The comparison counts this as `null_wrapper`, separately from an object whose
reported chronology ID is missing or null; it never adds an unknown row to a
reported-ID partition. Missing or malformed wrappers and duplicate reported
IDs remain refused. This adds a `null_wrapper` count to both epoch summaries,
including zero, so consumers that require an exact field set need to allow the
additional field. Current-source null wrappers remain outside this comparator's
admitted profile. The checker validates reported-ID partitions, not the meaning
or source custody of unresolved rows.
