# Human and animal ancient-DNA source scope

The [source-bound review](report.json) checks AADR v66 and the
retained 165-feature animal dated-point surface for identity, chronology, source lineage, and
claim separation. Its six governed JSON inputs and ten animal source
artifacts are bound by byte counts and SHA-256 digests. The producer also
rechecks all three AADR captured-input digests declared by the human
accountability review.

The current animal atlas accounts for 1,482 normalized source IDs: 335 mapped
in 167 locality features and 1,147 explicitly excluded.

The [animal entity account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-entity-capability/README.md) documents the current map partition. The table below describes the inputs
to the separate retained DNA-scope review.

| Population | Unit and retained count | Authority limit |
| --- | --- | --- |
| AADR v66 | 51,005 annotation rows across 1240K and HO; 27,755 Genetic IDs | Source accountability only; no scientific or genotype-analysis admission |
| Animal foundation | 1,468 final sample rows | Preparation population; validation is not wholly passing |
| Animal point surface | 165 features backed by 322 distinct sample IDs | 117 domesticated-core and 48 wild/progenitor-context features; neither is pollen |
| Nordic animal subset | 8 locality features backed by 12 sample IDs | Geographic subset of the animal point surface, not a separate sample census |

All 165 animal features have unique feature IDs, distinct sample IDs,
sample/site/project identity consistent with the point-accountability ledger,
paper DOI, source locator, native chronology text, and explicit dating basis.
Their chronology evidence classes remain separate: 124 direct radiocarbon, 35
historical/recent, three archaeological context, two modeled sample dates,
and one broad-period label. The 165 features use eight project/paper pairs and
ten present source artifacts. The review does not turn a broad or contextual
date into a direct radiocarbon date.

The [foundation validation](../../animal_foundation_validation.json) still
fails its paper-linkage check for **11 PRJNA705960 sample rows**. A separate
[primary-paper review](galician-cattle-paper.md) now identifies the DOI and
reconciles all eleven source-owned BioSample aliases to paper labels, while
retaining the mixed *Bos taurus*/*Bos primigenius* project conflict. The
paper link has not been promoted into the project catalog. Two pig point
features name alternative evidence paths where the supplementary workbook is
present but the named project archive HTML is absent. Their exact feature IDs
and source-path status are in the machine-readable report. A missing alternate
path is recorded as a lineage gap; no substitute path or paper was invented.
The point-accountability ledger passes for its 165 features, but that does
not clear the broader 1,468-row foundation or qualified source review.

Five PRJEB31613 horse points and their nine sample memberships are excluded
from this retained dated-point surface because their source age support was
not qualified. The 245 normalized PRJEB31613 sample rows and original source bytes remain
retained. The preceding 170-feature/331-sample scope is preserved in its
original report revision and precedes the 165-feature scope receipt.

No cross-source association, pollen evidence, or scientific completion is
admitted by this review. Human and animal denominators, source versions,
chronology bases, and publication routes remain distinct.

## Reproduce

From the repository root, write a new result under `artifacts/`:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.dna_scope_review \
  --repository . --output artifacts/jobs/dna-source-scope/reproduction.json
```

Six focused source-scope regressions, strict mypy, and Ruff checks passed. The
producer refuses changed AADR raw digests, duplicate
animal sample identities, missing point accountability, missing chronology
basis, or a point whose source artifact has no present path.

## Cross-project sample ownership candidates

The cross-project ownership reader uses a pinned project roster and a pinned
bundle of its saved sample-master documents. It groups exact nonempty
archive-native sample identifiers reported by more than one project, and
retains each project's stable row identity, literal preferred label, lineage
locator and resolution status. A shared identifier is a review candidate; it
is not a confirmed physical specimen, a biological independence decision or a
distinct-specimen denominator.

For the saved snapshot below, 40 rostered masters contain 1,493 rows and 54
exact shared archive-ID groups comprising 108 project observations. Another
1,087 observations have an ID reported in only one project, and 298 have no
usable singleton native ID. These three categories partition the saved rows;
none counts distinct physical specimens. Compound native-ID fields remain
unresolved. A normalized preferred-label scan instead finds 53 groups; these use different
source fields and are not interchangeable populations. The roster's saved
recovered counts differ from the corresponding masters for PRJEB19970 (15
versus 16), PRJEB44430 (248 versus 264), and PRJEB90261 (73 versus 74).
The reader exposes these discrepancies rather than treating either saved
artifact as a complete biological count. Its hashes bind the supplied bytes;
they do not authenticate upstream custody, establish rights, or resolve the
physical relationships.

```sh
python -m bijux_pollenomics.adna.projects.sample_master.cross_project_ownership data \
  --roster-sha256 1e40668e4541e323049b23ec405fac8db78d7068d22f74a1cab99c44d87dbaac \
  --master-bundle-sha256 0207b260f30758673b08a12c8f0d3e595aca086fcb4d14f1369673d27e0f35d1
```

Each candidate observation retains its source-native identity kind or an
explicit missing, null or unrecognized status, alongside its source lineage.
The account also reconciles saved recovered-count declarations against rows
under the current producer rule that excludes experiment-only identities.
When any row kind is unknown, that comparison is inconclusive. The rule is a
conditional interpretation of the pinned documents; matching numbers do not
establish which historical producer created them or how many distinct animals
they represent. Readers that require an exact output field set must accommodate
the added identity-kind and conditional reconciliation fields.

The bundle digest is SHA-256 over UTF-8 lines, sorted by project accession,
each consisting of the accession, a tab, that master's lowercase SHA-256 and a
newline. The source artifacts, their rights and individual identity decisions
still need their own review.

<!-- scientific-account-route:begin -->
## Scientific verification and limits

Native DNA specimen/publication/chronology scope and unsupported ecological or pollen extension.

**Supported claim.** The retained scope consumer separates AADR v66 annotation accountability from dated animal point evidence at the 1,468-ID epoch.

**Unsupported claim.** Source accountability and dated point membership do not establish genotype-analysis admission, biological taxon truth, pollen evidence, vegetation accuracy or cross-source scientific comparability.

**Actual verification performed.** Two actual ordinary configured producers regenerated this scope report from its six current governed inputs. Independent source comparison confirms 165 unchanged retained point rows and 322 unique sample IDs; exactly five PRJEB31613 points and nine memberships were removed from the historical 170/331 surface. Human-source values are unchanged and all current input hashes/bytes were checked. Native producers returned zero; old tracked-byte checkers refused the correctly changed output. No acquisition, genotype analysis or qualified human source review was performed.

**Remaining input or review.** Eleven Galician foundation paper-link rows, source-owned chronology and biological identity decisions, and qualified scientific/use review remain unresolved. Removal of unqualified-age points does not clear the 1,468-row foundation.

**Cause category.** Distinct dated-point and atlas cohorts with open biological and scientific decisions.

**Consequence.** The current animal atlas accounts for 1,482 normalized source IDs: 335 mapped in 167 locality features and 1,147 explicitly excluded. Keep the historical 165-feature dated-point result with its own input receipt.

**Precise next acceptance route.** Qualify the eleven Galician paper-link rows and each intended chronology or biological use separately. Re-execute this consumer if its governed source inputs change.

**Negative or refused result.** Both human scientific admission and cross-source/pollen admission are false; foundation validation is false.

**Matched denominator.** Retained DNA scope: 51,005 AADR annotation rows and 27,755 Genetic IDs. The historical animal scope uses 1,468 foundation rows and 322 distinct sample IDs in 165 locality features, with eight project/paper pairs and ten point-referenced source artifacts. Its Nordic subset is eight features and 12 IDs.

- [Retained qualification evidence: docs/report/source-relations/dna-scope/report.json](report.json) (SHA-256 `dd88281f34bd1c685b4abda3ba46565c704d9769849d17f83eab97f805ae653d`).

- [Retained qualification evidence: reports/science/animal-entity-capability/README.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-entity-capability/README.md).

- [Canonical scientific account: reports/science/animal-sample-chronology.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-sample-chronology.md).

- [Canonical scientific account: reports/science/animal-entity-capability/README.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/animal-entity-capability/README.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
