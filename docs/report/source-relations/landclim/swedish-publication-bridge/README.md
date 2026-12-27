# Swedish publication sequences and grid selection

This account separates publication membership, country projection, assigned grid cells, reported sample claims and retained source availability. A sequence assigned to a grid is not thereby authenticated as a contributor to a particular released estimate or time window. The private products retain unresolved cases rather than discarding them through a Swedish grid-centre filter.

The identified LandClim source edition contains 2,551 original nonempty metadata rows: 636 in each LandClim I workbook, 151 in the Marquer workbook and 1,128 in LandClim II. Their edition, asset, worksheet, original row address, native cells and header rows remain attached. The two LandClim I workbook representations are not independent sequence populations. All 490 source identities in the retained Nordic normalized roster reconcile to these original rows: 213 LandClim I, 54 Marquer and 223 LandClim II.

## Membership and claim support

For the frozen LandClim II edition, 84 Swedish publication rows report 5,610 samples. Eight rows assigned to cells 828, 1186 and 1435 fall outside the retained Swedish centre selection and report 402 samples. Bjørnfjelltjørn, reported as Norwegian in cell 1434, and Mukkavaara, reported as Finnish in cell 1436, fall inside that selection. Both geographic anti-joins remain visible. Their membership changes geography; it does not establish independent observations or verified contributions to released estimates.

Native result files identify cell 828 at 12.5°E, 56.5°N, 1186 at 20.5°E, 63.5°N and 1435 at 19.5°E, 68.5°N. The first two points are absent from the retained centre-country frame and retain an unresolved country label; the third is labelled Norwegian by that frame. Absence from the frame is not an inferred offshore country. Removing a selected cell leaves its publication rows in the bridge. LandClim I site metadata does not contain native `LCGRID_ID` assignments, and Marquer grid-group labels are not silently equated to LandClim II identifiers. Their unavailable centre relationships remain explicit in the edition-specific cross-tabulation.

The 81 Rootsi metadata rows and the 84 Swedish LandClim II rows have 79 reciprocal metadata candidates, five publication-only rows and two Rootsi-only rows. The publication rows on those candidate edges claim 5,170 samples, while the known Rootsi claims separately sum to 5,153. These are separate source subtotals, not an authenticated common population. Ekenäs retains the publication claim of 42 and the Rootsi claim of 25 without computing a count difference: a unique metadata edge does not establish the same core, count definition or endpoint population. The five publication-only rows claim another 440 samples. Åbodasjön and Lindhultsgöl lack Rootsi count and workbook claims. Missing counts are not zero, so the complete Rootsi total and a comparable cross-source difference remain unknown.

The retained typed review identifies 79 workbook candidates. Available files must match their recorded sizes and hashes; missing downloads retain an explicit missing state. Verified bytes remain quarantined and are not admitted pollen observations. The graph preserves all candidate edges in both directions, including ambiguity, and carries the existing [Rootsi/Neotoma exposure qualifications](../../rootsi-landclim-overlap/README.md). It does not add publication claims to the native sample total in the [Swedish Neotoma register](../../neotoma/swedish-source-register/README.md). Source-native availability, endpoint-count equivalence and authenticated released-estimate contribution are separate questions. The [SVAR export account](../../svar/normalized-export/README.md) likewise does not authenticate a physical core.

## Coordinate identity limits

Native names, publication vintages, raw coordinate spellings and workbook display formats remain available. Rootsi DMS strings support conditional rounding regions at the represented seconds resolution. The review records every retained Swedish publication point inside each such region and exposes competing candidates. This is a bounded comparison of source coordinate claims, not a census of plausible physical cores. A single candidate still requires additional evidence. Points outside the written region do not rule out physical identity when the other source's coordinate uncertainty is unknown.

Excel's `0.0000` display and binary decimal tails do not establish survey accuracy. A common CRS, measurement accuracy, physical-core equivalence and the archive's historical publication vintage remain unauthenticated. Conflicting Rootsi coordinate claims remain visible. Names, rounded coordinates and matching sample claims do not resolve these refusals.

## Private products and reproduction

Per-sequence rights remain unresolved. The source rows, candidate graph and derived products are private; their availability does not grant redistribution permission. The generating command writes a new directory under ignored repository `artifacts/`, with mode 0700 and mode 0600 files. It refuses replacement and records the repository HEAD revision, command, units, support counts and product hashes in `manifest.json`. That revision does not independently authenticate the executing installed code or establish a clean checkout. Both receipt identities are bound to captured bytes and checked unchanged after source evaluation.

The requested products are `sequence-grid-bridge.csv`, `boundary-cases.svg`, `sequence-count-balance.csv` and `unresolved-links.html`. The bundle also includes `country-crosstab.csv`, counted by edition and workbook so repeated edition representations are not pooled. The SVG reports metadata membership and sample claims, not scientific effects or individual window contributions.

Set the following variables to the separately retained, authorized inputs: `LANDCLIM_PREDECESSOR_RECEIPT`, `ROOTSI_METADATA`, `ROOTSI_TYPED_REVIEW`, `ROOTSI_WORKBOOK_ROOT`, `SWEDISH_REGISTER` and `REGISTER_SHA`. Use the locked source-register environment from the repository root:

```sh
mkdir -p artifacts/swedish-publication
uv run --frozen --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.publication_bridge.publication \
  --repository . \
  --predecessor-receipt "$LANDCLIM_PREDECESSOR_RECEIPT" \
  --rootsi-metadata "$ROOTSI_METADATA" \
  --typed-review "$ROOTSI_TYPED_REVIEW" \
  --workbooks-root "$ROOTSI_WORKBOOK_ROOT" \
  --register "$SWEDISH_REGISTER" --register-sha256 "$REGISTER_SHA" \
  --output artifacts/swedish-publication/bridge
```

The current LandClim receipt SHA-256 is `c2a34ecfc5fc83a811b9a7d84eb3ff4d44edce403f1c06d3de9cc43048ddf80e`; its explicitly retained predecessor is `eb4350724c176d0dbcb7e441f2d21489bdae1cfff7ebe3088eab27093f315677`. The LandClim II workbook is `2d4a0cf1401e36c2606f7761cecc85c4bbc15272460c2a4926cb1702d4565ebb`, Rootsi metadata is `08c928407aa1c70c38be8a310a1d9d5e6215434a96ee7fbbd3ba849184e9ee47`, and the typed-review manifest is `2e5b5a3a10cec59fc8086c0c99db56bb394e9d1f180bbd5571c1098c262c9179`. The initial register serialization used SHA-256 `bd5a94a57196551f9b9cace8c865e2af25e85ec6f8ba97b4bd8b661c7cbfd296`. Other supported register serializations must identify their actual bytes; the reader requires the source-owner-qualified register schema.

These figures are source-edition regression targets. Changed inputs require a reviewed reconciliation; these metadata products establish neither complete Swedish coverage nor LRA readiness.

## Candidate population boundaries

The claim graph counts edges and publication-only rows within the Swedish publication population. A Rootsi-only row means no Swedish publication candidate; it can still have candidates outside the declared Swedish population, including unresolved country claims. Those row identities remain separately labelled in `external_publication_candidate_rows` in the private CSV and HTML, and `external_candidate_edges` reports their count outside the Swedish totals. All edition-wide native-owner and reciprocal-link checks still apply. An external competitor also prevents a Swedish edge from being labelled unique; an unresolved country is not assigned a foreign country by this classification. None of these metadata links establishes physical-core equivalence or permission to use the underlying observations.
