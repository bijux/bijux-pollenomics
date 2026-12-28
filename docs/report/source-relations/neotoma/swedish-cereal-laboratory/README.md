# Swedish cereal laboratory evidence

This private source review inventories the dataset and sample owners in the retained Swedish register before interpreting cereal-label detections. It preserves separately authorized dataset notes and source-reported analyst fields, including omitted, null, empty and reported states. A source analyst is not automatically a laboratory, batch or independent reader. Notes remain source text until their actual method claims are assessed.

The assessed projection does not establish identification criteria, images, slides, laboratory batches, blanks, repeat readings, damaged-grain tallies or preservation status. A source-qualified preparation statement is retained where its exact native owner and note match; it does not validate identification. Missing evidence is not evidence that an analyst made an error or that cultivation was absent. Same-site literature leads do not establish that a protocol applied to a registered sample.

The source review retains one-grain rows from the identified historical lookup as leads, not totals of independent samples. A conditional comparison joins eligible source rows to their exact dataset, sample, source age claim and chronology model. Where one direct source row is the only reported positive record in a paired endpoint, an unresolved-identification scenario removes that source witness without turning the missing record into ecological absence. Other rows retain explicit unmatched, unavailable or multiple-support dispositions. These are historical source-point scenarios; no chronology, denominator, cereal taxonomy or vegetation interpretation is scientifically admitted. The wider taxonomy and reporting-status decisions remain with [#2118](https://github.com/bijux/bijux-pollenomics/issues/2118) and [#2119](https://github.com/bijux/bijux-pollenomics/issues/2119).

A separate synthetic negative control changes from a recorded separate rye channel to a broad cereal label under a changed analyst and vocabulary. The unchanged coarse count and an unknown, rather than zero, rye value expose a possible measurement break. This constructed case does not establish a historical switch, preservation problem or confusion rate.

## Private reproduction

Use a clean checkout with the locked `source-register` extra, the retained native and relational source evidence, the source register and screen, the captured current responses and historical DOI records, and the source-bound historical lookup. Count, method metadata and chronology uses are assessed again for the named private purpose `swedish-cereal-laboratory-review`; permissions for another purpose are not inherited. The output must be a new directory inside this repository's `artifacts/`.

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.cereal_laboratory.publication \
  --repository "$PWD" --output artifacts/cereal-laboratory-review \
  --raw "$NATIVE_DOWNLOADS" --relational "$RELATIONAL_EVIDENCE" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --screen "$RETAINED_SCREEN" --authority "$AUTHORITY_DIRECTORY" \
  --receipt-sha256 "$CAPTURE_RECEIPT_SHA256" \
  --lookup "$HISTORICAL_LOOKUP" --lookup-sha256 "$HISTORICAL_LOOKUP_SHA256"
```

The private bundle contains dataset and sample evidence tables, source-row leads and dispositions, conditional endpoint sensitivities, a synthetic control and a manifest binding source inputs, authority decisions and output hashes. Unavailable or denied inputs remain explicit. Original HTTP acquisition custody, independent reference material and public-release permissions are not asserted. Consult source and attribution conditions before downstream use; later sharing requires its own review.

## Krageholm original cereal channels

The private crosswalk matches [Gaillard-Lemdahl's KRAGMJNY profile](https://doi.pangaea.de/10.1594/PANGAEA.739395) and [Regnéll's KRAGJR profile](https://doi.pangaea.de/10.1594/PANGAEA.739394) to their separate native dataset and collection-unit owners. It requires a unique depth match within half the recorded archival increment before checking the counts. Taxon identity, native variable, count unit and observation occurrence remain attached to each row. Published terms and the [literal author lookup](../author-taxonomy-candidates/README.md) remain separate columns.

The comparison tests whether a named channel can be contained in the broad cereal count on the same count basis. Separately reported channels and matching values do not settle channel overlap. An original zero and an absent native datum remain distinct. Ordinary grass keeps its own channel. The original methods and their source references provide neither the required morphology nor a reviewed terrestrial sum, so the joint cereal total and terrestrial fraction remain unavailable. This source comparison provides no new national eligibility or chronology decision.

Use the locked `source-register` environment and supply the two original TSV exports and their captured PANGAEA rights pages, along with the same independently pinned native authority inputs. The command reassesses count and metadata use for the two Krageholm datasets and requires a private noncommercial declaration. It writes `cereal-crosswalk.csv`, `taxon-flow.svg` and a manifest. Run with `verify` in place of `publish` to compare all issued peers against a fresh source calculation. The archive comparison and its products stay private.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_taxonomy.krageholm_crosswalk.products publish \
  --repository "$PWD" --output artifacts/krageholm-cereal-crosswalk \
  --archive-directory "$PANGAEA_TABLES" --publisher-directory "$PANGAEA_RIGHTS" \
  --raw "$NATIVE_DOWNLOADS" --relational "$RELATIONAL_EVIDENCE" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --screen "$RETAINED_SCREEN" --policy "$NEOTOMA_POLICY" \
  --capture-receipt "$PUBLIC_CAPTURE" --capture-sha256 "$CAPTURE_RECEIPT_SHA256" \
  --responses "$PUBLIC_RESPONSES" --local-noncommercial-review
```
