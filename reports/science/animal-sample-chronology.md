# Why source animal ages and specimen identities remain refused

## Our decision

The horse tables in [Fages et al. (2019)](https://doi.org/10.1016/j.cell.2019.03.049)
provide an `Age (years ago)` field, which we preserve as source text. We refuse
its conversion to a BP interval until the field-specific epoch and age scale
are established. The article relates specimen-name ages to 2017, using direct
radiocarbon dates or archaeological context. Table S1 also contains distinct
radiocarbon columns, an explicit `(from 2017)` header, and IntCal13 unmodelled
BC/AD columns. These different fields require separate interpretation; we do
not apply a universal 67-year shift or claim a new radiocarbon calibration.

A mixed project-level dating description does not establish that every native
elapsed-age value is a direct radiocarbon date. For example, `Batagai_5155` has
an elapsed-age value of 5155 while the retained Table S1 radiocarbon and
calibrated-date cells on its row are blank. The imported elapsed field retains
unresolved dating evidence and precision. Independently documented per-row
evidence remains distinct from the refused conversion.

We also treat two `SRP073444` BioSamples, `SAMN04631877` and `SAMN04631967`, as
unresolved physical specimen identities. Their [governed sample rows](../../data/adna/governance/source_library/projects/SRP073444/sample_master.json)
have distinct accessions but share the paper label `Palm143`. We refuse their
sample identity before evaluating whether their coordinates are mappable. A
nearby or missing coordinate cannot establish that they are independent
specimens.

## Obishir extraction and deposited-sample populations

PRJEB41594's expected biological population remains **unknown** after reading
the retained primary sources. The [Obishir paper](https://doi.org/10.1038/s41562-021-01083-y)
assigns shotgun raw files to that project in its final Data Availability section,
without specifying a closed project sample count. Its Reporting Summary page 2
selects six best-preserved specimens for genomic sequencing; page 3 describes
DNA extraction from six teeth, then five samples advanced to deep shotgun
sequencing. These are distinct analysis-stage populations. The summary's own
accession statement still contains an upload placeholder and cannot be cited
as an explicit five-sample project declaration.

The retained complete ENA run report has five runs, five experiments and five
BioSample aliases, but equality of these captured counts does not establish the
paper's expected biological denominator or independent individuals. All five
aliases match their original XML: OB20-01, OB20-06, OB21-04, OB21-06 and OB20-04.
Four retain native Ovis aries identity; OB21-04 / SAMEA8022722 retains Capra
hircus and its project-species mismatch. Supplementary Appendix F / Table 7
also identifies that Capra specimen. We do not call these five sheep or infer
the identity, failure, duplication or disposition of the additional selected
entry from the difference between six and five.

The [project master](../../data/adna/governance/source_library/projects/PRJEB41594/sample_master.json)
now records `source_population_unresolved`, the exact source-stage distinction
and Reporting Summary locator. Expected and unresolved counts remain null;
the five recovered/final records, all specimen fields, dates, coordinates and
the goat mismatch remain unchanged. Reopening requires a source-owned
specimen-to-analysis-stage crosswalk and a closed project submission roster.
Archive aliases, library counts and the Reporting Summary's Obishir site/permit
statement alone do not supply that evidence.

At committed source `8fa209201bb67906699a9ee02112ee92f0059ec7`, the maintained
one-project consumer and exact header/row comparison passed in 2.07 process
seconds with 78,331,904 B peak process RSS, within 60 s / 512 MiB / 8 MiB.
All 6,126 frozen source/input files and HEAD/index remain unchanged; only
status, provenance and source-locator headers differ. Two existing source-native
taxonomy controls, scoped lint/format and strict types pass. Independent original
page/ENA review agrees with the unresolved population decision. The initial
comparison failed because its wrapper expected `schema_version` inside the
native `as_dict`; the corrected wrapper uses the existing materializer envelope.
That failure remains preserved, with no source, data or scientific criterion
change. Both attempts and the final small product stay under
`artifacts/root/prjeb41594-population/`. No all-project materializer, chronology
census, model, atlas or source acquisition ran; aggregate intake/yield views
were not regenerated. Earlier Obishir dating-caution results remain unchanged.

## Bovine source panels and captured project populations

The [Nature source for PRJEB75467](https://doi.org/10.1038/s41586-024-08112-6)
explicitly declares **50 new samples** in its supplement, physical page 3
(printed page 2). Supplementary Data 1, cells A2:AB51, has 50 populated unique
Analysis IDs. Its literal Species column contains 41 Bos primigenius, eight
Bos taurus and one Bos admixed labels. Final Data Availability assigns new
reads and alignment files to PRJEB75467, separately from previously published
ancient and modern comparison data. This supports a published new-sample
denominator of 50; it does not establish 50 independent individuals, 50 aurochs
or a reviewed taxonomic change to the existing archive records.

The retained project snapshot contains **664 runs / 44 BioSamples**. The
[current master](../../data/adna/governance/source_library/projects/PRJEB75467/sample_master.json)
has 45 rows, including provisional supplement-only Fre1, and 44 records marked
final under the existing archive-identity rule. Its expected count is now 50.
The maintained counter reports six unresolved as **50 expected minus 44 final
archive-identity rows**, not five from subtracting the 45-row union. That is an
administrative balance, not six authenticated missing biological individuals.

Six source IDs lack exact captured filename stems: Fife1, Fre1, Narym1, Padova2,
Shauke8b and Var3. There is also a separate alias ambiguity: SAMEA115574406
contains both Borly4a and Borlya filenames, while SAMEA115574408 also contains
Borlya. We preserve every original row and do not turn those filenames into a
clean one-to-one specimen crosswalk. The supplement restricts the eight named
ASIAPAST samples BZL1, BZL2, NVL1, NVL3, KOL9, KOL10, ROS001 and ROS002 to
non-commercial use. This source-count curation grants no additional data-use
permission or genetic-analysis admission.

The separate [Science supplement for PRJEB31621](https://doi.org/10.1126/science.aav1002)
supports **66 ancient source IDs** in Table S1, pages 55–57. CPC98 is explicitly
previously published and enters the broader analysis in Table S2; Table S6,
page 68, separates nine modern genomes attributed to this study from 14 reused
genomes. The retained article HTML is a PubMed landing-page capture, not the
full Science article. Its 67-genome abstract is not a project deposition census.

The retained PRJEB31621 snapshot has **364 runs / 77 BioSamples**. Its
[78-row master](../../data/adna/governance/source_library/projects/PRJEB31621/sample_master.json)
is a union of 65 ancient-source/archive joins, twelve archive-only owners and
provisional supplement-only Men1. All 77 archive owners remain present.
Sixty ancient joins use literal filename prefixes and five use explicit library
aliases. The supplement identifies Men1 as `JK95-7-3-166-180('97)d`; it does not
bind that specimen to archive MV013 / SAMEA5577376 and its 24 runs. The nine
modern ERS identifiers likewise lack a retained ERS-to-SAMEA crosswalk and
closed project/reused-data inclusion decision. Expected and unresolved project
population therefore remain null, now with precise source-population provenance
rather than a generic weak-capture explanation. The 66, 67, 77 and 78 counts
describe different populations.

At committed source `8fe41f69d700a23eb30bdc6bd296d25fa399cdcb`, both maintained
project-master consumers and exact saved-row comparisons passed on their first
attempt in 2.15 process seconds, peak process RSS 89,784,320 B, within
60 s / 512 MiB / 8 MiB. All 6,126 frozen source/input files and HEAD/index stay
stable. PRJEB31621 changes three diagnostic headers; PRJEB75467 changes five
count/provenance headers. All 123 existing rows, provisional identities, native
taxa, dates, coordinates and source lineages remain exact. Two existing source
controls plus six project subtests and scoped lint/format/strict types pass.
Independent original PDF/workbook/ENA reviews distinguish these populations.
Products and guards remain under `artifacts/root/bovine-project-populations/`.
No global materializer, chronology census, model, map or source acquisition ran;
aggregate intake/yield views were not regenerated. Full named-project identity
recovery and biological/scientific acceptance remain open.

## Felid genome panels and project populations

The [Science cat study](https://doi.org/10.1126/science.adt2642) reports 70
ancient and 17 present-day/museum genomes in its deep-sequenced cohort. Tables
S3 and S4 enumerate those 87 owners: S3 has 70 distinct ancient CatIDs across
98 sequencing/resequencing rows, and S4 has 17 modern/museum entries. Its methods
also describe 225 ancient remains processed and shallow-sequenced before deep
selection. Data Availability and MDAR page 2 assign genomic FASTQ data to
PRJEB81815 without limiting submission to the 87 published genomes. We therefore
keep the [project expectation](../../data/adna/governance/source_library/projects/PRJEB81815/sample_master.json)
**unknown**. The 87 recovered rows, 84 final identities and three ambiguities
are captured counts, not a closed biological project census. The conflicts
`778_Fss`/`778_Fsl` (SAMEA120246597), `779_Fss`/`779_Fsl` (SAMEA120246598) and
`BG05`/`BG5` (SAMEA120246599) remain. An initial review recommendation to use 87
was rejected before adoption because it conflated deep selection with deposition.

The separate [China felid study](https://doi.org/10.1016/j.xgen.2025.101099)
explicitly describes **22 newly collected ancient felid bones**, seven nuclear
and 22 mitochondrial genomes. The retained full article is supplementary
`1-s2.0-S2666979X25003556-mmc8.pdf`, not the redirected article HTML: physical
page 15 (printed e2) describes sampling and page 9 binds FASTQ to PRJNA1178732.
Workbook `mmc3.xlsx`, sheet A rows 4–25, enumerates the same 22 distinct FSIDs
as the [current master](../../data/adna/governance/source_library/projects/PRJNA1178732/sample_master.json).
FS12 resequencing supplies no additional specimen. This supports expected,
recovered and final counts of 22 and an administrative unresolved count of zero.
It does **not** establish native accession-to-FSID joins: existing blank native
IDs stay blank. Fourteen source Felis catus, seven Prionailurus bengalensis and
one literal Felis ornata are not 22 domestic cats; the article's ornata-or-bieti
interpretation and biological independence remain unresolved. Comparison sheets
are outside the newly collected population.

## Pig, sheep and camel deposition scopes

For [PRJEB30282](https://doi.org/10.1073/pnas.1901169116), the retained article's
Data Availability (`fn8`) assigns ancient and modern reads without a numerical
project roster. The captured **632 runs / 343 BioSamples** partition exactly
into 320 archive-selected Dataset S1 lab codes and 23 Dataset S2 modern
`this_study` accessions (rows 2–24); the 116 reused S2 entries do not overlap
those accessions. The broader S1 has 2,322 populated lab-code rows / 2,321
distinct codes, including the repeated LG370 rows A980 and A1657. Its 597
positive-read rows include 277 outside the captured 320; those are not
automatically missing deposits. The study's 2,099-member analysis, 557 new
mitochondrial genomes (230 PCR / 327 NGS) and 63 nuclear genomes use different
units. The [343-row pig master](../../data/adna/governance/source_library/projects/PRJEB30282/sample_master.json)
therefore retains null expected/unresolved counts. The 23 modern accession
subgroup is closed; the ancient deposition population still needs a
source-owned specimen/extraction/submission roster.

For the [PRJEB36540 sheep study](https://doi.org/10.1038/s42003-021-02794-8),
the retained file named `article.pdf` is HTML. Its methods and Data Availability
distinguish **180 archaeological bones/teeth**, 29 Illumina sample owners plus
negative controls, four selected nuclear genomes and 91 mitochondrial
assignments. FASTQ belongs to PRJEB36540, Sanger sequences to GenBank
MT321187–MT321260, and reused Obishir data to PRJEB41594. Supplementary Data 1
has 180 numbered specimens; Data 2 has 29 distinct SampleIDs across repeated
capture/sequencing representations. The [190-row union master](../../data/adna/governance/source_library/projects/PRJEB36540/sample_master.json)
contains the 180 Data 1 rows and ten Data 2-only labels. The five captured ENA
BioSamples are another population, not the expected total. `TEP5` and `TEP05`
have different excavation tokens and are not automatically merged. Expected
and unresolved project counts stay null pending assay/deposition scope and
cross-table specimen identity. Turkish specimen-use/export restrictions remain.

For [SRP073444](https://doi.org/10.1111/1755-0998.12551), the retained full ENA
report already has **107 runs / experiments / BioSamples**, mirrored under
PRJNA317727. Its exact author-label/treatment multiset matches original Table
S3: 63 DSL-capture rows (physical rows 3–65), eight TD rows (67–74), 21 paired-end
shotgun rows (76–96) and 15 single-end shotgun rows (98–112). These 107 technical
representations cover **63 author labels**: 28 appear once, 26 twice and nine
three times. They are not 107 independent camels. Table S1 instead enumerates
77 sampled IDs: 54 ancient domestic, 22 wild dromedary and one Camelus thomasi.
Deposited labels cover 42 domestic and 21 wild IDs; the other 14 S1 entries
cannot simply be declared missing biological deposits.

The native SRA capture explicitly says items 1–20 of 107. Accordingly, the
[current master](../../data/adna/governance/source_library/projects/SRP073444/sample_master.json)
contains only 20 accessions / 19 author labels, with 18 final identities and
the two Palm143 ambiguities described below. A complete technical roster is
available locally; the unresolved fact is which denominator and
accession-to-extraction-to-specimen correspondence governs the biological
project expectation. It remains null, along with unresolved count. Neither
20, 63, 77 nor 107 is substituted into that field. No new acquisition or
automatic collapse of the two Palm143 BioSamples is justified by this review.

At committed consumer source `1e216e238b93089be7459543b2c9ac9beb7c0777`, all five
maintained project-master consumers passed on their first attempt in 2.90
process seconds, peak process RSS 144,211,968 B, within 60 s / 512 MiB / 8 MiB.
All 6,127 frozen code/source/input files and HEAD/index remained stable. The
**662 existing rows are unchanged**. Four projects change three diagnostic
headers; PRJNA1178732 changes five count/provenance headers. Native UTF-8/EOF
representation is preserved. Five existing source/taxon/recovery controls,
four scope-precedence checks and scoped lint/format/strict types pass; five
earlier population profiles remain unchanged. Independent original article,
supplement and accession reviews support the scope distinctions. Camel DOCX
members were streamed in place without copying the 170,976,839-byte document.
Actual products and source freeze remain under
`artifacts/root/source-population-review/native-consumers/`; source reviews
remain under the corresponding `artifacts/covariance-observer/` and
`artifacts/wetland/` project-population directories. No global materializer,
chronology census, model, map, genotype analysis or source acquisition ran.
Aggregate intake/yield views and all biological/scientific admissions remain
unchanged. A balanced source-label count does not establish specimen independence.

## Identified owners without dates and newly sequenced prior samples

Two source-selection rules previously omitted identified owners. The Canary
[goat supplement](https://doi.org/10.1016/j.isci.2025.113771), Table S2 row 22,
records PGULL-2131 / library LLD-1388 from Tubo Volcánico–Los Roques de García,
Tenerife. Its chronology cell contains literal `-`. Table S1 row 91 separately
identifies it as goat, sequenced and included. Requiring a cleaned date to retain
its identity dropped this owner. The corrected projection retains its source
label, locality and coordinate tokens, with empty chronology and native IDs.
Its source excerpt preserves the dash. This adds one source owner to the
[Canary master](../../data/adna/governance/source_library/projects/PRJEB90261/sample_master.json),
73 to 74, without supplying a dated observation or an accession crosswalk.
The supplements' 190 screened remains, 174 sequenced entries, 77 included
entries and 74 mtDNA-table owners remain distinct. The retained article HTML
is a redirect; whole-project expected and unresolved counts remain null.

The [Nature horse study](https://doi.org/10.1038/s41586-021-04018-9) describes
264 sequenced ancient specimens, including 16 with additional sequencing of
previously reported data. Nine reused-only ancient genomes bring its analysis
to 273. SI Table 1 column O partitions those rows into 248 `this study`, eight
`this study + Fages et al. (2019)`, eight `this study + Gaunitz et al. (2018)`
and nine prior-only entries. The old equality filter admitted only the first
category. The corrected projection admits exactly the three newly sequenced
categories and keeps the nine reused-only rows outside this project's master.
This recovers 16 project-associated source owners, not 16 newly independent
animals. Every added owner has an exact native submitted-filename/BioSample
join. All 248 prior rows remain exact, including CAR05_Hun_m2458's blank native
accession: the archive's CAR05_Hun_m3130 filename does not authorize an age-suffix
alias or date correction. The [current horse master](../../data/adna/governance/source_library/projects/PRJEB44430/sample_master.json)
therefore has 264 rows, 263 with native accession joins, with prior-publication
overlap preserved in their source excerpts. Expected/unresolved project counts
remain null rather than claiming an exhaustive screening population.

All 16 added `AgeEstimate (BP)` cells in source column M are shared-formula
followers with stored numeric caches. The projection preserves the source
cached-age interpretation; it does not evaluate the formulas or create a new
radiocarbon calibration, date convention or independent chronology. The
independent observation retains each formula's attributes and cached token.
Native formula cells in technical columns X/Y are outside the selected
identity/date/GPS/publication fields.

At committed source `d6c545c3ac3b1304d9535e4a6409e4511bb3a705`, the two maintained
native consumers passed on their first attempt in 2.47 process seconds, peak
RSS 167,395,328 B, within 60 s / 512 MiB / 8 MiB. All 6,128 frozen code/source/
input files and HEAD/index remained stable; all 321 existing rows remain exact,
with only these 17 owners added. Proposed JSON and CSV outputs use the existing
materializer serializers. Fourteen targeted selection/interface/source checks
and scoped lint/format/strict types pass. The independent goat source observer
passed in 0.22 s / RSS 62,406,656 B, confirming all 74 original table owners,
the 73 unchanged rows and the single undated addition. The independent horse observer passed in 0.39 s / RSS 68,304,896 B, confirming
all 248 complete prior rows and their order, exactly 16 additions, nine reused-only
exclusions and unchanged CAR05 accession refusal. Two earlier observer failures
remain: one rejected legitimate formula cells before row comparison; the next
found a single trailing-space presentation mismatch in source C68. Read-only
comparison of all 16 owners and every field established that mismatch alone;
the corrected observer retains the original literal cell and compares its
edge-trimmed presentation, preserving internal whitespace and combining Unicode.
Neither correction changed the producer, source bytes, date caches or scientific
criteria. Source-free observer controls pass (21 goat / 37 horse checks).
Actuals remain under
`artifacts/root/source-owner-recovery/` and the respective
`artifacts/covariance-observer/prjeb90261-population/` and
`artifacts/wetland/prjeb44430-population/` observer directories.

This is source-owner recovery. The project and species followthrough below
now carries these 17 owners into normalized metadata. Earlier global chronology
reviews and map/index layers retain their previous producing epochs and do not
yet include them. No new dates, access rights, biological independence,
ecological events or scientific endorsement follow.
No global materializer, normalization writer, chronology census, model, map,
index, genotype analysis or source acquisition ran for this result.

## Sample-owned chronology after source recovery

The two project evidence sets and the affected goat/horse normalized exports
now include the recovered owners. All **628 existing normalized sample records**
remain exact. Goat records increase from 78 to **79**, horse records from 550 to
**566**; the two species now contain 645 source records. Their eight and nine
normalization refusals remain unchanged. These are source/project records,
including known publication overlap, not 645 independent animals or additional
pollen observations.
With the other species unchanged, the stored normalized foundation increases
from 1,464 to 1,481 source records. This read-only export accounting does not
refresh the earlier global chronology, atlas or index products.

The [Canary project](../../data/adna/governance/source_library/projects/PRJEB90261/sample_chronology.json)
has 74 sample-owned site/locality/chronology/provenance packets and 23 locality
worksheet rows. The [horse project](../../data/adna/governance/source_library/projects/PRJEB44430/sample_chronology.json)
has 264 packets and 119 worksheet rows. Across all their projects, the two
species have 24 and 244 locality summaries. PGULL-2131's three normalized age
bounds remain null, its date/native accession stay empty, and its chronology
evidence and precision remain unresolved. Its new locality contributes an
explicit undated child support; no locality or publication year supplies a date.

The sixteen horse additions create five source locality groups and extend
Botai by four owners, Halvai by two and Tepe Hasanlu by five. Site-context date
text clears when it can no longer represent every member: Hasanlu's three
previous members shared 2718 BP, whereas its eight members now have source ages
2613, 2718, 2740, 2818, 2828 and 2863 BP. Halvai's two previous members shared
3806 BP; its four members now include 3806, 3845 and 3905 BP. The two context
records' outer time bounds remain null and dating basis unknown. Individual
dates never change. This suppression affects the corresponding site-evidence
and coordinate-provenance context fields, not sample chronology.

Hasanlu's representative provenance changes from the original SI Table 1 row 15
(Hasanlu2327 / SAMEA9533260) to the newly included first row 14 (Hasanlu1140 /
SAMEA9533259). All eight members share the same source coordinates
37.004486 / 45.458817. Only the aggregate source locator/excerpt follows that
representative; this selects neither a different location nor a new date.

The existing writer upgrades the horse locality export envelope to its maintained
v2 contract. All 239 earlier horse locality groups retain their source values,
with explicit display-only chronology roles and exact sample-owned child
packets. Only the three expanded groups change their coverage hulls. New or
expanded hulls remain display summaries: they do not replace child intervals,
fill disjoint gaps or create observations. JSON and CSV retain their owning
serializers, including the explicit lowercase boolean representation for
normalized `comparator_context`; missing dates remain distinct from zero.

At committed source/data `7350f4b9f71235cf65c436d41809313acfd9d4eb`, the bounded
native consumer produced exactly **46 files / 17,819,821 bytes** in 11.86 process
seconds, peak process RSS 283,590,656 B, within 180 s / 768 MiB / 32 MiB total
outputs. All 6,574 frozen code/source/data/link entries and HEAD/index stayed
stable through producer and independent observation. The independent saved-output
observer passed in 0.98 s, RSS 146,014,208 B, within 180 s / 512 MiB / 8 MiB;
its receipt explicitly lists the aggregate, schema and representation differences
above. Sixty-one synthetic observer controls pass. Eleven existing normalization,
source-recovery and sample-owned locality checks pass, along with scoped
lint/format/strict types. Installation copies only the qualified 46 outputs,
without rerunning their producers.

The first native comparison stopped because it compared in-memory tuple lineage
with baseline JSON lists. Its 28 completed project outputs remain retained.
A narrow diagnostic and independent JSON reading establish that all 78 prior
goat records were already identical when serialized. The corrected orchestration
uses the existing native JSON representation, without changing source values,
criteria or production code. Two observer failures also remain: an incorrect
per-row schema-version assumption, then a boolean CSV spelling assumption.
Only observer shape/serialization handling changed. All original scripts,
products, resource records and failed logs stay under
`artifacts/root/source-owner-followthrough/` and
`artifacts/covariance-observer/source-owner-followthrough/`.

The canonical project dossiers now record the added undated chronology obligation.
Their work-item totals sum missing, ambiguity and conflict flags; they do not
count distinct specimens or independent observations.
No source acquisition, all-project materializer, model, genetic analysis, map or
index writer ran. The earlier global chronology review and map/index products
still describe their original qualified populations. Their consequential
followthrough remains separate from this completed project/species metadata
result, and biological, field, rights and independent-review acceptance stay open.

## Qinghai contextual ages and radiocarbon evidence

The [Qinghai goat supplement](https://doi.org/10.24272/j.issn.2095-8137.2025.080)
qualifies four dates that the generic importer previously labeled direct
radiocarbon measurements. Table S2 cells R3, R4, R5 and R7 contain the literal
`3480 – 3580a`, belonging to **DC23, DC27-HE, DC40 and DC48-1**. Footnote A8
explicitly says that marked specimens were not directly radiocarbon dated and
that their assigned dates come from archaeological context. The unmarked
DC47_4HE cell R6 remains a separate source assertion.

The source-specific parser now retains the marked age and A8 explanation in
provenance, with explicit archaeological-context basis, `archaeological_context_date`
evidence and `contextual_interval` precision. The
[project chronology](../../data/adna/governance/source_library/projects/PRJNA1328209/sample_chronology.json)
and its provenance expose `numeric_interval_with_caveat` comparability for
those four owners. If a marked value lacks its explanatory footnote, the parser
keeps its evidence unresolved rather than inferring direct radiocarbon support.
This is a source-qualifier correction, not a new dating or calibration procedure.

All five identifiers, native-accession blanks, coordinates, taxa and numeric
ages remain unchanged: **3480–3580 BP, retained mean 3530**. The unmarked DC47_4HE
master and normalized row are completely unchanged. The other 75 normalized
goat records also remain exact, including undated PGULL-2131. Locality membership
and coverage bounds stay fixed; four child packets now carry the contextual
evidence and source caveat. Shared archaeological context does not supply four
independent radiocarbon observations. The existing test that called DC23 direct
was corrected against the original footnote, rather than treating its old
expectation as scientific authority.

At committed source `1877db1946e9ce60911ac51bcb59d2df44686e0b`, the native
25-product consumer passed on its first attempt in **10.27 process seconds**,
peak process RSS **276,463,616 B**, within 60 s / 512 MiB / 8 MiB. Its candidate
contains 1,634,724 bytes; 21 files differ and four remain identical. All 6,577
frozen code/source/data/link entries and HEAD/index stayed stable through the
producer and final input guard. The independent literal-XML/saved-output observer
completed with a verified result in **0.47 s / RSS 40,714,240 B**; it authenticates
the original 42,068-byte workbook, the four exact marked cells and A8, complete
owner/value preservation and the 25 output identities. Twenty source-free
observer controls and seven relevant parser/normalization/interface checks
pass; configured lint, format and strict types pass for all three code/test
files. The observer finished and saved its verification before its agent turn
reported a capacity error; the existing completed result was collected without
another observer run.

Source/workbook SHA-256 is
`b0aded81cd60083c3e387dc8edebf3c3a5fd24bde06a5b55fd266bec8b85378f`.
The independent result SHA-256 is
`6907257a8255c6ffdd2a8da03ec1f5a944dbdbd488b89ef17cbe43aee4f875d8`.
Actuals and installation readback are under `artifacts/root/qinghai-context-dates/`
and `artifacts/covariance-observer/qinghai-context-dates/`. Only the qualified
changed outputs are installed. Raw sources and selected ages remain unchanged. No genetic analysis, model,
map, index or acquisition ran. The pending current
global chronology/atlas consumer must carry these four caveats together with
the 17 recovered owners; older global products retain their producing scope.

## Current saved-owner chronology and global accounting

The [global chronology rows](../../data/adna/governance/source_library/sample_chronology_review.json)
and [provenance packets](../../data/adna/governance/source_library/sample_chronology_provenance_review.json)
now contain **1,492 source owners**: the previous 1,475 plus the recovered
Canary goat and sixteen horse owners. All 1,471 unaffected earlier rows remain
exact. The four Qinghai rows carry the contextual-evidence corrections above;
all original numeric ages and coordinates remain unchanged. The
[normalized foundation](../../data/adna/governance/animal_sample_foundation_truth.json)
now accounts for **1,481 nonhuman sample records**, including 79 goat and 566
horse records. These are source-record counts, not independent animals.

The strict saved-master/chronology/site join partitions all 1,492 owners into
**335 displayable chronology nodes and 1,157 refusals**. Sixteen recovered horse
owners add nodes; the recovered PGULL-2131 remains undated and refused.
Refusals comprise eleven unresolved identities, 790 noncomparable chronologies
and 356 unavailable mappable coordinates. The four Qinghai nodes retain their
3480–3580 BP support with contextual caveats. The fresh world projection has
335 nodes; Europe-plus and Nordic projections each retain thirteen. Every node
remains display-only, with classification, ranking and propagation refused.

At committed source `4a156c4341e6fdc5b3247aed9f616a1b1770b552`, the existing
saved-row builders and serializers produced sixteen candidate outputs in
2.94 process seconds with peak RSS 248,250,368 B. An independent literal-JSON
readback reconciled every source owner, node, refusal, original numeric field,
new owner and contextual caveat in 1.46 seconds, peak RSS 174,735,360 B. All
6,454 source/input/link entries and HEAD/index remained unchanged through both
terminals and the final readback.

The native process exited one at its final output-total assertion: its collector
included preserved products from an earlier failed attempt. Independent
measurement of all current native products, input freeze, runner, protocol and
logs gives 14,308,341 B, within the original 16 MiB limit. This collector failure
remains explicit; the native consumer was not rerun to hide it. The earlier
attempt refused a missing layer traceability binding; the orchestration then
used the existing binding helper, without changing source data or acceptance.
The actuals, partial products, logs and independent proof remain under
`artifacts/root/animal-source-consumers/`.

Ten qualified foundation/global-review outputs are installed. Their dependent
atlas, map, index and served-runtime qualification is now complete as described
below, with the original producing source identities retained. No raw-source census, normalization,
model, calibration, genotype analysis or source acquisition ran for this
saved-data consumer. Scientific specimen identity, field permissions and the
broader acceptance remain open.

## Current locality atlas, maps and temporal runtime

The current saved atlas accounts for **1,481 normalized source records** as
**335 mapped records and 1,146 explicit exclusions**, across **167 locality
features**. The seventeen recovered owners contribute eleven mapped records
and six exclusions. Four locality features are added; all prior mapped owners
remain represented. The world layer retains 236 individual occurrence intervals
and 67 gaps between supports. Each regional scope has eight locality features,
twelve mapped records and eleven occurrence intervals. Display hulls never
fill gaps or replace sample-owned chronology.

The source-chronology context is a separate population: 1,492 source owners,
335 displayable nodes and 1,157 refusals. The equal counts of 335 mapped
normalized records and 335 chronology nodes do not imply equal memberships.
World point-layer record uses total 1,733: 1,231 human metadata records, 167
animal localities and 335 source-chronology uses. Human metadata, locality
features, source chronology and independent biological individuals remain
different units. The Capra normalization bundle has 79 records; grouping all
bundles by native row taxonomy instead yields 80 Capra and 199 Ovis, retaining
the existing Obishir goat/sheep mismatch without taxonomic reassignment.

At source `1b338ee91bba794c7d0980f33bff6d26313a749f`, the unchanged saved-atlas
consumer passed in 4.83 seconds, RSS 165,298,176 B. Independent source/child-packet
readback passed in 2.69 seconds, RSS 109,330,432 B; all 37 native products and the
complete mapped/excluded partition reconcile. The three-map assembly passed in
333.12 seconds, RSS 5,366,333,440 B, with 126,615,904 generated bytes, within the
original 600-second/8-GiB/192-MiB envelope. Independent decoded preservation and
search references passed in 35.10 seconds, RSS 708,460,544 B. All unrelated
points, polygons, details, signals, edges, sequences and scientific values remain
exact. All 7,238 frozen source/input files and 478 generated outputs, HEAD and
index remain unchanged through the complete final readback.

The current world and Europe index factories match fresh independent semantic
references. Nordic's qualified factory result is reused after exact equality
of all four consumed code files, HTML bootstrap, packaged controller, physical
index wires and all six semantic quantities, including 263,708 documents and
35,103,623 posting memberships. Its original execution remains at `a18530b5`;
it is not relabelled as an execution of the new source. The actual served
Chromium renderer passes 27 source-backed/control cases in 2.69 process seconds,
with sampled process-tree peak RSS 1,292,124,160 B. Cases include all four Qinghai
contextual nodes, one preselected recovered horse owner, disjoint intervals,
missing chronology, explicit refusal, duplicate ownership and canonical zero.
No query-latency, ecological or field qualification follows from this check.

Two independent-observer failures are preserved: integer versus float index-wire
expectations and an obsolete prior-map reference. Corrections retain exact
canonical comparison and bind the already qualified retained map; the map
producer was not rerun. A separate saved-provenance comparison at committed
`2b0c0dbeb258bedd9ec2438f94e4b7ea5f3b0ffc` keeps 1,492 animal rows and 2,069 SEAD
context rows separate. Its first collector exposed 290 false legacy display-hull
warnings. The narrow report guard now accepts only validated owned child
intervals; missing, duplicate, unowned and hull-only support still fails.
Seventeen targeted tests, lint, formatting and strict typing pass; the actual
comparison passes in 2.48 seconds, RSS 291,389,440 B, without source or map replay.
All failed outputs and logs remain under `artifacts/root/animal-source-consumers/`.

Qualified native atlas/map/sidecar outputs and the two-family summary are now
installed. Only prior manifest-owned chunks are retired; unrelated source files
and old execution receipts are preserved. Existing reading routes retain their
native authored bodies and bind the current public result bytes. The separate entity-capability synthesis now independently reconciles
these installed products at source `10bf26d61`: all thirteen raw inputs and
producer source remain stable, with 1,481 = 335 mapped + 1,146 excluded in
167 features (0.100 seconds, native RSS 43,532,288 B). The 74 visible scientific accounts and 285
reading routes validate. Full research verification remains blocked at an
unchanged earlier Hellman paper-source correspondence; the broad pollen
inventory is also blocked at earlier ownership-metadata evidence, with the new
world HTML requiring its own live inventory reconciliation. These full-tree
gates are not claimed by this native map qualification. No dates, model, calibration, genotype analysis, source
acquisition, independent animals, permission or qualified human decision is
created by this publication followthrough.

## Baltic sheep source population

The primary article for PRJEB59481 (DOI [10.1093/gbe/evae114](https://doi.org/10.1093/gbe/evae114)) explicitly assigns five new ancient individuals to this project. Its five Table 1 labels join five distinct official ENA BioSamples; comparison genomes reused by the paper are outside that project-owned population. The governed project master now records five expected and five recovered individuals, with zero unresolved count. This is identity-recovery accounting: all five sample rows, chronology/site/locality fields and five material-evidence conflicts remain unchanged. It establishes neither analytical admission nor a resolved material or chronology decision.

At committed consumer source `92b5042fc3dd327c7ea42445044610a9bb905b9c`, the one-project comparison passed in 0.805 seconds with 73,940,992 bytes peak RSS, within 60 seconds and 512 MiB. Exactly five header fields differ and all 18 guarded inputs were unchanged during execution. The comparison and proposed header are retained under `artifacts/adna/baltic-sheep-source-count/consumer-check/`. The earlier literal-source observer's incorrect label-order assumption and its corrected source check remain recorded separately. No all-project materializer ran; intake-dossier, yield and global completeness views were not regenerated.

## Palm143 sample row and sequencing treatments

The original supplement and methods in [Mohandesan et al., DOI
10.1111/1755-0998.12551](https://doi.org/10.1111/1755-0998.12551), retained with
the [primary PMC article](https://pmc.ncbi.nlm.nih.gov/articles/PMC5324683/),
now distinguish the author sample row from its technical treatments. Table S1,
first Word table, physical row 12, contains one `Palm143` sample/find row:
`Pa604/138`, excavation year `2002`, `Syria Palmyra`, and contextual age
`100 BCE- 300 CE`. This is one author row, without establishing one independent
biological individual or a new selected chronology. Its extraction/library
fields are `RH / +`, `DSL / +` and `MB`; the caption defines RH as the Rohland
extraction method and MB as MYbaits enrichment.

The retained official accession bridge distinguishes two sequencing treatments:

| BioSample | Experiment / run | Source title and alias |
| --- | --- | --- |
| `SAMN04631877` | `SRX1711548` / `SRR3400280` | `Palm143_DSL_Capture_se`; alias `Palm143` |
| `SAMN04631967` | `SRX1711558` / `SRR3400290` | `Palm143_DSL_SG_se`; alias `Palm143_II` |

Original Table S3 places `Palm143` in its MYbaits single-end section at physical
row 12 and its single-end shotgun section at row 105. Table S5 row 32 repeats
the shotgun context. These are method/result representations of the same author
label, without proving independent specimens. The retained SRA listing reports
324,015 spots for `SRX1711558`, matching the shotgun row's 324,015 raw reads;
the capture listing rounds its count to 1.9 million, so it supplies no second
exact count comparison. No sequence or genotype inference follows.

Table S1's `Whole genome shotgun sequencing (WGSS)` cell for `Palm143` is
physically present but empty. A direct XML check found no symbol or drawing
concealing text. Preserve this blank alongside the Table S3 shotgun entry;
neither is silently corrected from the other. The article's **Ancient DNA
extraction** methods explicitly describe two independent DNA extractions per
sample. Extraction independence is different from specimen independence, and
the reviewed originals do not assign these two accessions to particular
extracts or physical bones. Both identity refusals remain: do not automatically
collapse or independently count the BioSamples, select new dates or coordinates,
or change their map/admission posture.

The shared original source is `adna/pmc5324683/supplementary-files.zip`,
2,654,016 bytes, SHA-256
`53a13186de7bdee427adce5d88d06ad14614c84719e6790dc7d86fd205e4fc1f`.
Its `MEN-17-300-s001.docx` member was streamed in place, without materializing
the 170,976,839-byte file; its SHA-256 is
`28f4c7524b035e550b8e135176b7571aa67686eec9bc7a4db63a554d0534c5b9`.
Only `word/document.xml` was parsed; both streamed members completed their ZIP
CRC checks. Original bytes remained unchanged. The retained primary HTML names
CC BY 4.0 for the article; this factual context does not infer a blanket
attachment redistribution grant. No original attachment or image is copied
into this account.

The source read terminated with exit zero in 0.42 s process wall time and
75,464,704 bytes peak RSS. A separate cell-layout check terminated with exit
zero in 0.29 s and 81,756,160 bytes peak RSS. Both stayed within the declared
120 s / 512 MiB / 4 MiB text bounds. Scoped methods/table text, literal cell
states, source identities and actual tool/resource facts remain under
`artifacts/adna/palm143-source/`. These checks establish source context;
the accession-to-extraction-to-bone crosswalk remains the precise missing fact.


## Obishir stratigraphic caution and locality coverage

A source warning must survive normalization and aggregation. Obishir V's retained
supplementary PDF, DOI `10.1038/s41562-021-01083-y`, page 11 Table 2, shades the
AA-114607 tooth date as inconsistent with stratigraphy. It reports context
`Obishir R10, Layer 2 Depth 4 (20.4)`, `4260* ±36` radiocarbon BP and
`3003–2701 cal BCE`, two sigma. The retained ENA record independently binds
`SAMEA8022724` to `OB20-04`, *Ovis aries*. The source warning was already in the
provenance excerpt but absent from the conflict/review fields used downstream.

The correction at `b20bce4a5` exposes that exact warning for its one specimen.
It preserves the published chronology, normalized interval 4650–4952 BP,
midpoint 4801, direct-date evidence class and source precision. It performs no
calibration, age substitution or species reassignment. The other four Obishir
owners remain unchanged; OB20-01 and OB21-06 remain undated. Twelve focused
controls, configured lint/format/strict types and independent PDF/ENA/code
review pass. The initial test-only typing failure remains retained.

The maintained chronology materializer then ran at committed `e9aff4a34`, with
only its output writers routed to
`artifacts/adna/obishir-chronology/materialization/`. It read canonical inputs
directly, with no input or numerical mocks. Process 11.02 s, RSS 262,864,896 bytes
and 37,254,885 generated bytes meet the prospective 180 s / 1.5 GiB / 96 MiB
bounds. All 260 products close: 240 are identical and 20 differ. The independent
comparison verifies all 1,475 owners and unchanged dates/classes/precision.
Eighteen paths carry the Obishir caution and related summaries. Two unrelated
horse-project provenance exports, and their corresponding global added keys,
were left in their previous installed epoch; the global Obishir update replaces
only its exact owner packet. No original capture or paper bytes changed.

The attention ledger grows from 928 to 929; the conflict ledger from zero to one.
The existing publication owner gate now blocks the nonempty conflict note.
This is a check of that owner's existing predicate, not a new whole-publication
qualification. The specimen has no coordinates, remains explicitly map-excluded,
and has no admitted source-chronology point; no atlas rebuild is warranted.
Numeric interval representation does not authenticate its stratigraphic context.

The successful independent comparison took 1.69 s, RSS 151,863,296 bytes, under
60 s / 512 MiB / 4 MiB. All 4,541 tracked Python files, 1,234 source-bank files,
HEAD and index remained stable through producer and observer. Its first attempt
stopped on an overly strict ordinary Markdown table-header check; the retained
successful readback permits only the two exact standard header/separator lines.
No product or scientific criterion changed. The independent result is
`artifacts/verification/obishir-chronology/independent-check.json`, 8,621 bytes,
SHA256 `8c0a74f0676588bf11e51e773c5a3df5585a112d23ae823dd37cfc0f8615f8ae`.
The existing 1,475-row public reader changes only this owner's conflict/review
notes; counts and authored Markdown remain exact. Its initial full-page versus
footer comparison failure and corrected body-only check are both retained.
Only the two genuinely dependent reader qualifications were refreshed.

A separate consumer correction at `d17e40e06` distinguishes a locality's coverage
hull from the dates of its samples. The project-locality constructor changes only
three aggregate labels to `locality_sample_coverage`,
`locality_sample_coverage_hull` and `display_coverage_only`. It preserves the
original aggregate text, endpoints, midpoint, missing values and refusal data.
Each sample retains its own date, evidence class, precision, provenance and
caution. A span covering samples does not supply observations throughout its
interior. Seven controls exercise disjoint intervals, missing/censored support,
source cautions, exact JSON/CSV ownership and the existing pig/aurochs consumers;
configured lint, formatting and strict types pass.

The actual sheep consumer at committed
`7053f6edcfb623cd1094fb6a8615d3376fa488f0` calls
`build_species_normalization_bundle("Ovis aries")` and the maintained sample and
locality JSON/CSV exporters. It retains 200 normalized samples, three original
identity-recovery refusals, nine localities and 200 locality memberships. Every
sample field is unchanged except OB20-04's conflict note. All nine locality
identities, order, membership, coordinates and numeric bounds remain exact;
only their three hull labels change. The locality JSON advances to its existing
v2 schema and supplies 200 separately owned chronology supports. The CSV adds
its four existing v2 support columns. These are temporal ownership records,
not 200 newly dated, independently validated or analytically admitted specimens.
Of the 200 source samples, 174 have numeric interval endpoints; missing or
unusable chronology remains explicit in the other 26.

The producer took 3.10 s, RSS 84,983,808 bytes, with 2,661,980 bytes before its
compact result, within the prospective 120 s / 1 GiB / 24 MiB envelope. The
independent literal checker took 1.67 s, RSS 30,556,160 bytes, within 60 s /
512 MiB / 4 MiB. It joins every support to its exact sample and checks all old
fields, three refusals, both CSV schemas and all four product identities.
All 4,542 Python files, 1,677 source inputs, HEAD and index remain stable.
Both actual runs pass on their first attempt, with no model, map or source
acquisition. Products remain in
`artifacts/adna/obishir-chronology/ovis-normalization/`; the 3,799-byte independent
result is `artifacts/verification/ovis-chronology-support/independent-check.json`,
SHA256 `a8200210cfa34a854b082721f902f2bf3207207d31b00773efa99adb822fed13`.
Original source conflicts, analytical rights, biological interpretation and
qualified chronology decisions remain separate acceptance questions.


## Goat locality coverage and source-owned atlas admission

The [locality-support protocol](adna-locality-support/protocol.json) binds a
single-species followthrough for the already qualified goat source. Its v2
exports already retained 78 specimens and 78 separately owned chronology
packets, but their 23 locality hulls still carried specimen-level dating
labels. The maintained `build_species_normalization_bundle("Capra hircus")`
and three native export helpers now supply the verified correction.

Only `dating_basis`, `evidence_class` and `precision_posture` change on each
aggregate, to `locality_sample_coverage`, `locality_sample_coverage_hull` and
`display_coverage_only`. Every specimen, ordered membership, coordinate,
original date text, endpoint, midpoint, uncertainty field, source/provenance
packet and all eight refusals remain exact. This is **69 label changes in
each of JSON, CSV and bundle**, representing the same 23 localities rather
than additional observations. Only those three generated files are installed;
the other 1,678 animal-data files remain byte-identical.

The actual producer passed at
`bba372a6f1745b89d7afae20041f54dfa145491c` in 3.23 s, with 96,960,512 B peak
RSS and 2,194,072 B final products, within 60 s / 1 GiB / 16 MiB. Its guards
bind all 4,584 tracked Python files, HEAD, index, protocol, 1,681 animal-data
inputs, two repository descriptors and 259 actual opened resources. The
reference-stash lookup is absent and separately recorded. All 219 directory
lookup attempts remain in their original authenticated readset.

Two observer errors remain retained. First, it treated Python's missing
optional `python311.zip` import lookup as a successfully opened directory.
Second, it expected Python's `False` spelling where the maintained CSV
formatter requires `false`. The successful same-epoch readback permits only
that exact absent runtime probe and corrects only the one CSV boolean
expectation. It preserves the original products, all other checks and both
failed attempts; no normalization retry or numerical tolerance change occurred.
Both limited runtime adapters and their own hashes are recorded in the result.
Successful observation took 2.63 s, with 38,404,096 B peak RSS and 2,594 B
output, within 60 s / 512 MiB / 8 MiB. Complete products remain in
`artifacts/root/adna-locality-support/capra/`; independent facts are
`artifacts/verification/adna-locality-support-capra/verification.json`
(SHA-256 `6378ea8b8127395abf55d706c9e2b1b2a856d000c6aa0e6881c1eb8e38906e92`).
The data correction is committed at `ab43e5188`; durable observer corrections
and 67 integrated controls pass at `2f4f3b83c`.

The corresponding atlas consumer now resolves complete unique support owners
against exact admitted original sample packets. A persuasive hull alone
cannot admit a locality. Specimen chronology policy remains unchanged; public
locality coverage receives distinct display labels. Python and JavaScript
retain explicit feature refusals and use complete source-owned child intervals
before a merely contextual hull posture. Disjoint dates leave their intervening
gap empty. These changes pass 135 combined controlled checks and static checks;
the actual saved-source taxon/scope regression also passes with all 3,124
consumed core-code and animal-data files stable.

The complete saved-source locality partition, three assembled map surfaces,
independent index readbacks and served temporal checks now pass at
`a18530b54738b71dfef4d69becaf56ae7ecc4827`, as detailed in the
[captured population account](#captured-comparator-and-map-populations). Their receipts
bind the newly assembled products; earlier map receipts retain their historical
source and build identities. No source date, chronology-node census, biological
identity, field permission or independent scientific decision was newly selected.

## Labeled horse source-date fields

The maintained sample chronology provenance consumer additionally exposes
`source_chronology_fields` for the PRJEB31613 horse rows. This is source context,
separate from the selected chronology. It retains worksheet column D and R–X,
the original four header rows at those columns, physical row and cell references,
sample and registration labels, and the current workbook byte identity. Every
native horse row must match exactly one existing sample owner and physical row.
Other source species remain explicitly counted outside that population.

The literal header coordinates preserve `14C age(BP)` at R3 and `(from 2017)`
at R4, alongside the IntCal13 and unmodelled BC/AD labels at their own source
coordinates. These labels do not establish a shared radiocarbon epoch or a selected age.
The separate alternative accounting below evaluates the signed-calendar
coordinates using the source-defined 2017 reference; it does not convert R/S. Formula text and its stored cached value remain
separate; the reader does not evaluate formulas. Numeric zero, a literal
placeholder, a physically present blank cell and an absent cell remain distinct.
Per-column cell-state and formula counts cover the complete linked population.
Missing optional source bytes produce an explicit refusal with unknown counts;
inconsistent source ownership or representations are refused.

The existing workbook metadata describes recovery from a DOI-keyed local
supplement stash and supplies no historical source digest. The new current-byte
identity cannot authenticate that acquisition history or establish reuse rights.
This evidence does not revise the selected ages, chronology classifications,
coordinates, sample membership, maps or scientific admission.

### Observed source-field population

The actual public provenance consumer ran at committed source
`a1f04506dd1a26ea63cda0f2c3526814629fc995`. Session **17022** terminated
with exit zero in **2.356145625 s**, with peak resident memory **189,497,344
bytes**. It returned 1,475 provenance packets: all 245 PRJEB31613 owners have
the additional source context, and the other 1,230 have no added field. Every
previous field in all 1,475 packets equals the existing governed provenance
snapshot after removing only `source_chronology_fields`.

The consumed workbook is the retained
[`1-s2.0-S0092867419303848-mmc1.xlsx`](../../data/adna/governance/source_library/papers/10.1016-j.cell.2019.03.049/supplementary/1-s2.0-S0092867419303848-mmc1.xlsx),
81,103 bytes, SHA-256
`e37e1720c160cc0d7eaa4037ece22c1d9f8812f0cb31635647f26ca93137dd29`.
Its worksheet contains 280 physical rows after the four header rows: 245
horse owners, 27 mule, three ass, three hemione and two rows without a sample
label. These are worksheet rows, not 280 independent biological specimens.
The 245 horse owner IDs, labels and physical row locators reconcile one to one.

| Source field population | Observed result |
| --- | --- |
| D and R–X cells linked to horse owners | 1,960 cells, including zero absent cells |
| D cells | 245 populated: 147 numeric XML values and 98 shared strings |
| D shared-string placeholders | Eight literal `-` values; selected date provenance remains empty/unresolved |
| Each R–X column | 54 populated and 191 physically present blank cells |
| R–X row patterns | 54 complete seven-value rows and 191 complete seven-blank rows |
| Source formula evidence | One D formula with its stored cache; no R–X formulas |
| Repeated header and identity records in the packets | 7,840 header records from 32 source header cells; 735 identity records |

For example, `D72` retains the formula `4625+67` and stored value `4692`
without evaluating the formula or adopting its epoch for other rows. At row
282, D contains `1143` while X contains `-2895.5`; neither value is selected
to repair the other. The Uppsala row retains its source age-range text while
R–X remain blank. Field disagreement and missingness survive this preparation.
The 54 rows with additional date values now have the separate arithmetic
accounting below; their presence does not turn the 191 blank rows into dated
observations.

The recorded native command used `/usr/bin/time -l .venv/bin/python -B -c`
and the maintained public call:

```python
from pathlib import Path
from bijux_pollenomics.adna.projects.evidence.chronology import (
    build_sample_chronology_provenance_rows,
)

rows = build_sample_chronology_provenance_rows(Path("data"))
```

The historical inline command and terminal status were recorded in
`artifacts/animal-source-chronology/execution.json`. The existing public API
is the producer; no additional launcher is required. Its compact private
`native-source-fields/provenance.json` is **6,539,545 bytes**, below the
predeclared 16,000,000-byte limit. The adjacent `summary.json` is below its
100,000-byte limit, and the process remained within the 180-second bound.
These run products are outside Git. Their original packet, summary and execution
objects remain authenticated in the retained scientific archive under the recorded
logical paths. Those paths describe the historical run layout; they are not
current checkout files or public downloads. The retained workbook and maintained
producer/observer source are directly inspectable. An archived run packet is
not interchangeable with the current governed provenance snapshot, which does
not contain these optional source-field siblings.

An independent reader traversed the original ZIP/XML directly and compared
every linked date, header and identity record, source type/style, raw and
resolved value, formula/cache, blank/missing state, physical owner and summary
count. It also checked every old provenance field. Its committed-source
session **99057** passed one test in **2.45 s** (2.84 s process wall time,
peak resident memory 172,408,832 bytes). Its recorded command was:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /usr/bin/time -l .venv/bin/python -B -m pytest -c configs/pytest.ini \
  packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_source_field_result.py \
  --basetemp=artifacts/physical-core/horse-source-fields/committed-public-observer -q
```

Before commit, 27 focused checks and two subtests passed, together with
configured Ruff formatting/lint and strict types for the six changed Python
paths; the independent observer also passed strict types. Earlier working-tree
checks exposed eight owners with empty selected-date provenance, so the added
context now uses their unchanged master identity lineage. The existing
220-line adapter guard required a separate horse source-field package; the
guard was preserved. The independent test's initial blank-registration
fallback was corrected in the observer. An initial test-style lint finding
was also corrected. Those unsuccessful checks remain distinct from the
successful committed-source runs; their local logs were recorded separately.

## Source alternatives and selected-field discrepancies

The unmet question after retaining literal cells was whether the alternative
calendar fields can be reconciled on a source-defined reference, rather than
waiting for an unspecified chronology review. The primary article's
[Experimental Model and Subject Details](https://pmc.ncbi.nlm.nih.gov/articles/PMC6547883/)
defines specimen-name ages as years ago from **2017**, with mixed direct
radiocarbon and archaeological dating. Its radiocarbon methods identify
OxCalOnline and IntCal13; Table S1 supplies the calibrated alternatives.
This supports the following explicitly scoped arithmetic without a new source
request or a new calibration.

The public provenance consumer now adds a separate
`source_chronology_alternatives` sibling for the 245 horse owners. The existing
literal packet, including `date_conversion_performed=false`, remains unchanged.
The new sibling uses T/U as the source's signed unmodelled BC/AD coordinates,
V as source interval coverage, W as the supplied average, and X as the supplied
signed offset. It checks **W − (T + U)/2** and **X − (W − 2017)** independently.
It also derives the affine elapsed coordinate **[2017 − U, 2017 − T]**, with
midpoint **2017 − W**, keeping the sign of source X distinct. These are
coordinates of the source's signed numbers: the source does not define a civil
calendar year-zero convention, so they are not elapsed physical durations across
year zero or newly admitted calibrated-BP intervals. W equals the endpoint
midpoint on all 54 rows; no posterior-mean interpretation is inferred. V supplies neither a Gaussian sigma nor an uncertainty
law for propagation. R/S remain uninterpreted; their missingness cannot refuse
otherwise valid T–X arithmetic. No formula is evaluated.

At committed source **`d9a4ea9a3653cd6c07a0f924e1259b5ccac8eede`**, the actual
1,475-row public consumer returned **245** alternative packets and no new
alternative field on the other **1,230** rows. All **54** populated alternatives
have zero midpoint and signed-offset residuals. All **191** rows with seven
physically present blank R–X cells remain explicitly refused. No alternative
is filled from D, the sample-name age, R/S or another specimen.

For the 54 populated alternatives, comparing unambiguous numeric D literals
with the derived elapsed-coordinate midpoint gives:

| D comparison | Owners |
| --- | ---: |
| Equal numeric coordinate | 18 |
| D minus derived midpoint = −0.5 | 31 |
| D minus derived midpoint = +0.5 | 2 |
| D minus derived midpoint = +2.5 | 1 |
| D minus derived midpoint = −1,752.5 | 1 |
| Non-numeric range, not compared | 1 |

The +2.5 case is `CGG_1_020484` at physical row 119: D is `4058`, while the
alternative midpoint is `4055.5`. The −1,752.5 case is `CGG_1_018577` at row
282: D is `1143`, while the alternative midpoint is `2895.5`. The range
`3039-3130` for `CGG_1_018080` at row 233 remains text and is not collapsed to
a date. These are source-coordinate disagreements, not a verdict about which
date is correct. Half-year differences are retained without assigning a
rounding rule. Neither agreement nor disagreement establishes D's dating
basis, scale, precision or selection authority.

The same paper preserves corresponding distinctions. Its Experimental Model
and Subject Details → Spain paragraph calls the specimen
`ElAcequion_Spain38_4055`, while Method Details → DNA extraction and genome
sequencing calls it `ElAcequion_Spain38_4058`. Results → Influence of Persian
Lines Post C7th–C9th describes `Zhanaturmus_Issyk1_1143` as a ninth-century
Kazakhstan horse, which is distinct from that row's T–X alternative coordinate.
These statements are from the same publication and retain their shared source
dependence. They were checked in the retained
[primary article capture](../../data/adna/governance/source_library/papers/10.1016-j.cell.2019.03.049/article.html.gz)
for table rows 119 and 282. They make the discrepancies useful curation
evidence without resolving which field should supply a selected date. We
retain all of them without repairing the table or relabeling a specimen.

All **1,475** earlier packets equal the retained prior native result after
removing only the added alternative sibling, including the entire literal
source context. All **1,475** selected records also equal the governed project
snapshots after removing the two optional siblings. No selected age, sample
membership, coordinate, map, admission or rights decision changes.

The actual direct `/usr/bin/time -l .venv/bin/python -B -` command called
`build_sample_chronology_provenance_rows(Path("data"))`, performed those two
population comparisons and serialized a JSON list. Owned session **80537**
terminated with exit zero in **3.87 s**, peak RSS **205,062,144 bytes**. The
6,809,994-byte private packet artifact and 7,432-byte summary were recorded at
`artifacts/animal-source-chronology/source-alternatives/{provenance,summary}.json`.
They fit the predeclared 180-second, 512-MiB resident-memory, 16,000,000-byte
packet and 100,000-byte summary bounds. The exact inline command and terminal
facts were recorded in the adjacent `execution.json`, `stdout.txt` and `stderr.txt`.
The earlier session **39005** exited one in 3.68 s because the inline comparison
expected the previous artifact to be a list rather than its actual `rows`
wrapper. Only that observer shape assumption was corrected for the same-source
retry; no scientific source, calculation, population or tolerance changed.
Its failed command and resources were recorded in `failed-execution.json`. The
original packet, summary, successful execution and failed-execution objects are
authenticated in the retained archive; no restoration or new execution is claimed.

An independent original-ZIP/XML observer used DOM traversal and exact rational
arithmetic, rather than the producer's cell reader and Decimal calculations.
At observer commit **`547d24718cca48d8deaa2e00b0441d3b2418139f`**, owned
session **75988** passed **three tests in 2.91 s**, with **3.41 s** process
wall time and **197,050,368 bytes** peak RSS, without skips. Two checks compare
the saved result with all 245 native alternatives and all 1,475 prior packets;
the existing literal observer separately reopens the original workbook and
recomputes the public API, checking all 1,960 date cells and all selected
snapshot fields. Configured Ruff and strict types passed for the observer.
Its recorded command was:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /usr/bin/time -l .venv/bin/python -B -m pytest -c configs/pytest.ini \
  packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_chronology_alternative_result.py \
  packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_source_field_result.py \
  --basetemp=artifacts/animal-source-chronology/alternatives-independent-observer/pytest \
  --timeout=180 -q
```

The observer's stdout/stderr were recorded in that owning artifact directory.
These are historical commands and test results, not a fresh replay. Saved-result
checks require the matching historical packets and source population; their
current missing-artifact skip cannot establish a new successful observation.

Before commit, **34** focused alternative, literal-field and adapter checks
passed, with configured Ruff lint/format and strict types for all three changed
Python paths. The initial formatting check and unavailable optional HTML parser
were corrected using the configured formatter and standard-library HTMLParser;
no dependency was installed. This unit adds source-specific arithmetic and
explicit conflicts to the maintained consumer, beyond the earlier literal scan.

## Goat comparator identities

The retained PRJEB90141 run export contains **784 technical runs under six
study accessions** and no direct parent accession in its `study_accession`
column. A separately captured [current native project record](https://www.ebi.ac.uk/ena/browser/api/xml/PRJEB90141)
identifies PRJEB90141 / ERP173153 as their umbrella: all six study IDs are its
listed children. Calling those studies unrelated to the project would be
incorrect. All 784 rows reconcile to the six children, with 784 distinct run and
experiment accessions and 721 distinct sample accessions. These are archive
record counts, not a complete biological or genotype population. None of the
five literal benchmark accessions occurs anywhere in that retained export.
The parser's direct-study diagnostic is a literal column comparison, not a
project-hierarchy traversal; it does not establish archive absence.

The [primary paper's Methods and Data Availability](https://pmc.ncbi.nlm.nih.gov/articles/PMC12598287/)
assign PRJEB90141 to the modern VarGoats reference genotypes and ancient imputed
unfiltered genotypes separately to DOI10.17605/osf.io/av4f9. Its starting 1372
reference animals and 1155 after filtering describe different analysis populations.
Neither supplies the deposited project's membership or expected count. The
publication's embargo statement and the current PROJECT metadata's
`ENA-FIRST-PUBLIC=2026-02-17` / `ENA-LAST-UPDATE=2026-02-19` are separate facts;
those attributes do not prove genotype availability or sample release.

The original workbook's Table S3 has 36 named reused ancient analysis units
and 39 distinct accession alternatives, including three composite labels. The
four Table S2 downsampling benchmarks are a subset of those analysis units.
Table S1 instead contains 1155 filtered reference-panel names, and Table S4 has
ten sheep outgroups: seven *Ovis aries* and three *Ovis orientalis*. Repeated
Table S15 analysis blocks do not add another animal. These source populations
must remain separate. Table S3 has no scientific-taxon column; the project-level
Capra hircus annotation cannot be assigned to every record. The retained run
export includes wild Capra taxa and Rupicapra rupicapra.

The full article was received as a separate current response on 27 October 2026
(290306B, SHA-256 `856b785d01d465c10272d6ece56f7b582d270e5b55733d17a3a37d4a47095cf0`),
and the native PROJECT XML as 3530 B
(SHA-256 `88f11ea6fb90dbcc3927452ea02894269941c675355af0027c52c05a391e0e52`).
An independent literal XML/TSV reconciliation agrees in 0.09 s with 23,592,960 B peak
RSS and unchanged bytes. Current child-set agreement does not authenticate
historical request routing, pagination or the undated retained run capture.
That October check did not download native SAMPLE members or genotype datasets,
and did not rerun genotype analysis. The expected PRJEB90141 population remains unknown.

The original accession cells are `SAMEA4453841; SAMEA4453842` for Direkli1-2,
`SAMEA4588077` for Blagotin3, `SAMEA4591761` for Acem2 and `SAMEA4591758` for
Semnan3. Both Direkli records must remain visible; the native study assertion
below does not choose a canonical accession or physical catalogue identifier.
The four stable source-row keys and candidate
accession traces remain inspectable; the identities remain ambiguous
supplementary sample labels. Their source dates, coordinates and locality text are preserved. The configured
species is not proof of the source taxon, and the Direkli ancestry description
remains Turkish Bezoar. An expected project sample count is still unknown.

Five official ENA SAMPLE responses received on 8 November 2026 now supply native
record assertions for these four author rows. The [qualified source context](../../data/adna/governance/source_library/projects/PRJEB90141/native_sample_context.json)
retains every title, alias, taxon assertion and locality description with its
original accession and current response identity.

| Author row | Native SAMPLE records / titles | Native taxon assertion | Literal comparison with configured `Capra hircus` | Captured technical run/experiment pairs in PRJEB26011 |
| --- | --- | --- | --- | --- |
| Direkli1-2 | SAMEA4453841 / Direkli1; SAMEA4453842 / Direkli2 | Both 9923 / Capra aegagrus | Different name | 12 for Direkli1; 38 for Direkli2 |
| Blagotin3 | SAMEA4588077 / Blagotin3 | 9925 / Capra hircus | Same name | 35 |
| Acem2 | SAMEA4591761 / Acem2 | 9925 / Capra hircus | Same name | 20 |
| Semnan3 | SAMEA4591758 / Semnan3 | 9925 / Capra hircus | Same name | 38 |

These are archive taxon assertions and computational name comparisons, without
biological or taxonomic validation. Both Direkli records remain separate in the
lineage; neither the combined row nor its old scalar accession selects one
specimen or establishes two independent animals. Native “Acem Hoyok” / Central
Anatolia remains distinct from the table's `Acemhöyük` / Aksaray Plain, and native
“Sang-e Chakmaq” / Iran from `Sang-e Chakhmaq` / Semnan. No spelling correction,
selected coordinate, chronology or reassignment of the PRJEB90141 paper-analysis
owner follows. All four canonical identities remain ambiguous and final identities
remain zero.

### Reported sample references

The retained [Daly et al. 2018 accepted manuscript](https://www.repository.cam.ac.uk/handle/1810/286144)
reports five sample-reference strings in its Methods. These page numbers refer
to that retained PDF, not the publisher's pagination.

| Paper label | Reported sample reference | Retained PDF page |
| --- | --- | --- |
| Direkli1 | `DM2546` | 25 |
| Direkli2 | `DM3110` | 25 |
| Blagotin3 | `Zemunica 6, BLJhIII` | 24 |
| Acem2 | `AC14486` | 30 |
| Semnan3 | `MM TSC5` | 28 |

The five paper labels correspond to the retained native TITLE/alias assertions;
none of those SAMPLE XML records carries the reported original reference.
This is document-label correspondence, not an accession-to-physical-specimen,
extraction or library crosswalk. Both Direkli references remain visible in the
combined author row. Table S1's **Site (Site Identifier)** denotes site/Figure 1
numbering, not specimen identifiers. Blagotin3's literal `Zemunica 6, BLJhIII`
wording remains unresolved alongside Table S1 and the native description's
`Blagotin-Poljna`; it does not select another locality or a material/extraction
role.

Cambridge item metadata declares **AM** and **all rights reserved**, and identifies
DOI10.1126/science.aas9411 as the version of record. The source context records
that attribution; publisher-version equivalence, use rights and raw-PDF
redistribution are not admitted. No native ID, taxonomy, selected date,
coordinate, project owner or refusal changes; all four identities remain
ambiguous and final identities remain zero.

### Native study associations

Five current ENA run-metadata captures yield **143 distinct technical
run/experiment pairs** for these five known accessions. Every returned row names
PRJEB26011. Each request was capped at 100 rows; none reached the cap. Complete
transported responses establish these observed associations, not a whole-study
census, historical export membership, independent animals or analytical-use rights.
They are distinct from the retained 784-run/six-study export above.

The [native PROJECT record](https://www.ebi.ac.uk/ena/browser/api/xml/PRJEB26011)
identifies PRJEB26011 / ERP107983 as *Ancient Goat Genomics* and links PubMed
29976826. It explicitly reports Direkli1 and Direkli2 as samples from the same
individual and cautions that a PCR reaction can span multiple runs. The
[source context](../../data/adna/governance/source_library/projects/PRJEB90141/native_sample_context.json)
retains that attributed assertion once for the combined author row, while keeping
both native SAMPLE records separate. No genotype pooling, canonical specimen
selection, new taxonomic validation or biological admission has been performed.
The physical collection/extraction crosswalk and authenticated historical export
population remain separate source questions.

At source `dd390046b`, the maintained one-project consumer and independent raw
XML/TSV/workbook observer qualified all fourteen existing products. Only three
master provenance fields per author row and their dependent metadata leaves
change; selected identities, dates, coordinates, taxonomy and refusals are exact.
At source `f11396a2e`, the species/global followthrough checks all twenty-four
logical products, with twenty-two metadata changes. It preserves the complete
79-sample/eight-refusal view, 1,493 source owners, 335/13/13 display nodes and all
430 runtime files. Their original process and resource bounds remain in the
[accepted qualification](https://github.com/bijux/bijux-pollenomics/blob/bc496de3ab10910386995c0486c5509888338546/reports/science/animal-sample-chronology.md#scientific-verification-and-limits). The provenance and chronology review tables are separately regenerated at `05436eae56` from the captured JSON; both 1,493-row tables retain all source values in their seven and nine columns after Markdown escaping. This formatting correction reruns no scientific consumer.

### Captured SAMPLE qualification

The five bounded requests returned HTTP 200 and 13,197 bytes in total. They are
current metadata observations, separate from the original paper/workbook and
undated retained run-export epochs. There was no date interpretation,
chronology selection or genotype retrieval. At source `f81468684`, the maintained
one-project APIs and core serializers produced all **14 JSON/CSV products** in
1.028891417 s with 75,825,152 B peak RSS and 261,356 B total retained output.
The external 60-second process limit passed; observed completed-process RSS and
output passed the 512 MiB and 8 MiB postchecks. These are observed bounds, not an
OS memory quota. Independent native-XML/workbook and closed-product comparisons
confirm exactly seven master metadata fields per row and their dependent
provenance strings change; every selected scientific field and refusal is
unchanged. Its two unsuccessful artifact invocations remain retained.
The import-order-only replay at `92a554446` reproduced all fourteen products
byte for byte; its receipt retains that source epoch.

The four author-row packets carrying five native SAMPLE assertions now reach
[saved species provenance](../../data/adna/species/capra_hircus/manifests/normalization_bundle.json),
global chronology reviews and three-scope input identities. The current saved
views retain **1,493 source owners and 1,482 normalized source records**; all
79 authoritative Capra sample objects and eight refusals remain exact. The summary's older
78-record/23-locality copy now mirrors the already-qualified 79/24 bundle,
including undated PGULL and the four existing Qinghai contextual-date caveats.
All four comparator identities remain ambiguous, with zero final identities;
no new admission follows.

The earlier propagation at source `31a70e4fe` produced 24 products (23 changed),
including the then-stale summary copy's catchup to the already-qualified 79/24
bundle. Its producer took 24.842 s, observed peak RSS 201,244,672 B and 12,052,121 B
output; the separate readback took 25.124 s, 102,137,856 B and 7,512 B. Both passed
the original 60 s process caps and completed-RSS/output limits (producer 1 GiB /
16 MiB; observer 512 MiB / 8 MiB). That captured result, the earlier map/browser
qualification and refused attempts retain their original source epochs.

This saved provenance view explicitly uses `include_source_field_context=False`
to retain its captured packet shape; the API's rich default is unchanged.
Existing chronology parsers ran unchanged on already-exposed original dates;
there was no new dating interpretation or selection from native SAMPLE
metadata. The 335 world/thirteen-per-region nodes and 430 runtime members are
unchanged; map geometry, indexes and browser qualifications retain their
original epochs, without a new map/browser or field result.

The earlier identity correction was committed at `6fdc2e972`. The actual master comparison
returned exit zero in 0.91 seconds with 81,084,416-byte peak RSS. An independent
literal TSV/original workbook read confirms all four rows, five accession
alternatives and six-study capture distribution. Exactly six identity/lineage
fields per row change, with final identities four to zero and ambiguity rows
zero to four. The first normalization comparison made an incorrect four-refusal
assumption and compared saved JSON lists directly with in-memory tuples; its
unsuccessful output is retained. The corrected independent diagnosis compares
canonical JSON: all **78** common normalized samples are exactly unchanged;
four samples and four dependent localities are refused. Twenty-three retained
localities additionally expose the already implemented sample-owned chronology
support alongside their coverage hull. Independent candidate review confirms
all 78 components match original individual chronology/provenance, with every
old locality field and order unchanged. No chronology is selected from a hull.

### Captured comparator and map populations

The qualified 48-file source/normalization candidate is installed. Its actual
qualification at `83bb2e81e` passed in 2.208774291 s with 160,055,296 B peak
RSS; all 1,963 consumed inputs remained stable. All **1,475 source rows** remain,
including the four ambiguous goat source keys and five accession alternatives.
At that qualification epoch their dates, coordinates, locality text and
source-taxon fields remained unchanged. The later source-provenance
followthrough is qualified above; that earlier map producer was not rerun. At that qualification epoch, the 23 common Capra localities retain every old field and its order; three
existing sample-chronology support additions are retained, without selecting a date
from the coverage hull.

The current source chronology partition is **319 admitted + 1,156 refused =
1,475**. The exclusive refusals are **11 identity**, **789 chronology** and
**356 coordinate** decisions. World displays 319 temporal nodes; Europe-plus
and Nordic each retain **13**. Nordic's temporal-node country counts are Denmark
seven, Finland two and Sweden four. These are distinct from the point-locality
population in the [entity account](animal-entity-capability/README.md): **1,464
normalized IDs = 324 mapped IDs in 163 features + 1,140 exclusions**. Its Nordic subset remains twelve
mapped IDs in eight features: Denmark five, Finland two and Sweden five.
Neither partition establishes biological independence or scientific admission.

The following atlas, map-preservation, packaged-index and served-browser checks
are historical results at their stated source epochs. Their original compact
observations are authenticated in the retained archive. The inline `artifacts/`
locations record their original run layout rather than public download links;
the linked governed outputs and maintained producers retain their separate roles.

The complete saved-source observer (`artifacts/verification/adna-locality-atlas-consumer/verification.json`)
verifies all normalized owners and all 37 native products against their source
packets. Two existing horse localities, Hyena's Lair and Yana in PRJEB44430,
now contribute six previously excluded source owners. No feature or mapped
owner was removed. This is source-owned locality visibility, not six new
specimens, dates or biological admissions. Hyena's Lair remains contextual with
no numeric occurrence interval; Yana exposes only its individually dated child's
30,517 BP point. Other undated children remain undated.

World's 163 locality points contain **225 child-support intervals across 126
temporally admitted points**, alongside **37 contextual points**. The independent
source comparison preserves **60 gaps** between disjoint supports: the locality
display hull cannot fill them. These interval and feature counts are not counts
of independent ecological events. Europe-plus and Nordic each retain eight
locality points, twelve source owners and eleven child-support intervals.
The source consumer took 4.61 s with 159,088,640 B peak RSS; its independent
observer checked 4,729 tracked package files, 1,681 animal-data files, 101 opened
resources and 194 directory discoveries without invoking a normalizer, model or
source chronology census.

The current three-scope map producer closed at the same source epoch in
326.10 s internally (327.24 s process wall time), with 4,992,991,232 B peak RSS
and 126,381,319 B of generated products, within 600 s / 8 GiB / 192 MiB. The
independent preservation result (`artifacts/verification/adna-locality-map-preservation/verification.json`)
verifies exact unrelated decoded points, polygons, details, signals, edges and
sequences, and exact source-owned animal layers. All **319 World source
chronology nodes** and the thirteen in each regional scope remain exact; their
sidecars retain their original snapshot identity byte for byte. This reuses
qualified source context rather than claiming a new current chronology census.
The preservation check took 34.17 s with 715,866,112 B peak RSS.

Actual packaged-JavaScript index readbacks pass for
World (`artifacts/verification/adna-locality-map-index/world.json`),
Europe-plus (`artifacts/verification/adna-locality-map-index/europe-plus.json`)
and Nordic (`artifacts/verification/adna-locality-map-index/nordic.json`).
World and Europe-plus use freshly reconstructed independent UTF-16 postings
references; Nordic uses complete document equality to its authenticated historical reference
before rechecking the current packaged factory. Nordic retains all 263,708
documents, 11,386 posting keys and 35,103,623 memberships. The four independent
preservation/index processes closed in 65.52 s combined, within their shared
180 s ceiling. The per-scope wire, chunk, request and document budgets remain
unchanged. These checks establish complete index semantics, without measuring
query latency.

The served Chromium observation (`artifacts/verification/adna-locality-served-temporal/observation.json`)
passes **22 cases: eighteen source-backed cases and four labelled synthetic
controls**. It executes the freshly served maintained temporal functions,
checks dated-child visibility and disjoint gaps, and leaves contextual horse
members without numeric dates. A source-backed SEAD display envelope with a
zero endpoint spans [0, 10,000] BP; it is not evidence of an exact source date
at zero. The exact [0, 0] BP point is a separate synthetic control, alongside
explicit global-refusal, duplicate-owner and negative-endpoint controls.
The browser check took 2.39 s internally (2.72 s process wall time), recorded
no runtime errors and restored the original UI time window. It qualifies those
served cases, not a general browser, filtering-latency, field or event claim.

The installed source/map products also pass the thirteen-input entity replay:
1,464 = 324 + 1,140, with the twelve-ID Nordic subset unchanged. Existing source
requests, source-country authority and biological/chronology reviews remain
pending. The following saved-population and map receipts describe earlier
qualified epochs; they are retained rather than substituted for these actuals.

The separate saved-population global chronology review ran at
`6e68f1a9d6d6b51ddcb487abdf3edd7d80b76623`, with the governed chronology and
provenance populations supplied together. All 1,475 owners reconcile; only the
four known rows' six identity/provenance fields change. The other **1,471 rows**,
every date and classification totals are unchanged. Eight focused
source-access/owner controls, configured Ruff and strict types pass. The actual
consumer exited zero in 0.67 s with 116,424,704 B peak RSS, within
60 s / 512 MiB / 8 MiB. Its 2,144,216-byte JSON is now
[installed](../../docs/report/animal_sample_chronology_review.json), SHA-256
`4cb3827cae92baddb2a37913ba4932272b313f2b3d3c19d76b793fbd0715b4ef`.
This saved-population comparison did not invoke an original-project builder;
the subsequent source/map execution below is a separate qualification.

The earlier complete World, Europe-plus and Nordic map producer passed at
`04f1c48579ad39775ac116cee6df1f7a858e74de` in **266.41935075 s**, with
**4,658,364,416 B** peak RSS. All **2,617 inputs**, HEAD and index remained
stable. The candidate under
`artifacts/root/goat-source-qualification/governed-model-map-candidate/`
produced **128,356,107 bytes**, within its declared 600 s / 8 GiB / 192 MiB
execution bounds. All three scopes passed their source, native chronology,
temporal projection, layer, CSS, glyph and playback checks. Nordic has **239
static assets / 75,446,344 wire bytes**, including **two index parts /
6,168,753 bytes**. The existing bootstrap, chunk, document, total-wire and
request limits remain unchanged.

The compact search transport retains all documents and deterministically
restores the original postings. An independent
actual packaged-JavaScript observation (`artifacts/verification/index-transport/full-index-observation.json`)
passed with **30.51 s process wall time** and **1,320,927,232 B** peak RSS, within the separately
declared 120 s / 2 GiB bound. All **275,094 entries** agree with the retained
original: **263,708 documents**, **11,386 posting keys**, **35,103,623
memberships** and **21,949,771 UTF-16 units**. Their complete framed semantic
SHA-256 is
`d45e9e74031c8e34d17f80ddb992a5366345d5a289006f5d1f0eed4b57380f17`.
This establishes full search-map correspondence and that observer's resource
result. It does not establish actual query execution, full-browser behavior or
the 50 ms filtering claim.

### Retained execution failures

The unsuccessful comparisons and map attempts remain under
`artifacts/root/goat-source-qualification/` and
`artifacts/adna/goat-imputation-source-qualification/normalization-diagnosis/`.
The initial normalization assumptions and tuple/list comparison failure are
separate from the corrected native comparisons. An earlier Nordic map attempt
exposed the fixed 4 MiB outer index-container limit. Partitioning that container
preserved the logical content, but a subsequent candidate still exceeded the
128 MiB total-wire limit: 186,450,628 bytes, including 117,173,037 index bytes
across 31 parts. No partial map from those attempts was installed.

The documents-only candidate then passed static-asset validation but stopped
at modeled-context validation after **179.36 s / 5,590,646,784 B** peak RSS.
That boundary compared dictionary insertion order after canonical JSON and
failed to admit the producer's explicitly projected `no_pollen_data` all-null
metric pairs. The maintained validator was corrected without changing source
values, source metric-key order or the null-data decision. The complete
qualified producer above supplies the later successful map result; the failed
attempt remains a failure.

Seven current source, published-chronology and sample-evidence regressions pass
in 38.94 s, with configured lint, formatting and strict types for the three
affected test files. All 74 scientific accounts, 285 reader routes and 36
external review questions validate; zero qualified review decisions are received.
The full output-ownership check remains blocked by its pre-existing unrelated
ABBO declaration gap: 2,250 tracked report paths versus 2,249 declared paths.
The changed publisher partition's 700 paths pass exact membership, existence,
ordering, uniqueness and inventory-digest checks. Three generated runtime assets
retain their producer's trailing whitespace because their qualified bytes,
manifest digests and integrity attributes are preserved; all other staged paths
pass the whitespace check. The counts in the following horse account describe
its earlier source epoch.

## Historical horse chronology display

The source correction retains all **260** rows from the [245-row horse time
series](../../data/adna/governance/source_library/projects/PRJEB31613/sample_master.json)
and [15-row comparative panel](../../data/adna/governance/source_library/projects/PRJEB19970/sample_master.json).
It removes **250** previously inferred BP intervals: 237 and 13 respectively.
Native identifiers, source tokens and unrelated sample fields are preserved.
The separate Nature 2021 source has an explicit `AgeEstimate (BP)` field; its
248 source rows and chronology records remain unchanged.

At that historical source epoch, across **1,475** rows the horse-corrected
chronology display admitted **323** nodes and refused **1,152** rows. Its
exclusive refusal waterfall contained
**7** unresolved sample identities, **789** non-comparable chronologies and
**356** unmappable coordinates. The earlier display admitted 557 nodes.
Removing unsupported intervals removes **234** world features; the other
**16** affected rows were already refused for coordinates and now fail at the
earlier chronology check. The two `Palm143` identity refusals are unchanged.

The [world](../../docs/report/world/world_animal_sample_chronology_context.json)
display then included all 323 admitted nodes. [Europe-plus](../../docs/report/regions/europe-plus/europe-plus_animal_sample_chronology_context.json)
and [Nordic](../../docs/report/regions/nordic/nordic_animal_sample_chronology_context.json)
each then included **13**, after removing one unsupported horse chronology feature.
These regional counts are projections of the same global source corpus; the
1,152 refusal rows describe that historical corpus rather than a new regional
denominator. The linked governed files now carry the current goat correction
above; the 323/1,152 figures are retained historical counts.

The [source replay regression](../../packages/bijux-pollenomics/tests/unit/reporting/adna/sample_chronology_context/test_repository_data.py)
checks exact source denominators, identity sets, input bytes and the chronology
publication contract through all three map surfaces. The owning source and
map writers regenerate provenance, source-site labels, horse normalization,
map contracts and hashed display chunks together. The existing bundle dates
remain publication provenance, not a new source age or source capture date.

## Literal Galician sample context

The [Galician cell table](source-cohorts/galician-sample-context.csv) joins the
existing eleven-BioSample/specimen crosswalk to 110 original supplement cells
in rows 16–25 and 27. The dating table contains eighteen paper specimens; that
is a separate population from the eleven sequenced BioSamples. Each exported
cell retains its worksheet part, native coordinate, header and units, original
type/style attributes, stored value, resolved text and formula/cache presence.
Headers and strings are not trimmed, dates are not converted and formulas are
not evaluated. All 109 populated cells are shared strings; `G27` is a present
blank cell, distinct from both a missing cell and numeric zero. No selected cell
contains a formula.

For `SAMN18106837`, the label `Bt_CO_(60BP)` must not supply locality or age.
The exact row for specimen `UK-LU-01` reports `Chan do Lindeiro (entrance)`,
`100% modern C` under `Age 14C BP`, a blank `Age cal BP (2-sigma)` cell and
`last 60 years` under `Age cal BC/AD `. These source statements remain separate;
we infer neither 60 BP nor a Cobas site from the label. Other rows likewise keep
radiocarbon, calibrated-BP, calendar and contextual fields apart.

The opted-in maintained consumer ran at `85de3133f` with exit zero in 2.30 s.
An independent DOM reader of the original workbook ZIP/XML checked all 110
cells, header/row identities, types, styles, values and blank/formula states
against the exported table. Fifty controlled tests and the separate native
original-writer test pass, with configured lint, formatting and strict types.
The [original species report and CSV](../../docs/report/source-relations/dna-scope/galician-cattle-samples/README.md)
remain byte-identical under the default command. The opted-in report adds only
a literal-context summary; its species CSV is also unchanged. All eleven
sample-master site, chronology and atlas-point decisions remain unresolved or
refused. This makes original context reviewable; it does not approve a date,
site assignment, project-paper promotion, source permission or scientific use.

Reproduce the optional table from the repository root with an absent output:

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.adna.galician_sample_review \
  --repository "$PWD" \
  --output "$PWD/artifacts/galician-sample-context" --literal-context
```

## Generated, analyzed and deposited source populations

The retained Qinghai article reports genomic data generated from five remains,
then three genomes retained after authentication and filtering. Table S2 lists
all five source labels. The project expectation is therefore five generated
source records, with an administrative recovery balance of zero. All five
native accession fields remain blank; this balance does not establish archive
identity, independent animals or five independent dates. The four marked
archaeological-context intervals and unmarked fifth row remain exact.

The Galician primary article (DOI 10.1371/journal.pone.0249537) explicitly assigns
original Illumina reads to PRJNA705960. Its eighteen processed bone specimens,
eleven consensus sequences, seven quality failures and nine GenBank submissions
are separate source stages. Eleven reviewed ENA BioSamples remain eight domestic
cattle and three aurochs. Expected and unresolved project counts remain unknown:
no closed deposition roster establishes whether failed libraries were deposited.
Seven failures do not imply seven missing BioSamples. Primary-paper catalog linkage is now encoded as described below; the retained
originals and historical source-review posture remain available.

The native two-project master consumer at `79455c3d148e6cab8d44790461cce94321c07ac1`
completed in 2.02 seconds, RSS 219,463,680 B, with all 6,532 source/input files and
HEAD/index stable. All sixteen sample rows and their serialized row suffixes are
unchanged. Only five Qinghai and four Galician diagnostic headers change; all
CSV, normalization, chronology, map and historical review outputs retain their
original scope and bytes. The first collector refused because its changed-header
allowlist omitted Galician's explicit source-target status; that actual and its
source snapshot are retained. A repository-relative evidence pointer subsequently
received its missing data/ prefix before this committed-source execution; its
original actual is retained without retagging. No source, numerical or acceptance criterion was
changed. Existing historical Galician cell/species receipts remain historical;
they are not retagged as executions of these new headers.

## Galician primary-paper linkage and cattle locality coverage

The catalogue now binds PRJNA705960 to DOI 10.1371/journal.pone.0249537 through
its explicit Data Availability and Results statements. Four existing files
(article, author-name correction and S1/S2 workbooks) remain in their original
locations, authenticated against the retained sixteen-source review. No new
capture or external reference-stash claim was created. The original paper-review
JSON retains its historical `identified_not_promoted` posture; current catalogue
linkage does not rewrite that source-review execution or approve sample context.

All 132 normalized cattle source records retain their identities, taxa, dates,
coordinates, admission and refusal fields. Eleven Galician records change only
DOI, publication year/URL/title and source-review strength; the other 121 are
exact. The publication-year wire remains text `2021`, not a chronology origin.
Eight domestic cattle and three aurochs remain distinct. All eleven Galician
locality, chronology and point decisions remain unresolved or refused; the
whole-project expected population remains unknown across the 18/11/7/9 stages.

The owning family also brings 64 older cattle locality exports onto the existing
V2 coverage contract: parents have display-only hulls and 99 sample-owned
chronology packets. Parent membership, coordinates and every numeric bound
remain exact. Thirty-three records remain outside locality groups: eleven
Galician and twenty-two other previously ungrouped records. Neither a hull nor
its multiple children establishes independent dated events. The already qualified
atlas and World evidence contain 22 cattle locality projections and 31 owners;
their source chronology, roles, membership, coordinates and tokens match these
exports exactly. Existing map/model executions retain their original epochs.

Source-curated project acceptance denotes paper-supported inventory, while
mixed-species, rationale, biological, field and release limitations remain.
The previously established PRJEB75467 source expectation of fifty versus
forty-four final archive identities now reaches its recovery summary as an
administrative deficit of six; it is not six missing biological individuals.

At committed source `20c368728d60b18bc00d2902e284b9f3f7f5bd4c`, the two-product
bibliography consumer completes in 3.39 seconds, RSS 219,103,232 B. Existing
native constructors, payloads, renderers and writers serialize the 28-product
cattle family in 8.30 seconds, RSS 246,743,040 B, within the prospective
60-second/768-MiB/16-MiB bound. All 6,533 source files plus HEAD/index remain
stable. Independent readback passes in 0.46 seconds: twenty products change,
eight remain exact, and every source/sample/locality/CSV/atlas comparison above
holds. The first bibliography observer expected an integer year instead of the
existing text wire; a separate locality observer compared different native
identity wrappers instead of joining their exact stable tokens. Both refusals
remain retained; only observer assumptions changed. No native model, map,
source acquisition or all-project materializer ran.

The current Galician default report is rebuilt from committed publication inputs
at `988d1ff127bad598ff359cd14fc7bc1409ce5325`: 2.13 seconds, RSS 88,096,768 B.
Only seven typed metadata leaves change: current project-paper linkage and the
size/digest identities of three existing governed files. The eleven-row species
CSV, all sixteen source pins and every remaining field remain exact. The
optional 110-cell literal extraction retains its original parser, workbook,
crosswalk and published table bytes; its earlier execution is not relabelled.
The existing entity summary runs in 0.129 seconds, RSS 45,236,224 B, changing
only the cattle CSV input size/digest. All 1,481 IDs, 335 mapped memberships,
1,146 exclusions, Nordic counts and false scientific/country admissions remain
exact. Both current consumers retain all 6,544 input/source files and HEAD/index.
No new observation, calendar transformation, model or map execution follows.

## Source-library publication and intake accounting

The current source library contains forty project rows and nineteen paper rows.
All eighteen previous paper rows and seventy-five previous supplement rows are
exact. One existing Galician paper, its two retained tables and four existing
capture roles are now registered; the old archive row gains its DOI relation.
This is source registration, without a new download, publisher copy, reference
stash or collection program. The original files and capture identities remain.

Fourteen project headers carry their previously qualified source-stage
populations. Expected counts remain unknown where no closed source population
exists. PRJEB75467 distinguishes forty-five recovered rows, forty-four final
archive identities and its administrative deficit of six against fifty source
samples. Qinghai's five generated remains remain distinct from three analyzed
genomes and unbound native IDs. Galician processing18/consensus11/quality-failed7/
GenBank9 does not close a whole-project deposition roster. Source IDs, species,
rejections, sample/date/coordinate decisions and analytical-use limits remain
unchanged. The source release guard and both ZIP-member inventory files remain
byte-identical; no scientific admission is added by these registry counts.

Existing native registries, audits, dossiers and renderers at committed source
`fb032cc5588a509c26e0bbb53322d80159eae19a` produce twenty-four outputs in 9.82
seconds, RSS 249,806,848 B, totaling 907,753 B. All 6,534 declared inputs and
HEAD/index remain stable; the full library materializer, sample-master,
chronology, source census, acquisition and models are not called. Independent
readback checks all twenty-one changed outputs, three exact outputs and six
JSON/CSV pairs. A checkout may have overlapped the observer's filesystem reads;
all forty-two baseline/source identities were subsequently proven exact against
immutable Git `fb032` bytes. That observer makes no filesystem-freeze claim.
Its initial singular/plural blocker-key assumption is retained and corrected
with an explicit field mapping. No source or acceptance criterion changed.

## Primary Berel horse and later comparative cohorts

The [PRJEB19970 master](../../data/adna/governance/source_library/projects/PRJEB19970/sample_master.json)
now contains sixteen source records. The retained 2017 supplement to
[Librado et al.](https://doi.org/10.1126/science.aam5298), Table S12 on page 78,
explicitly lists `BER11_L`, Berel', `2,300 yBP` and coverage 1.665. Page 2 assigns
shotgun reads to PRJEB19970. Thirteen distinct archived runs bind that complete
filename label to BioSample `SAMEA103910520`: eleven FASTQ and two aligned BAM
records. Multiple files and sequencing runs do not imply multiple animals.

The later 2019 comparative workbook contains fifteen project-tagged rows:
thirteen ancient horses and two modern outgroups, `Connemara_0004A` and
`Somali_0226A`. Its complete seventy-five-row sheet has no BER11_L row. Every
existing record remains exact; the primary-table join adds one source owner.
We do not invent a CGG registration for it or reinterpret the other CGG values
as verified BioSample accessions. The 2017 table's fourteen newly sequenced
ancient genomes, Table S12's thirty-eight comparators, fourteen captured BioSamples and
the current sixteen-record source union have different scopes. Expected and
unresolved whole-project counts remain unknown.

The added owner's date remains the literal `2,300 yBP`. The selected source
row supplies no calibrated interval, dating method or explicit reference year;
all numeric chronology fields remain null. Its locality is Berel'. Country was
blank at this first publication; the later primary-country section below
resolves Kazakhstan while coordinates remain blank. The [site](../../data/adna/governance/source_library/projects/PRJEB19970/sample_sites.json)
and [chronology provenance](../../data/adna/governance/source_library/projects/PRJEB19970/sample_chronology_provenance.json)
retain the primary page and archive row selectors. No point, independent animal,
field or biological-use admission follows from this catalogue join.

At committed source `855a3f0e0f257d88e8fe97a4a075404f8bc30ce3`, existing
project-specific builders serialize ten outputs in 0.63 seconds, with
221,396,992 B peak RSS and 200,295 B output, within 60 s / 512 MiB / 8 MiB.
All 6,537 declared source files and HEAD/index remain stable. A separate checker
reads the primary PDF pages, raw workbook XML, native archive TSV and immutable
Git baseline in 0.27 seconds: all fifteen previous rows in all five families
remain exact, and every JSON/CSV cell agrees. Thirty tests and nine subtests,
lint and source type checks pass. No source collection, all-project materializer,
census, map, model or calibration runs. Global normalized and map counts above
retain their earlier source epochs pending the owning downstream publication.

## Horse study, genome and library populations

The 2019 Cell study's [Table S1](../../data/adna/governance/source_library/papers/10.1016-j.cell.2019.03.049/supplementary/1-s2.0-S0092867419303848-mmc1.xlsx)
lists 278 equids: 245 horses, 27 mules, three asses and three hemiones. Its
87 new high-coverage horse genomes are a separate analysis subset. The retained
PRJEB31613 archive has 440 run records across 223 BioSamples: 190 horses and
33 other equids. Neither the horse-only master nor the analysis subset defines
the whole project's expected biological population. The difference between
245 source horses and 190 captured horse accessions does not establish 55
missing animals. All 278 source labels are retained in the source review,
including Batagai_5155 with registration `N/A` and Przewalski_Paratype_118 with
a blank registration. We do not discard them when counting the source table.

The [Botai supplement](../../data/adna/governance/source_library/papers/10.1126-science.aao3297/supplementary/aao3297_gaunitz_sm.pdf)
page 2 describes 42 ancient horse samples from 17 sites selected for deeper
sequencing after low-depth screening; it does not enumerate every screened
remain. Page 13 assigns alignments to PRJEB22390 and describes one to seven
libraries per sample, 156 libraries in total, including 154 USER-treated
libraries. Those technical libraries are separate from the 42 selected genomes
and 42 captured BioSamples. Expected and unresolved whole-project populations
remain null in both project masters. All 245 and 42 previous sample rows,
source dates, coordinates, identities and CSV bytes remain exact.

The current [project registry](../../data/adna/governance/source_library/project_registry.json)
and three horse dossiers now carry the explicit source-population distinctions,
including the separate primary Berel join. Every other project row, all paper
and supplement identities, source artifact inventory and the source release
guard remain exact. The dossiers' chronology work-item counts of 32 for
PRJEB19970 and 490 for PRJEB31613 sum overlapping missing-date and ambiguity
facets: 16+16 and 245+245. They count unresolved questions, not independent
animals or additional samples.

At committed source `74ab026fcffcd244e3f076656f484836c51a4385`, existing
metadata builders produce 34 outputs in 8.78 seconds, RSS 287,621,120 B and
1,607,949 B output, within 60 s / 768 MiB / 16 MiB. All 6,538 declared source
files and HEAD/index remain stable. Twelve products change and twenty-two are
exact. A separate implementation checks every typed change against immutable
Git, all seven JSON/CSV pairs, the original article/PDF/workbook and native
archive populations. All 287 previous master rows and their CSV bytes remain
exact. Configured checks pass: 32 tests, nine subtests, lint and strict source
types. The aggregate completeness test now includes already-governed DOM2
264 and the four unresolved PRJEB90141 comparator identities. An initial raw
XML selector wrongly excluded the two missing-registration source rows; the
corrected source-label selection retains them without changing the source.
No data collection, date-cell analysis, global census, map or model is rerun.

## Horse normalization with source-owned missing context

The [horse sample export](../../data/adna/species/equus_caballus/normalized/sample_records.json)
at the preceding publication contained 567 source records. All 566 prior normalized records, source dates,
coordinates and identity refusals remain exact; only the verified primary-table
BER11_L/SAMEA103910520 owner is added. Normalized source admission does not imply
independent animals or scientific map admission. Its date remains literal
`2,300 yBP`; numeric dating and coordinates remain unresolved. Country was
unresolved at this checkpoint and is resolved by the primary evidence below.

The [locality export](../../data/adna/species/equus_caballus/normalized/locality_summaries.json)
then had 245 groups. Every prior group remained exact. A separate country-unknown
Berel' group contains only the new owner and its one chronology packet; the
Kazakhstan group keeps its previous ten owners. Locality membership now requires
both source place and country to match. All 1,422 existing memberships across
ten species already satisfy that condition. Missing context in an explicit
primary-table/archive join cannot borrow a project locality's country or point.
Coverage hulls remain display-only and do not replace individual chronologies.

The owning aggregate readers also catch up earlier qualified publication:
their 550 old sample records are unchanged, sixteen already-governed DOM2
records and five previously added localities now reach these readers, followed
by the one new Berel' owner/group. The previous 239 locality summaries adopt
the already-governed coverage/child-packet representation; only three old group
memberships change from those prior sixteen additions. The DOM2 final count
248→264 is existing source curation, alongside Berel'15→16. Missing-date and
ambiguity counters describe questions, not additional animals. The old support
summary's remaining fields are exact. Global collector, entity and map outputs
retain their previous source epochs until their separate owning followthrough.

The first downstream probe correctly refused the adapter's generic PDF-text
classification. The literal table and exact archive join now use the existing
recovered-table classification; generic PDF text remains refused. An intermediate
candidate was rejected before installation because place-only matching duplicated
owners across country groups. Independent review then found a spreadsheet label
on the PDF/archive evidence; the owning metadata selector now reports its actual
article/archive source kind. The corrected native outputs differ from the peer-
reviewed candidate in exactly four metadata cells/files, with every other byte
or scientific value preserved. The original attempts and source epochs remain.

At committed source `e57447d65e5ee844c6fc4a65e41377e99838322b`, existing
horse/project builders serialize 42 outputs in 9.25 seconds, RSS 308,527,104 B
and 16,276,506 B output, within 90 s / 768 MiB / 32 MiB. All 6,537 declared
inputs and HEAD/index remain stable; 23 outputs change and 19 are exact.
Independent readback checks every typed leaf, ten CSV tables, all old owners,
source groups and aggregate catch-up. A separate complete 42-product bridge
confirms the four source-kind corrections and 38 byte-exact products. Eighteen
configured controls, lint and strict source types pass. No source acquisition,
model, R, calibration, global census, index or map generation runs.

## Primary evidence for the Berel country

The retained [2017 primary supplement](../../data/adna/governance/source_library/papers/10.1126-science.aam5298/supplementary/aam5298_librado.sm.pdf)
now supplies the missing country through an explicit named-sample join. Page 16
locates Berel in Kazakhstan; page 17 lists `BER11_L` among its eleven
whole-genome-appropriate samples after thirteen Berel horses were screened.
Table S12 on page 78 independently binds that exact label to Berel'. These
site-level study stages do not establish the whole-project denominator or
independent animals. This country is primary sample/site evidence; it is not
copied from a generic project lead or inferred from an archive identifier.

The [567-record horse export](../../data/adna/species/equus_caballus/normalized/sample_records.json)
changes only this owner's country, locality identity and source locators/text.
Every other 566 sample record remains exact. The former country-unknown Berel
group now joins the existing Kazakhstan group: 244 locality groups remain,
243 other groups are unchanged, and the known group retains its ten old owners
and exact child packets plus this one owner. All dates, coordinate values,
identity refusals and scientific admission flags remain unchanged. Its literal
`2,300 yBP` still lacks a source-declared calibrated interval, dating method and
reference epoch, so numeric dating and point coordinates remain unresolved.
The locality coverage hull remains display-only, with no new finite interval.
The group's representative spreadsheet evidence remains distinct from this
owner's primary-PDF/archive chronology provenance.

At committed source `7eccfc225307c8f6161619d47ccc71a6b7e55ae6`, the existing
horse/project builders serialize 42 outputs in 9.86 seconds, RSS 292,798,464 B
and 16,267,953 B output, within 90 s / 768 MiB / 32 MiB. All 6,537 declared
inputs and HEAD/index remain stable. Independent readback in 0.65 seconds checks
all 42 output pins, fifteen CSV tables, complete JSON/bundle/support-summary
changes, all old records and the exact locality merge: 23 outputs change and
19 are byte-exact. Thirteen focused controls, lint and strict source typing
pass. Additional synthetic locality controls exposed a missing country field
in an older test fixture; their original failure is retained for its separate
fixture correction. No source acquisition, model, R, calibration, global census
or map generation runs. Global consumers retain their earlier epochs pending
owning followthrough.

## Complete saved-source chronology after the Berel join

The [current global review](../../docs/report/animal_sample_chronology_review.json)
now retains 1,493 source owners across forty projects. Every one of the previous
1,492 chronology and provenance records remains exact; only the qualified
`BER11_L` owner is added. Its primary country is Kazakhstan, but unresolved
chronology still prevents a displayed point. The complete source partition is
335 displayable nodes and 1,158 explicit refusals: eleven unresolved identities,
791 noncomparable chronologies and 356 unavailable mappable coordinates.

The [normalized foundation](../../data/adna/governance/animal_sample_foundation_truth.json)
now counts 1,482 source records. Its aggregate readers also catch up already
published evidence: eleven Galician records acquire their existing primary-paper
linkage and therefore move from missing-bibliography to missing-location detail,
while the horse README count includes the sixteen already-governed DOM2 owners.
No coordinate, finite chronology, fully grounded or partially grounded count
changes. These administrative classes do not confer scientific acceptance or
independent-animal identity.

At committed source `da813b7e367cdb735d608f0b18a79299bb28932f`, the existing
saved-row consumers produce sixteen outputs in 2.76 seconds, RSS 273,858,560 B.
All 6,459 declared source entries, actual read inputs and HEAD/index remain
stable. Literal JSON observation in 0.68 seconds reconciles every source owner,
classification, refusal and all sixteen output pins; complete foundation-object
and two CSV checks verify exactly thirteen qualified catch-up fields. The full
current products, runner, protocol, freeze and resource log total 14,317,600 B,
within 60 s / 768 MiB / 16 MiB. Native exit is zero. The older collector failure
remains preserved under its original epoch; its products are not counted as
this execution's outputs.

World, Europe-plus and Nordic chronology point layers are exactly equal to the
previously qualified layers: 335, thirteen and thirteen nodes. Three current
scope sidecars are retained as candidates until consequential atlas/map checks;
this publication installs ten global/foundation outputs and their owning
readers. Existing map and entity-capability reports retain their prior source
epochs pending their separate owning followthrough. No source acquisition,
original-project reconstruction, calibration, numerical model or map generation
runs. Source chronology display remains distinct from scientific classification,
rights, independent animals, vegetation truth and qualified human review.

## Saved atlas disposition for the Berel owner

The current saved atlas partitions all 1,482 normalized source records into
335 mapped owners and 1,147 reason-coded exclusions. The 167 mapped features,
all previous mapped identities, every old exclusion and all 21 scoped locality
exports are exact; only BER11_L's explicit exclusion is added. A known country
without numeric chronology or point coordinates does not permit map admission.
World retains 236 individual occurrence intervals and 67 disjoint support gaps;
Europe-plus and Nordic each retain eight features, twelve mapped owners and
eleven intervals. Their thirteen source-chronology nodes are a distinct view.

At committed source `7e1f7bd8a38283decbf76401092fb64b8bf74c5b`, the unchanged
saved-atlas runner serializes forty closed files in 4.51 seconds, RSS
155,942,912 B and 16,729,101 B output, within 60 s / 512 MiB / 32 MiB.
Independent source/ownership/product readback passes in 2.64 seconds, RSS
107,331,584 B, preserving complete owned child packets and gaps. Tracked
package resources, saved data, actual reads and HEAD/index remain stable.
The initial invocation's abbreviated source identifier was refused before
consumer execution; its log is retained and the complete committed SHA is used.
The map geometry, static assets and indexes are not regenerated for this
exclusion-only publication. Current chronology-refusal sidecar contracts and
entity-capability synthesis are checked separately before claiming them current.
No source acquisition, model, calibrated date or qualified human review is added.

## Chronology accountability over retained map geometry

The three current source-chronology sidecars now accompany their exact owned
identity sections in the world, Europe-plus and Nordic publication contracts,
summaries and bundle manifests. Per scope, only the content, input and corpus
hashes and refusal count change: 1,157→1,158. The 335 world and thirteen regional
nodes, governed-country counts, dates and geographic scopes remain exact.
These twelve JSON products describe the newly refused Berel source owner;
they add no displayed point, independent animal or scientific acceptance.

At committed source `b3e8a50528562486a8c1c98f77e147f4bf23f603`, the existing
saved-corpus projection and chronology publication APIs prepare the twelve
products in 0.86 seconds, RSS 109,969,408 B and 1,142,297 B output, within
60 s / 512 MiB / 16 MiB. All 565 inputs, HEAD and index remain stable. The
three sidecars are byte-exact to the previously qualified `da813b7e3` actual.
Independent readback in 0.67 seconds authenticates all 121 source-file identities,
the complete twelve objects and all nine copies, with exactly four changed
leaves per copy. Contract Markdown renders identically because its authoring
fields do not read this accountability section.

All 430 retained HTML, static assets, controllers, index and wire files exactly
match the original 478-output map manifest. Relevant renderer and atlas source
code is unchanged since its `1b338ee91` producer source. The original full-map
execution and served browser checks retain their own source epoch; this is a
bounded metadata publication, without a new map, index or browser execution.
The old generated outputs are authenticated by that native output manifest and
its independent receipt, rather than assumed to exist at the producer's earlier
source commit. An initial independent checker made that overstrict assumption;
its failed check is retained and its provenance boundary corrected.

Only these twelve current raw JSON identities are refreshed in the research
source lock. Every other source pin, inventory and dated deck or scientific
capture remains unchanged. Existing source-lock controls pass 49 cases; complete
canonical research still stops at the unchanged Hellman regional-paper export
identity; pollen and direct source-lock checks stop at the unchanged
`configs/ci/report-ownership.json` identity. These earlier holds are retained.
All 74 visible scientific accounts and 285 qualification routes pass before
that research export failure. Six existing reading routes retain their authored
bodies and bind the current raw JSONs. No original numerical study, source collection or scientific review runs.

## Source-labelled Somali wild-ass comparator

The retained [2019 comparative supplement](../../data/adna/governance/source_library/papers/10.1016-j.cell.2019.03.049/supplementary/1-s2.0-S0092867419303848-mmc3.xlsx)
explicitly identifies `Somali_0226A` in Sheet1 row 75. Its culture/population/breed
cell E75 says `Somali wild ass`, project cell I75 says `PRJEB19970` and citation
J75 is `Jónsson et al. 2014`. The literal row remains unchanged, including
`modern`, female and its N/A registration, locality, country and age cells.
This exact path, author label, population label, project and citation now bind
the existing project-species-mismatch field. No name-based or general label
classifier is introduced.

Configured `Equus caballus` labels retain project and storage ownership. The
source-labelled non-horse outgroup remains one of sixteen source records in
that project and 567 in its owning export; it is not reassigned a biological
species. Native scientific name, taxon ID and archive accession remain blank.
A common label cannot fill those native fields or establish animal independence.
The source-label identity stays final, and all missing dates, coordinates and
context refusals remain exact. Modern with N/A age is not a zero-year date.
All fifteen other project records, 566 other normalized records and 244 locality
parents remain exact.

The existing atlas scope resolver requires explicit sample/taxon authority when
this mismatch is supplied with a domestic-core request; it withholds that scope
without a native binding. The existing generic registry mismatch override also
requires an actual species-name change, so this correction creates no universal
new taxonomy gate. This row remains blocked through its missing context.
The default normalized CSV omits the typed alignment field and is byte-exact;
project species labels in that table must not be treated as specimen taxonomy.
The project-master CSV and normalized JSON retain the explicit mismatch.

At committed source `f0cb9c541aa2993d19436b589150aea8b80aab87`, existing horse
and project builders serialize 42 products in 9.93 seconds, RSS 292,749,312 B
and 16,268,013 B output, within 90 s / 768 MiB / 32 MiB. All 6,537 declared
source inputs and HEAD/index remain stable. Independent original-workbook and
complete product readback passes in 0.60 seconds: five files change only this
owner's alignment field in five representations, while 37 are byte-exact.
All thirteen entity-report inputs also remain exact, so its qualified result
is reused without rerunning that producer. Nineteen source controls, lint and
strict typing of both changed source modules pass. No new source collection,
Latin taxonomy, biological review, model, calibration or map execution occurs.
Saved chronology input identity followthrough is a separate bounded step;
existing chronological values and admission populations remain unchanged.

## Chronology input identity after the comparator correction

The comparator correction changes one master-file input identity. The world,
Europe-plus and Nordic sidecars now bind it consistently with their publication
contracts, summaries and bundle manifests. Each of the nine owned copies changes
only its content, input and corpus hashes. All chronology records, 1,158 refusals,
335 world nodes, thirteen regional nodes, dates and country counts remain exact.
The global review and provenance selections need no replay or value changes.

At committed source `2001492b94bb345509979cea924b56245e5392fa`, the existing
saved-corpus/publication APIs prepare twelve JSONs in 1.03 seconds, RSS
119,685,120 B and 1,142,297 B output, within 60 s / 512 MiB / 16 MiB. All 578
inputs, HEAD and index remain stable. Independent literal readback in 0.83 seconds authenticates
the complete twelve objects, one changed master input and three hash-only fields
per owned copy. All 430 runtime files retain the original qualified map output
manifest; renderer code and point layers remain exact. No map, browser or index
rebuild is claimed.

The actual current mapped-candidate and exclusion APIs reproduce their saved
objects exactly. All thirteen entity-report inputs also remain exact, so its
qualified original result is reused. The source taxonomy flag supplies no new
point, chronology, native Latin name, accession or animal independence. Only the
twelve reviewed current raw JSON pins are refreshed in the research source lock;
every other source identity, dated deck and scientific capture is unchanged.
The existing canonical ownership/export holds remain separately recorded.

## What the result permits

These layers provide source-sample chronology context for display. They do
not establish ecological events, independently measured vegetation, a
pollen-core chronology or a spatially precise ancient animal distribution.
Re-admitting the horse elapsed-age field requires a supported relation between
its native field, epoch and scale. Re-admitting either shared `Palm143`
accession requires source evidence that resolves its physical specimen identity.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Source identities, literal ages, independent dating support and project-stage populations are preserved with explicit refusals. [Horse field alternatives](#source-alternatives-and-selected-field-discrepancies) account for 54 source-coordinate alternatives without selecting the imported elapsed-age field. [Sample-owned chronology](#sample-owned-chronology-after-source-recovery) preserves individual supports and gaps; locality coverage hulls are display-only. Recovered project owners, Qinghai contextual-date caveats, Galician primary linkage and Berel country context reach their qualified saved outputs. [Current global accounting](#complete-saved-source-chronology-after-the-berel-join) and [atlas disposition](#saved-atlas-disposition-for-the-berel-owner) remain distinct source-record populations. The [goat comparison](#goat-comparator-identities) now binds five current native SAMPLE assertions to four author rows: both Direkli records assert Capra aegagrus; Blagotin3, Acem2 and Semnan3 assert Capra hircus. Three rows agree and one differs by literal scientific-name comparison, without biological validation. All four identities remain ambiguous; original accession alternatives, selected dates and coordinates remain unchanged. The Somali wild-ass common-label mismatch remains explicit without inventing native taxonomy. Those four source packets now reach species site/coordinate evidence, saved global chronology reviews and three-scope input identities. The summary now mirrors the already-qualified 79-record/24-locality bundle and existing Qinghai caveats; no new admission follows. Five current run-metadata captures associate 143 distinct technical run/experiment pairs with PRJEB26011. Its native PROJECT record links PubMed 29976826 and reports the two Direkli labels as samples from the same individual; both native records remain separate and the assertion is attributed. The configured PRJEB90141 paper-analysis owner and all four ambiguous/zero-final decisions remain unchanged. Five reported sample-reference strings from retained accepted-manuscript Methods now accompany the five native assertions in their four provenance packets. Exact label/TITLE/alias correspondence does not establish physical-specimen identity; both Direkli references remain visible and Blagotin3’s source wording remains unresolved.

**Unsupported claim.** The elapsed-age field does not establish a universal 67-year shift, calibrated BP, direct radiocarbon support or per-row precision. Neither source-label agreement, archive accession counts, technical treatments, analysis cohorts nor administrative balances establish selected physical specimens, independent animals, a closed biological deposition population or scientific taxon validation. No new genotype analysis, calibration, ecological event, vegetation truth, rights permission, field review or scientific admission follows. Locality hulls cannot supply missing dates or fill individual support gaps. Original-paper label correspondence is not a direct native accession-to-specimen, extraction or library crosswalk, publisher-version equivalence or rights clearance.

**Actual verification performed.** The maintained fourteen-product project consumer at committed source `7faf6be4a` and independent selected-PDF/native-source readback pass in 1.54/1.32 s under the original per-consumer 60 s, 512 MiB observed RSS and 8 MiB output limits. The first observer's fractional-crop CLI refusal is retained; only its adapter was corrected, without repeating the producer. The twenty-four-product global consumer at committed source `179de88d1` and independent readback pass in 23.64/17.70 s under the original 60 s limits (producer 1 GiB/16 MiB; observer 512 MiB/8 MiB). All 1,911 consumed bindings, 79 normalized records/eight refusals, 1,493 source owners, three framed corpus identities, nine copies and 430 runtime members reconcile; only four goat provenance packets change. These are completed-process observations, not an OS memory quota. Earlier source, formatter, map and browser qualifications retain their original epochs.

**Remaining input or review.** Horse Age (years ago) still lacks its field-specific epoch/scale and per-row evidence; the separate signed-calendar arithmetic is scoped to 2017, without a civil year-zero interpretation. Palm143 still lacks accession-to-extraction-to-physical-specimen identity. The native study reports Direkli1 and Direkli2 as samples from the same individual. That attributed assertion does not select a canonical accession or authenticate the physical collection/extraction roster, biological interpretation or historical project/export membership. Source-stage or native-identity gaps remain for PRJEB41594, PRJEB31621, PRJEB75467, PRJEB81815, PRJEB30282, PRJEB36540, SRP073444 and PRJNA1178732, as detailed in their existing sections. PGULL remains undated; horse publication overlap, CAR05 alias refusal and sample-specific use restrictions persist. Berel country is resolved, but numeric chronology and coordinates are not. Goat source-provenance and chronology-input followthrough is now qualified; map geometry/browser epochs, physical-specimen and human-review boundaries remain unchanged. The five retained accepted-manuscript references supply document-label correspondence only; physical collection/extraction binding, canonical selection, historical-export authentication and intended-use authority remain unresolved. Resolver: Horse source chronology reviewer and SRP073444 specimen/source owner; goat specimen and project/export source owner Reopen when: Source-backed field epoch and scale or independently dated per-row evidence permits horse chronology; citable accession-to-physical-specimen evidence resolves Palm143. Source-backed goat comparator-to-accession identity and historical export population reconcile.

**Cause category.** data|assumption

**Consequence.** Source chronology nodes, locality features and mapped samples have distinct admission contracts. Elapsed-age text cannot become BP or direct radiocarbon support, and accession labels cannot establish independent specimens. Retain both Direkli records while attributing the native same-individual statement. Technical runs, PCR reactions and physical specimens have different units.

**Precise next acceptance route.** Use the existing source contexts and [stage-population findings](#obishir-extraction-and-deposited-sample-populations) before requesting material again. Establish the selected horse field epoch/scale and per-row dating authority before re-admission. Obtain Palm143 physical-specimen evidence; resolve the named accession/specimen, assay/deposition, Men1/MV013, Borly4a/Borlya and mixed-felid joins under the corresponding project sections, preserving unknown versus zero and use restrictions. Use the five retained SAMPLE assertions, the 143 current technical associations, the native PROJECT statement and the five retained accepted-manuscript references without repeating their retrieval. Keep those references as document-label correspondence while resolving physical-specimen and historical-export authority separately. Preserve the PRJEB90141 paper-analysis owner and both Direkli records; resolve the physical collection/extraction crosswalk, qualified biological interpretation and authenticated historical-export population separately. Use the now-qualified source-provenance and input-identity publication, preserving selected dates, coordinates, refusals and existing mapped membership; resolve the remaining physical-specimen, deposition, rights and human-review requirements separately. Keep source display, biological identity, rights and field/scientific acceptance separate.

**Negative or refused result.** The historical horse correction refuses 250 inferred BP intervals and leaves all 260 dating-evidence/precision classifications unresolved. Of 245 linked rows, 191 alternatives are blank; eight selected D cells contain a literal dash. Among 54 alternatives, 18 numeric D values agree, 35 differ and one range is uncomputed; arithmetic agreement selects no chronology. Both Palm143 identities remain refused. Galician modern-carbon/calendar text supplies neither 60 BP nor Cobas locality; all eleven rows retain site/date and atlas-point refusals. Obishir caution, undated aliases, mixed taxa, noncommercial-use limits and Qinghai context-date caveats remain. PGULL date/native IDs stay empty, and CAR05 is not aliased by its age suffix. The four goat rows remain ambiguous/final zero; the native study reports the Direkli pair as samples from the same individual, but no canonical specimen accession was selected, no genotype pooling was performed and independent biological review remains open. None of their five accessions occurs in the retained run export, which is not live archive absence. Earlier project and followthrough caller/transport refusals remain retained, including the 17,014,829 B output-cap refusal. The successful captured view used the original resource bounds and unchanged scientific admission criteria. The five reported Methods references select no native physical-specimen or extraction identity; Blagotin3’s unresolved wording selects no alternative locality.

**Matched denominator.** Current saved chronology: 1,493 source owners = 335 displayable + 1,158 refused (11 identity, 791 chronology, 356 coordinate). Source support: 315 interval + 384 point + 387 text-only + 407 unresolved; comparability: 559 numeric + 140 caveated + 387 contextual + 407 unresolved. The earlier 1,492-owner epoch had 386 text/contextual rows instead. Normalized foundation: 1,482 source records. Atlas: 335 mapped + 1,147 excluded, 167 features, 236 individual intervals and 67 gaps; each region retains eight features/twelve mapped owners/eleven intervals, distinct from thirteen source-chronology nodes. Historical 1,475/319/1,156 and 1,464/324/1,140 source/normalized partitions retain their body epochs; the Obishir caution changed one of 1,475 owners, preserving 1,474. Sheep 200/3 refusals/9 localities and prior Capra 78/8/23 retain their separate supports. Project-stage totals remain in the linked body, including PRJEB19970's 241 technical runs/14 BioSamples; the earlier 24 goat + 244 horse locality summaries total 268 display groups. None is a biological census. Goat source unit: five native assertions (three hircus, two aegagrus), four author rows, four ambiguous/zero final; earlier fourteen-product qualifications retain their f814/92 epochs. Current followthrough checks 24 members/22 changes, with 79 Capra sample objects/eight refusals and 24 localities. Five captured run queries yield 143 distinct technical run/experiment pairs, 12/38/35/20/38 per retained native accession; none is a biological or whole-study denominator. The earlier 31a summary catchup retains its captured epoch. Authoritative source denominators, mapped membership, selected dates and 430 runtime members remain exact; original map/browser epochs are retained. These files are not additional observations. Five reported Methods reference strings cover the same five native records and four author rows, without adding biological observations. The current followthrough checks 24 products and changes 22; scientific values and refusals remain exact.

Retained evidence: [data/adna/governance/source_library/projects/PRJEB31613/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB31613/sample_master.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_master.json), [data/adna/governance/source_library/projects/SRP073444/sample_master.json](../../data/adna/governance/source_library/projects/SRP073444/sample_master.json), [docs/report/animal_sample_chronology_review.json](../../docs/report/animal_sample_chronology_review.json), [reports/science/source-cohorts/galician-sample-context.csv](source-cohorts/galician-sample-context.csv), [data/adna/governance/source_library/papers/10.1111-1755-0998.12551/article.html.gz](../../data/adna/governance/source_library/papers/10.1111-1755-0998.12551/article.html.gz), [data/adna/governance/source_library/projects/PRJEB90141/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB90141/sample_master.json), [data/adna/governance/source_library/projects/PRJEB90141/sample_chronology_provenance.json](../../data/adna/governance/source_library/projects/PRJEB90141/sample_chronology_provenance.json), [data/adna/governance/source_library/projects/PRJEB41594/sample_chronology.json](../../data/adna/governance/source_library/projects/PRJEB41594/sample_chronology.json), [data/adna/species/ovis_aries/normalized/sample_records.json](../../data/adna/species/ovis_aries/normalized/sample_records.json), [data/adna/species/ovis_aries/normalized/locality_summaries.json](../../data/adna/species/ovis_aries/normalized/locality_summaries.json), [reports/science/adna-locality-support/protocol.json](adna-locality-support/protocol.json), [reports/science/adna-locality-support/atlas-consumer-protocol.json](adna-locality-support/atlas-consumer-protocol.json), [reports/science/adna-locality-support/map-followthrough-protocol.json](adna-locality-support/map-followthrough-protocol.json), [data/adna/final/atlas/animal_atlas_point_candidates.json](../../data/adna/final/atlas/animal_atlas_point_candidates.json), [data/adna/governance/source_library/projects/PRJEB41594/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB41594/sample_master.json), [data/adna/governance/source_library/projects/PRJEB31621/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB31621/sample_master.json), [data/adna/governance/source_library/projects/PRJEB75467/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB75467/sample_master.json), [data/adna/governance/source_library/projects/PRJEB81815/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB81815/sample_master.json), [data/adna/governance/source_library/projects/PRJNA1178732/sample_master.json](../../data/adna/governance/source_library/projects/PRJNA1178732/sample_master.json), [data/adna/governance/source_library/projects/PRJEB30282/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB30282/sample_master.json), [data/adna/governance/source_library/projects/PRJEB36540/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB36540/sample_master.json), [data/adna/governance/source_library/projects/PRJEB90261/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB90261/sample_master.json), [data/adna/governance/source_library/projects/PRJEB44430/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB44430/sample_master.json), [data/adna/species/capra_hircus/normalized/sample_records.json](../../data/adna/species/capra_hircus/normalized/sample_records.json), [data/adna/species/capra_hircus/normalized/locality_summaries.json](../../data/adna/species/capra_hircus/normalized/locality_summaries.json), [data/adna/species/equus_caballus/normalized/sample_records.json](../../data/adna/species/equus_caballus/normalized/sample_records.json), [data/adna/species/equus_caballus/normalized/locality_summaries.json](../../data/adna/species/equus_caballus/normalized/locality_summaries.json), [data/adna/governance/source_library/projects/PRJEB90261/sample_chronology.json](../../data/adna/governance/source_library/projects/PRJEB90261/sample_chronology.json), [data/adna/governance/source_library/projects/PRJEB90261/sample_chronology_provenance.json](../../data/adna/governance/source_library/projects/PRJEB90261/sample_chronology_provenance.json), [data/adna/governance/source_library/projects/PRJEB44430/sample_chronology.json](../../data/adna/governance/source_library/projects/PRJEB44430/sample_chronology.json), [data/adna/governance/source_library/projects/PRJEB44430/sample_chronology_provenance.json](../../data/adna/governance/source_library/projects/PRJEB44430/sample_chronology_provenance.json), [data/adna/governance/source_library/projects/PRJNA1328209/sample_master.json](../../data/adna/governance/source_library/projects/PRJNA1328209/sample_master.json), [data/adna/governance/source_library/projects/PRJNA1328209/sample_chronology.json](../../data/adna/governance/source_library/projects/PRJNA1328209/sample_chronology.json), [data/adna/governance/source_library/projects/PRJNA1328209/sample_chronology_provenance.json](../../data/adna/governance/source_library/projects/PRJNA1328209/sample_chronology_provenance.json), [data/adna/governance/source_library/projects/PRJNA705960/sample_master.json](../../data/adna/governance/source_library/projects/PRJNA705960/sample_master.json), [data/adna/species/bos_taurus/normalized/sample_records.json](../../data/adna/species/bos_taurus/normalized/sample_records.json), [data/adna/species/bos_taurus/normalized/locality_summaries.json](../../data/adna/species/bos_taurus/normalized/locality_summaries.json), [data/adna/species/bos_taurus/manifests/normalization_bundle.json](../../data/adna/species/bos_taurus/manifests/normalization_bundle.json), [data/adna/species/bos_taurus/reports/project_recovery_deficits.json](../../data/adna/species/bos_taurus/reports/project_recovery_deficits.json), [docs/report/source-relations/dna-scope/galician-cattle-paper.json](../../docs/report/source-relations/dna-scope/galician-cattle-paper.json), [data/adna/governance/source_library/project_registry.json](../../data/adna/governance/source_library/project_registry.json), [data/adna/governance/source_library/paper_registry.json](../../data/adna/governance/source_library/paper_registry.json), [data/adna/governance/source_library/source_artifact_index.json](../../data/adna/governance/source_library/source_artifact_index.json), [data/adna/governance/source_library/source_intake_audit.json](../../data/adna/governance/source_library/source_intake_audit.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_sites.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_sites.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_chronology.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_chronology.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_chronology_provenance.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_chronology_provenance.json), [data/adna/governance/source_library/projects/PRJEB22390/sample_master.json](../../data/adna/governance/source_library/projects/PRJEB22390/sample_master.json), [data/adna/species/equus_caballus/normalized/site_evidence.json](../../data/adna/species/equus_caballus/normalized/site_evidence.json), [data/adna/species/equus_caballus/manifests/normalization_bundle.json](../../data/adna/species/equus_caballus/manifests/normalization_bundle.json), [data/adna/species/equus_caballus/reports/support_summary.json](../../data/adna/species/equus_caballus/reports/support_summary.json), [data/adna/species/equus_caballus/reports/project_recovery_deficits.json](../../data/adna/species/equus_caballus/reports/project_recovery_deficits.json), [data/adna/governance/source_library/projects/PRJEB19970/locality_worksheet.json](../../data/adna/governance/source_library/projects/PRJEB19970/locality_worksheet.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_locality_evidence.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_locality_evidence.json), [data/adna/governance/source_library/projects/PRJEB19970/sample_chronology_evidence.json](../../data/adna/governance/source_library/projects/PRJEB19970/sample_chronology_evidence.json), [docs/report/world/world_animal_sample_chronology_context.json](../../docs/report/world/world_animal_sample_chronology_context.json), [docs/report/world/world_map_publication_contract.json](../../docs/report/world/world_map_publication_contract.json), [docs/report/world/world_summary.json](../../docs/report/world/world_summary.json), [docs/report/world/world_bundle.json](../../docs/report/world/world_bundle.json), [docs/report/regions/europe-plus/europe-plus_animal_sample_chronology_context.json](../../docs/report/regions/europe-plus/europe-plus_animal_sample_chronology_context.json), [docs/report/regions/europe-plus/europe-plus_map_publication_contract.json](../../docs/report/regions/europe-plus/europe-plus_map_publication_contract.json), [docs/report/regions/europe-plus/europe-plus_summary.json](../../docs/report/regions/europe-plus/europe-plus_summary.json), [docs/report/regions/europe-plus/europe-plus_bundle.json](../../docs/report/regions/europe-plus/europe-plus_bundle.json), [docs/report/regions/nordic/nordic_animal_sample_chronology_context.json](../../docs/report/regions/nordic/nordic_animal_sample_chronology_context.json), [docs/report/regions/nordic/nordic_map_publication_contract.json](../../docs/report/regions/nordic/nordic_map_publication_contract.json), [docs/report/regions/nordic/nordic_summary.json](../../docs/report/regions/nordic/nordic_summary.json), [docs/report/regions/nordic/nordic_bundle.json](../../docs/report/regions/nordic/nordic_bundle.json), [data/adna/governance/source_library/projects/PRJEB90141/native_sample_context.json](../../data/adna/governance/source_library/projects/PRJEB90141/native_sample_context.json), [data/adna/species/capra_hircus/manifests/normalization_bundle.json](../../data/adna/species/capra_hircus/manifests/normalization_bundle.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->

## Possible oldest owners in the retained Nordic wild-cattle roster

The retained Sweden and Denmark country summaries contain five wild or
progenitor-context PRJEB75467 sample owners with sample-owned numerical BP
intervals. The [source-bound reader](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/adna/oldest_cattle.py)
checks the exact summary and chronology bytes, requires those five distinct
owners and retains each interval's original precision posture. For independent
choices within these reported intervals, the largest Swedish age ranges from
9434 to 9657 BP. Both the Nevishög and Skåne owners can tie for or attain the
largest value, and neither is uniquely oldest in every completion. For the
three represented Danish owners the maximum ranges from 7976 to 8173 BP, and
the Hjørring owner is uniquely oldest in every completion. Two Danish rivals
are marked approximate or modeled; these calculations condition on their
reported intervals rather than establishing that those intervals are precise.

The Lean checker proves the winner and strict-uniqueness conditions for the
encoded independent intervals; the host selects and binds source owners and
computes the range and witness assignments. It does not prove source custody,
age calibration, physical specimen identity, actual dates or ecological
history. The paper-only Fre1 record has a provisional identity and no matched
archive accession; it is outside the published country sample roster used here.
Its older reported interval therefore is not silently added as a sequenced
sample or treated as evidence of absence. These five owners do not constitute
all archaeological cattle or establish a first arrival.
