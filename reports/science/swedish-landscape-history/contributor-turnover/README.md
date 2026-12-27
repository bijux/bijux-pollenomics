# Source sequence evidence for Swedish-centred grid comparisons

A fixed published grid does not establish a fixed set of underlying pollen
sequences. This account links the retained LandClim II workbook rows to all
26 Swedish-centred grid cells and their 25 published windows. It retains 78
source rows, including one reported Finnish and one Norwegian row assigned to
those grids. The workbook's cell assignment is a source claim; it does not
prove physical core identity or historical participation in a fitted grid.

[Grid-window evidence and comparison values](contributor-turnover.parquet) ·
[Reported source marks by window](source-strips.svg) ·
[Source and output receipt](receipt.json).

The workbook defines `L` and `B` as windows with pollen count data from lake
and bog sites respectively. It does not establish that the sequence was used
in the historical model. A dash is unmarked and remains unknown: this account
does not treat it as a known absence. The grid-window rows distinguish
confirmed members, marked candidates and unmarked or otherwise unknown rows.
No actual historical members have been independently authenticated here, so
the confirmed lists are empty and membership changes remain unknown. The
minimum and maximum are conditional on the observed workbook roster; possible
sources outside it remain unknown.

For each grid the output preserves sequence IDs and flags for the recent
0–100 versus 100–350 BP pair and the older 350–700 versus 700–1200 BP pair.
Changes in reported marks are warnings about source metadata, not verified
changes in model inputs. A lake/bog label difference is a separate conflict,
not a change from present to absent. Grid 832 contains one such recent
conflict. The retained workbook's EXHU row reports eight windows but has 16
marked columns; ROGB reports five but has 13 marked columns. Both claims remain
visible and neither is used to select a historical contributor count.

The Parquet table contains one row per grid and window. Its roster and ID-list
fields are JSON arrays encoded as strings. `source_OL_percent` and
`source_AL_percent` are the published grid estimates; comparison fields on the
younger member of each selected pair are younger minus older in percentage
points. Unavailable support produces a blank comparison, not zero. The
producer reconciles all 650 cell windows to the maintained native archive and
quality owner, and checks 104 open-land and agricultural comparison rows against
the existing contrast table. Of those, 96 have both endpoints and eight are
unavailable. The grid values are published model outputs, not independent
observations or newly reconstructed cover.

The metadata and published estimates are from Fyfe, Ralph M.; Githumbi, Esther;
Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli;
Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; and Gaillard,
Marie-José (2021), *A full Holocene record of transient gridded vegetation
cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This release uses
published workbook metadata and grid estimates, not individual pollen counts;
a source row's restriction label is not a licence for its underlying counts.

With the locked development environment and PyArrow available, reproduce the
account in an absent destination inside the repository:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.contributors.publication \
  --repository . --destination artifacts/contributor-turnover
```

The receipt records the observed source revision, input hashes, direct owner
hashes and output hashes. Inputs and direct owner bytes are rechecked before
the receipt is written; this does not authenticate providers, establish an
atomic snapshot, or certify every transitive runtime dependency.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The account preserves published workbook flags, grid
assignments and modeled cell-window comparisons on the stated source support.

**Unsupported claim.** A marked workbook row is not an authenticated historical
fit contributor, and a fixed grid is not proof of fixed pollen inputs.

**Actual verification performed.** All 650 dispositions were reconciled to the
maintained native grid and quality owner; both selected pairs were independently
recalculated from their published cell rows. Synthetic controls exercise exact
changed and unchanged memberships and partial-membership refusal.

**Remaining input or review.** Exact historical fit-input identities and their
source permissions remain unresolved. Resolver: the source owners and qualified
scientific reviewers. Reopen when: independently verifiable input rosters and
permission decisions are available.

**Cause category.** data|comparability|qualified review

**Consequence.** Treat flag differences as descriptive source evidence and
retain unknown membership when interpreting modeled changes.

**Precise next acceptance route.** Match source-authorized, exhaustive
historical input rosters to the same grid and window owners.

**Negative or refused result.** Missing cell support remains blank, and
unmarked source flags are not treated as known noncontribution.

**Matched denominator.** The account covers 26 Swedish-centred grids, 25
source windows and 78 assigned workbook rows; it does not bound sources
outside that workbook roster.

Retained evidence: [source and calculation receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
