# Retained SEAD geochronology uncertainty

The retained `sead-full-evidence-39bfff6a-ce80714e` acquisition contains 87
geochronology rows with distinct native `geochron_id` values. The checked
`tbl_geochronology.json` has SHA-256
`2d702ed777d0a5586e0d8d0c3e5a481516c844029023170797fad0a93920659f`;
`tbl_dating_uncertainty.json` has SHA-256
`c26d76957028ac747fa26b77c0af6d038cbda10ed08599430f1f0f1a97d33503`.
The source-bound regression check joins every non-null uncertainty identifier to
its definition and accounts for the following source fields:

| Source uncertainty | Rows | Source description |
| --- | ---: | --- |
| No identifier | 30 | No linked uncertainty definition |
| `Ca.` | 43 | Approximate, with unspecified or unquantifiable errors |
| `>` | 12 | Youngest possible sample age, often open ended |
| `?` | 2 | Dating is disputable |

Eleven rows lack both reported error values; among the remaining 76 rows,
three report unequal older and younger errors. The bounded projection does not
turn missing errors or `>` limits into closed source-unit intervals. This
account describes native records and source definitions; it does not establish
error units, confidence levels, sample-material provenance, a calibration
curve, or a probability law. A source-unit interval is not a calibrated
calendar interval. These questions remain open for
[#1647](https://github.com/bijux/bijux-pollenomics/issues/1647).
