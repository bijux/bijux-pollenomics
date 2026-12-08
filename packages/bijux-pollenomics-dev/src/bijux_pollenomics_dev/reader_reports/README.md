# Canonical paper PDF exports

This maintainer command converts the reports named in
`reports/science/paper-accounts.csv` to standalone A4 PDFs. The canonical
Markdown reports remain the editorial authority. Conversion preserves their
text, tables, citations and the declared flowchart grammar; it refuses
unsupported markup instead of dropping it.

Tables use conservative measured height limits because a table row cannot
split across pages. A long cell or heading may be refused even if a particular
layout could fit it; shorten or split the source table and export again. The
export also refuses horizontal overfull-box warnings emitted by XeLaTeX. These
checks do not establish that every possible clipping case is detected.

Install the developer package's `reports` extra, or use the repository's
locked development environment. External prerequisites are `latexmk`,
XeLaTeX and Graphviz `dot`, with the static STIX Two Text OpenType files
`STIXTwoText-Regular.otf`, `STIXTwoText-Bold.otf`,
`STIXTwoText-Italic.otf` and `STIXTwoText-BoldItalic.otf` discoverable
by TeX, plus Arial and Menlo fonts available to the TeX installation.
The template selects each real text face explicitly; a variable system-family
name does not establish that XeTeX found its bold face. Builds embed the selected font subsets. The report
renderer uses these named fonts rather than claiming identical layout across
unqualified systems; the receipt records compiler versions.

From the repository root, choose an output directory that does not exist:

```sh
SOURCE_DATE_EPOCH=1790812800 PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -m bijux_pollenomics_dev.reader_reports \
  --repository . --inventory reports/science/paper-accounts.csv \
  --output artifacts/jobs/paper-pdf-export
```

For the LandClim paper, add `--paper-id landclim-regional-reconstruction
--include-landclim-evidence` to place a bounded reviewer supplement beside
the PDF. Its `README.md` and `verify.py` travel with the source-token table,
canonical trajectory data and existing fixed-support SVG. The verifier checks
the eight-cell contrast and plotted southern-panel points without the archive
mirror. It checks retained outputs, not the historical input reconstruction or
a fresh rendering; the packet records the source attribution and limitations.

To check rebuilt files instead of the retained copies, supply all three options:
`--landclim-study`, `--landclim-figures`, and `--landclim-indicators`, each
pointing to the corresponding output directory. Relative paths are resolved
from the command's working directory. The supplied trajectories and SVG must
match the existing pinned evidence byte for byte; the source-token table and
canonical Git revision checks remain in force. This establishes correspondence
with the retained packet, not an independently authenticated fresh run.

When those three directories are selected, `--landclim-source-tokens` may also
name a source-token CSV produced into a new artifact file:

```sh
(set -C; python -B -m bijux_pollenomics_dev.landscape_history.landclim.paired_source_evidence \
  --repository . > artifacts/landclim-source-tokens.csv)
```

The file must match the existing source-token hash exactly; the canonical
source and revision checks still run. The matching hash does not authenticate
the file's origin. Without this option the supplement reads the tracked table.

The inventory and all canonical reports must match the identified committed
revision. `--paper-id` selects one paper while still checking the complete
inventory. Local citation targets are resolved inside the repository and
converted to commit-pinned GitHub URLs. The command validates exact revision
and path existence from Git metadata, refusing symlinks and submodules without
opening linked evidence payloads. This establishes neither source contents nor
remote availability. Publisher and DOI
URLs remain direct. Offline reading includes the complete report and diagrams;
linked raw evidence requires a separate copy or network access.

Developer lint first checks all nine canonical Markdown bindings against the
retained export manifest. This read-only check requires no PDF compiler and
does not open raw evidence or PDF files:

```sh
python -B -m bijux_pollenomics_dev.reader_reports --repository . \
  --inventory reports/science/paper-accounts.csv --check-retained-sources
```

A changed canonical report must have a newly rendered and qualified export;
the complete paper verifier still checks the retained PDF and its provenance.

Every export has a receipt recording source, producer, TeX, diagram and PDF
hashes, tool versions and the deterministic clock. Logs and intermediate files
stay beside each PDF under `artifacts/`. Diagram compilation is limited to 25
seconds and each report's LaTeX compilation to 180 seconds. There are no
automatic retries. A timeout or compile error refuses that export; inspect its
log, correct the owned source or environment, and rerun into a new directory.

Build success does not promote a PDF. Inspect every page, font embedding,
text extraction and citations against the receipt before retaining an export
under `reports/exports/papers/`. PDFs are currently untagged; text extraction
and model layout review do not establish assistive-technology accessibility
or actual reader comprehension. Source permissions, missing scientific inputs
and qualified review retain the statuses stated in the canonical reports.
