# Swedish cross-source site comparison

The pinned LandClim II metadata has 84 Swedish sequences; the retained Neotoma prerequisite projection has 77 Swedish candidate sites, 68 with point coordinates. 34 have a same-name published sequence with comparable point coordinates; 16 are within 10 m. These are identity review leads, not admitted cross-source joins.

A later [source-bound correction](nearest-ties.json) identifies six sites with
multiple equal computed nearest leads. In particular, the earlier row ledger's
HOLK selection for Neotoma site 28857 omits equally represented coordinates for
KALV and TRAL. Site 28874 also has a same-name tie between STOR and STORA.
These point labels do not establish common physical sites or
cores; the earlier ledger is retained as evidence of the original comparison.

For Klotjärnen, Neotoma site 13336 is at (16.40472, 61.82125) and altitude 214 m. LandClim II sequence KLO (workbook row 1003) documents a 56 m site radius but is 6.773 km away. The radius cannot be transferred to the Neotoma site from its name.

The workbook defines `siteradius` as metres; the source receipt authenticates the workbook. Site names and coordinates do not establish matching cores, source rights, chronological support or pollen-count denominators. No LRA samples are admitted by this comparison. `site-comparison.csv` retains each source lead and the refusal status.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Native source hierarchy, chronology, units, taxon/count/parameter correspondence and unresolved physical/historical/review acceptance.

**Supported claim.** The generated Swedish site interpretation accurately summarizes the same 77-versus 84 metadata comparison and Klotjärnen refusal.

**Unsupported claim.** The generated prose supplies no second independent identity study or new observations.

**Actual verification performed.** Read REPORT.md against its owning report and row ledger; no site-comparison replay or new distance calculation.

**Remaining input or review.** Physical cores, source rights, selected chronology, count support and basin authority remain unresolved.

**Cause category.** Generated interpretation preserves the owning comparison’s limited estimand.

**Consequence.** The KLO 56 m source radius remains a published metadata value rather than a Neotoma input.

**Precise next acceptance route.** Resolve the source-specific Klotjärnen identity and coordinate conflict before radius transfer or source admission.

**Negative or refused result.** 0 admitted cores or LRA samples; Klotjärnen metadata points differ 6.773 km despite the name.

**Matched denominator.** 1 generated interpretation of 77 candidates/84 sequences; 34 point leads and 16 sub 10 m leads; 0 additional numerical runs.

- [Retained qualification evidence: docs/report/source-relations/neotoma/landclim-site-identity/report.json](report.json) (SHA-256 `9a0b6aee4ead3f8a658b63a279e74c11210bb680c78d538ed83a4b0b4c90f4cf`).

- [Retained qualification evidence: docs/report/source-relations/neotoma/landclim-site-identity/site-comparison.csv](site-comparison.csv) (SHA-256 `104049578ccd4f6fb0e0df869ffa33ed5033bb8a68d5208e019428de7ee43e8c`).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
