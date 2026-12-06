# LandClim model cells in the Nordic map

The retained [machine result](report.json) and [country/window ledger](rows.csv) record a prior source-to-map reconciliation; they have not been regenerated for the current projection. Their 2,515-feature result, 100 country/window slices, and 73,696 numeric and 14,429 null estimate/SE pairs describe that prior capture.

A current check of all six published Nordic map shards found 2,510 matching features and five that differ from the current source projection. For grid/window 1038/350–700 BP, 1091/700–1200 BP, 1344/5200–5700 BP, 1295/6200–6700 BP and 1336/350–700 BP, the published nodes retain 47 zero-valued mean/standard-error pairs while the current projection withholds those pairs as null. Their geometries match. The current lineage producer refuses `Published LandClim feature membership differs`; the retained report is not evidence that the present map has passed that check.

The comparison used the normalized source SHA-256 `2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e`, the published map SHA-256 `cbc86c7c069eafe963f347aafbb0f196f823b10dbdffa6696ff3c08cb77ad89d`, and the shard asset manifest SHA-256 `925faff2988d8e0fb8f8e297dbe3b2ff4b9a258062ec1bc71158d46bc965e542`; the manifest binds the six shard bytes. The current projection and source identities were checked at repository commit `afee9bf0c627843d993e95d2cceba0c31d6748e4`.

The prior result checked the map's window and country selector and GeoJSON serializer bindings; it did not itself execute a browser download. The model is the published PANGAEA 937075 REVEALS reconstruction, expressed as percentage cover. ET, ST and OL remain source land-cover types; AL is a source plant functional type within OL, not another disjoint land-cover class. The 25 BP windows are model windows, not physical pollen sample ages.

The source archive has 75 stable `lonDD`/`latDD` centers in each of its 25 mean files. All 1,875 normalized LandClim II polygons are exactly one-degree squares around those centers. [PANGAEA's geocode policy](https://wiki.pangaea.de/wiki/Geocode) defines geographic longitude/latitude as WGS84 decimal degrees, and [RFC 7946](https://www.rfc-editor.org/rfc/rfc7946#section-4) gives GeoJSON longitude/latitude the corresponding CRS84 semantics. This is our source-to-derived-coordinate interpretation; the archive CSV and normalized GeoJSON carry no file-level CRS declaration, and the source provides centers rather than historical polygon rings. The 79 Rootsi matches are metadata candidates; their exact grid/window contribution and historical input identity are unresolved. The reviewed Swedish Neotoma same-name leads have zero admitted physical site identities. SEAD records are context, with no source-to-model-cell contributor identity established here. None of these overlaps is independent vegetation corroboration or measured vegetation truth.

We separately [executed the browser download](../browser-export/README.md) for Denmark and Sweden at 0–100 BP. That bounded check reconciles all 32 downloaded cells and every estimate/standard-error pair to this lineage.

Replay from the repository root with the development environment:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .venv/bin/python -m bijux_pollenomics_dev.source_completion.landclim_map_export_lineage \
  --repository . --output artifacts/jobs/landclim-map-export-lineage/check
cmp artifacts/jobs/landclim-map-export-lineage/check/report.json docs/report/source-relations/landclim/map-export-lineage/report.json
cmp artifacts/jobs/landclim-map-export-lineage/check/rows.csv docs/report/source-relations/landclim/map-export-lineage/rows.csv
```

The output destination must not already exist. With the current map and projection, the producer refuses the five-feature membership difference before producing a report. Resolving it requires a qualified map rebuild and renewed lineage and browser checks; do not replace the retained capture or treat it as current verification.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Author/source lineage, transformations and distinct modeled products; chronology and historical run admission remain separate.

**Supported claim.** The retained lineage and row ledger document a prior source-to-static reconciliation; a current check found 2,510 matching published features.

**Unsupported claim.** The retained capture does not establish current full-map parity, raw pollen contributors, independent vegetation truth, explicit source polygon CRS or a fresh browser download.

**Actual verification performed.** Compared the current projection with all six published LandClim shards and ran the lineage producer, which refused the five-feature membership difference; no model rerun.

**Remaining input or review.** A qualified map rebuild and renewed lineage and browser checks are needed; exact grid/window contributors and source-core identities remain separate.

**Cause category.** Derived modeled context and incomplete contributor/geometry authority.

**Consequence.** LandClim estimates/SE remain context-only and cannot certify Rootsi/Neotoma predictions independently.

**Precise next acceptance route.** Rebuild the map from qualified sources, then verify current lineage and browser behavior; separately recover authentic core-to-grid/window contributions and qualify geometry/use.

**Negative or refused result.** Five features retain zero values where the current projection requires null; the current lineage producer refuses. The 79 Rootsi candidates lack resolved contributor identity and 0 Swedish same-name physical identities are admitted.

**Matched denominator.** Current check: 2,510 matching features and five differing features out of 2,515. The prior ledger reports LandClim II 1,875 cell-windows and 73,696 numeric/14,429 null pairs across 100 country-window slices.

- [Retained qualification evidence: docs/report/source-relations/landclim/map-export-lineage/report.json](report.json) (SHA-256 `2e2248847a419a3849648514f2f5578c18afda61a6586b35b9e49de4ac3b5539`).

- [Retained qualification evidence: docs/report/source-relations/landclim/map-export-lineage/rows.csv](rows.csv) (SHA-256 `fefa4a3a3462e1d9cdf36109ebb3b53e01fc44843206b2ae3ccc07ea8acfa5e5`).

- [Canonical scientific account: reports/science/publication-correspondence.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence.md).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
