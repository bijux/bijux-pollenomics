# Swedish source-use decisions

Source availability, permission to analyse a record and permission to publish a result are separate decisions. The source-use matrix records metadata, counts, chronology, derived cover, maps, coordinates and exports independently. An unknown decision remains ungranted; a registered sample or a preliminary screen result does not establish LRA admission.

The [Neotoma data-use policy](https://www.neotomadb.org/data/data-use-and-embargo-policy) states that data publicly available through Neotoma are provided under CC BY 4.0. Attribution must identify Neotoma, the relevant constituent database, original investigators and publications, and dataset DOIs. Publication must retain the licence and indicate changes. Source-specific protections, third-party inputs and community governance remain relevant. Published licence authority is distinct from an independently reviewed scientific decision.

The retained 26 December 2026 policy and public-response review identified 102 European Pollen Database datasets whose current publicly returned native sample IDs and observation values match the identified retained Neotoma snapshot. The internal count-observation route is limited to each matched source. Four retained datasets, 53969, 53970, 54004 and 54005, returned empty current metadata and download responses and remain unresolved; this does not identify why the responses were empty. The retained 106-dataset register has 5,926 samples; the four unresolved sources contain 214 sample records. These are source identities, not necessarily independent physical samples.

The published licence assessment does not authenticate the historical HTTP acquisition or the captured network response. The producer binds captured policy, response and source bytes to their declared digests; the person running it must obtain and independently pin the current HTTPS capture. Changes in the source, policy or capture require reassessment. Source correspondence checks read retained custody material before the analytical callback. The separate private count-balance purpose requires a derivative and internal-export licence for every included matched source, retains attribution requirements and refuses any unqualified component. Neither route infers permission for PANGAEA-only data, coordinates, public exports or scientific admission. A separate chronology-use route checks selected sample age arrays, unit models and controls, and collection dates against the current public response before internal analysis and private derivative export. Its retained review matched 95 selected samples in 38 datasets and refused two currently unavailable sources. A distinct request matched all 135 selected Ageröds sample age arrays. Neither request selects or validates a chronology; unselected age fields are outside its scope.

The DOI record inspected for dataset 44727 includes a Local Contexts Open to Collaborate notice. The notice describes an institutional commitment to collaboration and care for Indigenous collections and data; it is neither a statement of prohibition nor evidence of community consent. Other DOI-specific notices have not all been reviewed. Actual attribution and relevant community-governance conditions require assessment for each proposed use.

## Private products and reproduction

The private review bundle contains `use-matrix.csv`, `public-export-test.json`, `source-authorities.json`, unsent access-request drafts and controlled status-card examples. It is written to an absent directory beneath `artifacts/`, with private file permissions. The matrix credits only exact matched source licences for internal analysis of counts; other cells remain ungranted. The public-card leak test uses synthetic inputs and covers only its named CSV, SVG, text, map and embedded-data surfaces. It does not certify other exporters or create permission to publish a regional figure.

With the source-register extra installed, set `RAW_ROOT`, `NORMALIZED_ROOT`, `REGISTER`, `REGISTER_SHA`, `POLICY`, `CAPTURE`, `CAPTURE_SHA`, `RESPONSES`, `SOURCE_REPORT`, `SOURCE_REPORT_SHA`, `METADATA_MANIFEST`, `METADATA_MANIFEST_SHA` and `METADATA_DIR` to the separately retained and identified inputs. From the repository root:

```sh
uv run --frozen --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.swedish_source_use.delivery \
  --repository . --output artifacts/swedish-source-use/review \
  --raw-root "$RAW_ROOT" --normalized-root "$NORMALIZED_ROOT" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA" \
  --policy "$POLICY" --capture "$CAPTURE" --capture-sha256 "$CAPTURE_SHA" --responses "$RESPONSES" \
  --source-report "$SOURCE_REPORT" --source-report-sha256 "$SOURCE_REPORT_SHA" \
  --metadata-manifest "$METADATA_MANIFEST" --metadata-manifest-sha256 "$METADATA_MANIFEST_SHA" --metadata-dir "$METADATA_DIR"
```

Create the parent output directory under `artifacts/` before running. The manifest records the command, source identities, support counts and output hashes; Git HEAD is not an attestation of the executing code or of a clean checkout. The ADRAN, GARASEL and LEVEANIE requests are drafts only. Their source-reported creators are candidate contacts, not verified current custodians; no messages are sent. The drafts preserve GARASEL's recorded prior numeric processing and LEVEANIE's possible same-name processing without asserting physical-core identity.
