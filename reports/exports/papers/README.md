# Standalone main-paper accounts

These A4 PDFs preserve the canonical [main-paper accounts](../../science/paper-accounts.md):
assumptions, worked findings, original versus repository results, tables,
diagrams, citations, unresolved causes and reproduction/source-request routes.
They can be read without opening the repository or website. Opening linked
underlying evidence requires network access or a separately supplied source
copy; restricted raw source packets are not embedded.

| Paper | Standalone PDF |
| --- | --- |
| Githumbi et al. (2022), LandClim II | [Regional reconstruction](landclim-regional-reconstruction.pdf) |
| Theuerkauf and Couwenberg (2024) | [LOVE and LOVEoptim](love-optimized-local-inference.pdf) |
| Sugita (2007a) | [REVEALS theory](regional-reveals-theory.pdf) |
| Sugita (2007b) | [LOVE theory](local-love-theory.pdf) |
| Hellman et al. (2008a) | [Regional validation](southern-sweden-regional-validation.pdf) |
| Hellman et al. (2008b) | [Sampling and parameters](southern-sweden-sampling-design.pdf) |
| Gaillard et al. (2010) | [Southern Swedish figure comparison](southern-sweden-validation-synthesis.pdf) |
| Cui et al. (2014) | [Småland maps](smaland-historical-map-reference.pdf) |
| Tabares et al. (2021) | [Namibian observations](namibia-modern-pollen-vegetation-reference.pdf) |

The [manifest](manifest.json) binds each PDF to its canonical source and
committed renderer, compiler versions, deterministic clock and build receipts.
The [layout record](visual-review.json) records model inspection of every page,
font embedding, representative Unicode, extractable text order and citations.
The library contains **nine PDFs and 56 pages**. Every paper includes its
nine-field scientific verification and limits account. The five Sugita, Hellman
and Namibia exports reflect their supplied full primary sources; their **30
pages** were individually inspected after native text, font, citation and
physical-bounds checks. Three other PDFs retain their exact historical bytes,
source/producer/build identities and page-review records. Three inherited
historical source/receipt identities are now explicit in the manifest because
the shared inventory has changed.

The first Hellman regional export compiled successfully but lost the
“at least” symbol in its selected font. That layout-refused candidate and
its diagnostics remain under `artifacts/raa-reconciliation/paper-exports/`.
Only the separately committed wording repair was rebuilt; no numerical or
scientific finding changed. The other four updated candidates retain source
revision `84a0f2bec7906a247573a2b73c111b752ec17491`; Hellman regional uses
`133447b8ae71754d9799355b9c6af48f2fa74711`. All accepted pages are readable
without clipping or missing glyphs. Per-paper records identify the actual
source, producer and receipt. These PDFs are untagged;
this review does not establish assistive-technology accessibility, actual
colleague comprehension or qualified scientific approval.

Repository citations use full commit-pinned GitHub URLs; primary DOI citations
remain direct. Local path resolution and PDF annotations are checked. Online
availability of the newly committed repository pages remains unverified.
Full main-paper receipt and missing original numerical/scientific inputs retain
the separate statuses in the canonical reports; a portable export cannot
strengthen scientific acceptance.

Run `python3 reports/exports/papers/verify.py` from the repository root to
reconcile inventory, source revisions, producer hashes, retained PDFs and
page-review identities. `python3 reports/verify.py` includes that check.
The producer check reads the exact historical renderer revision declared by
each export, including separately rebuilt papers. A later renderer revision
does not change an already reviewed PDF's provenance. Current canonical report
text, retained PDF bytes and page-review identities must still match.
Changes to a canonical account invalidate its PDF until it is rebuilt and
reviewed; changes to source admission require the owning scientific review too.

To rebuild the retained candidate, use the producer/source revision recorded
in the manifest, the locked `reports` extra and the fonts/toolchain described
in the [renderer instructions](../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/reader_reports/README.md).
From that repository checkout, write to an absent artifacts directory:

```sh
SOURCE_DATE_EPOCH=1790812800 PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B -m bijux_pollenomics_dev.reader_reports \
  --repository . --inventory reports/science/paper-accounts.csv \
  --paper-id regional-reveals-theory \
  --output artifacts/jobs/regional-reveals-paper-pdf-replay
```

Select one `--paper-id` from the manifest and its actual source revision; the
command checks the whole committed inventory but builds only that paper. Keep
the source revision fixed to reproduce its URL annotations. A later
revision can contain identical report text but produce different PDF bytes
because the commit-pinned links differ. Font/compiler changes also require
new layout verification. Retain only accepted PDFs and their reviewed
manifest; build intermediates stay under `artifacts/`.

The two southern-Swedish Hellman accounts were re-exported from committed source
on 6 November 2026 to include the already recorded correspondence-status
paragraphs. Their individual manifest and page-review rows retain the exact
source, producer and build receipt; all ten new pages passed font/text-bound
checks and model layout inspection. The other seven paper exports keep their
existing records and bytes. This publication repair does not qualify original
study reproduction, human comprehension or tagged accessibility.

The LandClim account was separately re-exported from its current committed
Markdown after its conditional joint-covariance findings changed and its
existing conditional BOKE/KRAG LOVE calculations were distinguished from
source/physical qualification and independent vegetation accuracy. All twelve
new pages passed source, font, text-bounds, citation and visual checks; the
other eight PDFs keep their existing export and review epochs. Citation
lookup proves exact Git revision/path existence without opening linked raw
payloads. It does not verify their contents or online availability. Developer
lint now refuses stale canonical Markdown bindings before its Python checks;
the full paper verifier remains authoritative for the PDF and provenance.

The LandClim paper was subsequently re-exported to correct the published
inventory replay's predecessor-receipt argument. Its twelve pages were inspected
with text bounds, font embedding and citation checks. This corrects the replay
route; it does not establish historical production or independent validation.

The Hellman regional account was re-exported after its published cereal-reference
contrast was added. The five pages were inspected with their text, fonts, links
and bounds; the source paper and datasets are not included. The exported contrast
remains a description of the published reference, not a validation of repository
predictions or scientific acceptance.

The REVEALS and LandClim accounts were re-exported after their example residuals
were reconciled and the REVEALS account added a conditional scalar equation check.
All 17 affected pages were inspected with their text, fonts, links and bounds;
these exports do not establish original simulation replay or scientific acceptance.

The LOVEoptim account was re-exported after adding the paired-draw conditioning
comparison. Its six pages were inspected, and the wrapped command links to the
copyable canonical Markdown source. All fonts are embedded; one math font lacks
a Unicode map. The two-draw comparison remains a fixture calculation, not a
conditioned R replay or ecological validation.

The REVEALS account was re-exported after its calculation, published theory,
historical production and measured-vegetation evidence were listed separately.
All five pages were inspected. The source-specific table check preserves those
roles; it does not establish missing evidence or assess every claim in the paper.

The Namibia account was re-exported to clarify the scope of the T1–T5 imagery
dates. All ten pages were inspected; realized masks and per-site dates remain
unavailable. This correction does not establish a Nordic validation result.

The two Hellman accounts were re-exported to clarify the recorded source
correspondence. All ten pages were inspected; original input packets and a
matched independent validation remain unavailable.
