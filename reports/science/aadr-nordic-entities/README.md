# Which AADR Nordic IDs reach the country products?

We joined every AADR v66 Genetic ID whose source Political Entity is exactly
Denmark, Finland, Norway or Sweden to the four retained country sample CSVs.
The [decision ledger](decisions.csv) records all 1,325 IDs, the source panel
row numbers, coordinate and chronology review states, and whether the ID
appears in its country product. The [result](report.json) binds the two
annotation panels, release manifest, source-accountability receipt and four
published sample CSVs by byte count and SHA-256.

| Source Political Entity | Source Genetic IDs | In country product | Excluded: no source coordinates |
| --- | ---: | ---: | ---: |
| Denmark | 654 | 653 | 1 |
| Finland | 124 | 32 | 92 |
| Norway | 131 | 130 | 1 |
| Sweden | 416 | 416 | 0 |
| **Total** | **1,325** | **1,231** | **94** |

Every nonpublished ID has a missing coordinate pair in the reconciled source
evidence; every published ID has a parseable pair. This explains the exact
94-ID source-to-product difference. It does not make an absent coordinate a
zero, and it does not establish that the 1,231 country rows have passed
scientific chronology, geography or source-rights review. The retained
[source-accountability receipt](../../../data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json)
still marks country assignment, map admission and scientific admission false.
Its chronology review remains method-specific even for IDs with numeric BP
values. These human metadata rows are not pollen observations, vegetation
measurements or genotype analysis.

The [producer](replay.py) uses the existing source-panel reconciliation and
country publication outputs. It refuses a changed source digest, duplicate
country ID, mismatched country label, published ID without usable coordinates,
or a source ID omitted despite usable coordinates. Reproduce into a new
directory from the repository root, then compare both files byte for byte:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
  reports/science/aadr-nordic-entities/replay.py \
  --repository . --output artifacts/jobs/aadr-nordic-entity-replay
```


## Actual country-record lifecycle verification

The source-bound [lifecycle account](../adna-source-lifecycle/report.json) adds a fresh execution of the four actual AADR country loaders and CSV writers. All 1,231 exported rows match the retained country products byte for byte across all 27 fields, including original date text, BP bounds, source family, namespace and accession lineage. The raw-source reconciliation again preserves 1,325 IDs = 1,231 published + 94 missing-coordinate exclusions.

The same execution checked four animal country bundles and the maintained DNA/pollen boundary controls. Its [capture](../adna-source-lifecycle/capture.json) records six native-zero stages, 26 controlled guards and the exact producer/observer identities. This is an independent comparison implementation on shared retained source lineage, not an independent human scientific review. Source chronology, country authority, rights and map admission remain unresolved. No genotype or propagation inference was performed.

The maintained replay uses a new artifact view for the declared input bytes, including retained gzip aliases; it never expands them into the canonical data tree. From the repository root, choose unused output directories:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python reports/science/adna-source-lifecycle/source_view.py --repository . --output artifacts/adna-lifecycle-source-view
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python reports/science/aadr-nordic-entities/replay.py --repository artifacts/adna-lifecycle-source-view --output artifacts/adna-lifecycle/human-entities
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python reports/science/animal-entity-capability/replay.py --repository artifacts/adna-lifecycle-source-view --output artifacts/adna-lifecycle/animal-entities
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python reports/science/adna-source-lifecycle/produce.py artifacts/adna-lifecycle-source-view artifacts/adna-lifecycle/country-contracts
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python reports/science/adna-source-lifecycle/verify.py artifacts/adna-lifecycle-source-view artifacts/adna-lifecycle/country-contracts artifacts/adna-lifecycle/independent-account.json
```

The original capture binds the executed source candidate and runtime. A later replay records correspondence on the invoking environment; it does not inherit the original native receipt, source version or scientific admission. Any changed source input, chronology/provenance export or country denominator refuses this retained comparison.

## Source coordinates and pinned country geometry

The optional country-support comparison asks whether each source-reported
Nordic Genetic ID has coordinates supported by Natural Earth 5.1.1 country
geometry. Its [ledger](country-support/decisions.csv) preserves all 1,325 IDs,
source-row links, panel coordinate-group counts/statuses and original product
membership beside the spatial result. The [result](country-support/report.json)
binds both original annotation panels, the release and accountability records,
four country products, and the validated boundary manifest/four country shapes.

| Source Political Entity | Matching strict containment | Spatial review | Missing coordinate refusal | Outside geometry and review band |
| --- | ---: | ---: | ---: | ---: |
| Denmark | 599 | 52 | 1 | 2 |
| Finland | 32 | 0 | 92 | 0 |
| Norway | 81 | 49 | 1 | 0 |
| Sweden | 385 | 31 | 0 | 0 |
| Total | 1,097 | 132 | 94 | 2 |

The 132 review rows comprise 130 points outside polygons but within the
existing 0.15-degree review band, and two source-country conflicts. Norwegian
source IDs `CGG_2_105915.SG` and `CGG_2_105916.SG` have coordinates strictly
inside Sweden. Their source labels and coordinates are retained as competing
claims; the calculation does not choose a corrected country or location.
Danish `NEO645.SG` and `NEO757.SG` lie outside all four country polygons and
the review band. Missing source coordinates remain refusals, not zero points.

Here `assigned` in the machine output means the geometric policy found one
strictly containing country matching the source label. It is not qualified
country, map or scientific admission. The 0.15-degree band is an angular
policy for reviewing exterior points, not measurement uncertainty, a physical
distance or permission to move a coastal point inland. Interior points are
not refused merely for being near a border. Source datum, coordinate precision,
archaeological locality accuracy, chronology and rights are unqualified by this
comparison. Modern administrative geometry does not establish ancient borders.

Each actual ID has one coordinate group. The maintained consumer also preserves
complementary missing panel evidence and equivalent numeric pairs with different
raw tokens; competing usable pairs or invalid nonmissing claims refuse. These
guarded branches are tested, not asserted to occur in the selected population.

In `decisions.csv`, each `source_rows` entry is a dataset name and one-based
CSV record ordinal, separated by `:`; entries are separated by `;`. The bound
release manifest maps each dataset to one source file, and `source_inputs`
records the manifest and panel paths, byte counts and digests. The report
refuses duplicate or delimiter-ambiguous dataset names. A reader with access to
the unchanged, identity-checked inputs can resolve each ordinal with a tabular
CSV parser and recover every original field, including missing and invalid
tokens. The ordinal counts records after the header, not physical text lines;
quoted fields can span lines. This source reference does not grant reuse rights
or turn a compatible chronology into an admitted date.

A separate [bounded observer](verify_claims.py) can check the represented
coordinate and chronology conflicts against a compiled formal checker. It
verifies the report's source and decision identities, row references and
serialized evidence decisions, but trusts the supplied checker and the Python
decoder. It does not validate spatial geometry or arbitrary report metadata,
authenticate acquisition or source truth, or confer scientific admission.

The actual command ran on 26 October 2026 with the consumed reader, helper and
country classifier committed at `0e780fcea0a979ae5a135128f2c0ff367ea47ae9`:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -B reports/science/aadr-nordic-entities/replay.py \
  --repository . --output artifacts/aadr-country-support/source-replay \
  --country-support
```

The invocation used `runpy` with these arguments and a 240-second alarm. Owned
session `39166` terminated with exit zero in 7.474 seconds; the two saved files
are byte-identical to its output. Disjoint chronology documentation advanced
HEAD while the consumed source and inputs stayed stable. The default mode also
ran to exit zero in session `97974` and reproduced the original membership
report and decision CSV byte for byte.

An independent standard-library observer parsed the original ANNO rows and raw
country polygons without the reconciliation or geometry implementation. It
checked every ID, panel/group status and source-row reference, then used winding
numbers and perpendicular edge distances to compare all five spatial fields.
It evaluated 435 distinct source-country/point pairs shared by 1,231 IDs, so
these IDs are not 1,231 independent spatial observations. All fields agree;
94 missing-coordinate refusals agree. Inputs were checked before and after.
Observer session `94811` exited zero in 2.546 seconds; its compact account is
`artifacts/aadr-country-support-observer/raw-source-observer.json`.

Twenty focused controls, configured Ruff and strict mypy on three changed
Python files passed. Controlled holes, overlaps, contacts, proximity thresholds,
raw-country conflicts and coordinate-group failures exercise branches absent
from the real polygons (which have no holes). An initial observer failure came
from candidate-country ordering and was corrected to the declared sorted order;
the literal failure remains under the observer artifact directory. No Shapely
run or independent human geography review is claimed.

This prepares the existing `aadr-country-map-scientific-admission` review
question with explicit per-ID spatial evidence. No country product, source
coordinate, chronology or admission decision is promoted by this result.

### Original sample-source follow-through

The AADR rows identify the two conflicting records as Aunvollen
(A7437/T20248 Individual2) and Fauskland (T11792c), citing the
[Celtic ancient-genomics preprint](https://doi.org/10.1101/2025.02.28.640770).
Its data route points to the companion study and ENA project PRJEB87274.
The exact public archive records provide useful source leads:

| ENA sample | Native alias | Reported country | Coordinates in sample XML |
| --- | --- | --- | --- |
| [SAMEA117823048](https://www.ebi.ac.uk/ena/browser/view/SAMEA117823048) / ERS23812695 | CGG105915 | Norway | absent |
| [SAMEA117823049](https://www.ebi.ac.uk/ena/browser/view/SAMEA117823049) / ERS23812696 | CGG105916_CGG105917_CGG105918 | Norway | absent |

Both XML records were acquired once on 26 October 2026 into the shared source
store's `adna/prjeb87274/`, with actual HTTP/capture metadata. Their respective
identities are 2,328 bytes / SHA-256
`b222acea6afbd4451d901667c95bfde724fcb1d1f415cca08a120f9546417561` and
2,408 bytes / SHA-256
`04d80c397aa1e6aea484998706ff0ebb4345843414a3f61d40acf0533826c510`.
A separate standard-library XML parse verified the native accessions, aliases,
country and absence of coordinate/locality attributes. No sequence or genotype
data were acquired. ENA/INSDC metadata access policy is retained without inferring
an additional Creative Commons license.

The source `collection_date=2020` is archive metadata; it does not date these
ancient specimens. The combined alias is not proof of three independent
specimens or a completed AADR-to-skeletal-sample crosswalk. These records
corroborate the archive's Norway label but do not resolve the coordinates.
An apparent longitude shift or a place-name match cannot supply a correction.

The user subsequently supplied the original v2 paper, Table S1.1 workbook,
archaeological **S7** and genetics **S4** of the
[companion Germanic study](https://doi.org/10.1101/2024.03.13.584607).
The earlier primary bioRxiv supplementary/JATS HTTP 403 failures remain history;
these attachments are now available and consumed. The
[scoped source account](country-support/README.md) reconciles six worksheet rows,
162 descriptive cells and both annotation-panel records for each conflicting ID.
The genetics supplement explicitly identifies the three Fauskland samples as
one merged individual. Aunvollen's site paragraph distinguishes three differently
dated individuals, without explicitly binding Individual 2 to one laboratory
result. Country/coordinate/date contradictions remain visible; no coordinate or
selected chronology was changed. The existing
`aadr-country-map-scientific-admission` question in the
scientific review register now concerns the
precise residual source interpretation/correction, not another download of these
files. No custodian was contacted; both country conflicts remain review cases.

A distinct [author-deposited isotope workbook](https://data.mendeley.com/datasets/3pkp8kg6g3/2)
was subsequently recovered under DOI `10.17632/3pkp8kg6g3.2` (version 2,
CC BY 4.0). Its 26,099 bytes, SHA-256
`5eb9d06c6bb3864ec355bb7a80c05fe7089a7817d2c27277d5fe77361daeaf4c`,
remain once in the shared source store at
`adna/aunvollen-isotopes/multi-isotope-measurements.xlsx`.
A separate ZIP/XML inspection confirms sheet rows 44–48 share museum ID
T20248 but distinguish juvenile, old adult and young adult A7437 specimens.
The sheet reports context Steinkjer, coordinates 64.014807 / 11.495648 and
the literal county Sør-Trøndelag. It supplies no CGG identifiers or
"Individual 2" crosswalk and contains no T11792 entry. The differing specimen
chronology entries cannot be assigned by museum number alone. These are
source-owned contextual leads, not corrected AADR coordinates, a verified
country/county interpretation or proof of specimen independence. The source
labels and their ambiguity remain explicit.

The [historical aDNA contract adjudication (withheld from current qualification)](https://github.com/bijux/bijux-pollenomics/blob/0fbedcb60d7771b5b3ef849a214e45fb5b665095/reports/science/source-cohorts/adna-current-contract-adjudication.json) remains historical provenance. It is withheld from current qualification and supplies no current source or scientific admission.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Exact AADR v66 Nordic source-ID membership/coordinate refusals and actual four-country source-to-CSV lifecycle preservation across all27export fields; DNA remains outside pollen semantics.

**Unsupported claim.** Scientific chronology validation, source-country authority, map/rights/biological admission, genotype or propagation inference.

**Actual verification performed.** Actual six-stage source/country lifecycle replay native0:1325source IDs reconciled, all1231four-country CSV rows byte equal across27fields, all4animal bundles equal,10animal source-domain flags checked and26controlled boundaries passed. A separate stdlib observer compares retained source lineage; no independent human review. The earlier six-stage native-zero wording is retained historical prose. These current checks do not recover or validate its missing original receipts. The currently authenticated earlier saved-evidence job had inventory exit zero, observer exit one and aggregate exit one; a later saved observer and the separate current human export passed in their own recorded epochs. A separate maintained source replay from commit 601112dd1f4b9e09d2cfdec7fa57d9f4ae3303a7 produced the current default 29-field human CSVs, GeoJSON and complete typed records for all four countries. An independent original-ANNO reconstruction checked every value and retained 1231 unique published IDs; the saved source account still has 1325 IDs and 94 coordinate exclusions. The original row-support audit found 1211 duplicate IDs, 0 disjoint support pairs and 0 merged-hull gaps. Those are literal observed counts, not chronology calibration; all 1325 source chronology decisions still require review. A separate saved human/animal observer preserves false pollen eligibility and measurement-leakage flags, all four blocked native taxon witnesses and the original failed aggregate. The joint metadata check supports software-domain separation for these observed populations, but whole ADNA-001 remains open because no fresh current animal source-to-country producer is established. The public source packet and bounded metadata authority preserve exact inputs, source epochs and receipts. Historical v1 products and the original lifecycle account are unchanged. Genotype, biology, rights, ecology, PROP-004, pollen and LRA admission remain unestablished.

**Remaining input or review.** The 94 absent-coordinate IDs are correctly excluded from country products, but the 1,231 country rows lack scientific chronology, geography, map, country-authority and rights admission. Resolver: AADR source custodian and chronology/geography reviewer Reopen when: Versioned source coordinates and qualified country, chronology, map and rights decisions are bound per ID.

**Cause category.** data|qualified review

**Consequence.** Keep human aDNA rows as context, not pollen, vegetation or admitted spatial events.

**Precise next acceptance route.** Obtain per-ID chronology, political-country authority, map-admission and rights decisions; rerun the AADR decision ledger and only then revise reports/science/source-cohorts.md.

**Negative or refused result.** 94 IDs excluded for missing source coordinates; 1,231 published country rows are not thereby map or scientifically admitted.

**Matched denominator.** 1,325 source IDs = 1,231 country-product rows + 94 coordinate exclusions across DK/FI/NO/SE.

Retained evidence: [reports/science/aadr-nordic-entities/report.json](report.json), [data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json](../../../data/adna/species/homo_sapiens/review/aadr_v66_source_accountability.json), [reports/science/adna-source-lifecycle/report.json](../adna-source-lifecycle/report.json), [reports/science/adna-source-lifecycle/capture.json](../adna-source-lifecycle/capture.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
