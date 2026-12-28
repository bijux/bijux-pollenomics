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

## Storasjö source provenance

The Storasjö review compares European Pollen Database datasets 54004 and 54005
at Neotoma site 28874 and collection unit 39243. On 20 December 2026 the live
download and chronology routes succeeded with empty lists for both datasets.
The provider-frozen route returned one record for each dataset. The private
account identifies all six responses by route, time, and recorded header and
body identities. The independently dated responses do not establish a common
provider snapshot. The empty results leave current access, provider
replacement and the reason for nonavailability unresolved.

The Swedish source register retains **154 native samples** from these two
datasets. The provider-frozen records and the historical holdout pair the
same 77 reported depth labels and analysis-unit IDs, with distinct sample IDs
on both sides. Each of these label pairs has equal represented age arrays and
datum multisets in the frozen records. The chronology records both report ID
38424, with 42 control occurrences and 21 distinct control IDs apiece.
A repeated control occurrence is retained. The represented chronology
metadata and control multisets agree. The physical sample identity, full
chronology equivalence and independent-core status remain unresolved.

The [historical holdout](../../../regions/nordic/swedish-neotoma-holdout/README.md)
retains its one selected 77-sample response from dataset 54004. [Schild et al.
(2025), Supplement S1](https://essd.copernicus.org/articles/17/2007/2025/essd-17-2007-2025-supplement.pdf)
lists 54004 as event STORA. This is a publication inventory and supplies no
replacement decision or independent vegetation validation. The paired
[repeat-dataset review](../swedish-repeat-datasets/README.md) retains five
candidate splice controls with exact sample owners and reported centimetre
depths. Physical core mapping, offsets and hiatus evidence remain unresolved
for these controls. The national independent-record denominator stays with
that review.

The archived DataCite records separately identify dataset 54004
([2022 DOI](https://doi.org/10.21233/39XJ-8455), [2025 DOI](https://doi.org/10.21233/M6HP-EF52))
and dataset 54005
([2022 DOI](https://doi.org/10.21233/SZVG-S812), [2025 DOI](https://doi.org/10.21233/4S4M-ZY81)).
Each record declares version 1.0 and CC BY 4.0. The 2025 records also display
the Local Contexts Open to Collaboration notice. None of these four records
states a version or obsoletion relation. The archived DOI bodies have no
individual HTTP capture timestamps. A separate DataCite readback on 28
December 2026 at 12:21:30 UTC returned all four bodies byte-for-byte and
retains its own response dates. That readback concerns registry metadata.
The April 2026 historical archive manifest identifies both datasets and
the scope of the earlier private repeat-dataset review. Its generation date
does not establish the original HTTP acquisition. Provider-frozen payload
editions and any further data use remain separate decisions.

### Reproduce the private account

Set `RESPONSES` to the reviewed six endpoint bodies and their matching header
files, `LICENCE_ROOT` to the directory with the four reviewed DataCite responses,
`REPEAT_REVIEW` to the identified repeat-dataset review's
`source-comparison.json`, and `REGISTRY_READBACK` to the 28 December DataCite
receipt directory containing the four bodies and headers. Run the producer
and reader from a complete checkout with its locked developer environment:

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.storasjo_provenance.delivery publish \
  --repository . --output artifacts/storasjo-source-provenance \
  --responses "$RESPONSES" --licence-root "$LICENCE_ROOT" --repeat-review "$REPEAT_REVIEW" \
  --registry-readback "$REGISTRY_READBACK"
python -m bijux_pollenomics_dev.source_completion.neotoma.storasjo_provenance.delivery verify \
  --repository . --output artifacts/storasjo-source-provenance \
  --responses "$RESPONSES" --licence-root "$LICENCE_ROOT" --repeat-review "$REPEAT_REVIEW" \
  --registry-readback "$REGISTRY_READBACK"
```

The output directory must be absent before publishing. The reader replays the
exact source projection and refuses changed input bytes or a changed account.
A changed edition requires reopening the repeat decision before reusing the
historical selection. The owner-only output records source-level identities,
access and comparison results for review. Raw endpoint bodies, observations
and age values stay in their retained source custody.
