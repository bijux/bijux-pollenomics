# Swedish depositional context inventory

This inventory keeps source environments separate from receptor-model eligibility. It retains every collection unit in the [frozen Neotoma register](../../source-relations/neotoma/swedish-source-register/README.md) and every Swedish publication row in the [publication bridge](../../source-relations/landclim/swedish-publication-bridge/README.md). These partitions are not a matched set of physical basins.

The retained Neotoma frame has 104 collection units and 5,926 registered sample rows: 61 units have lake labels, 28 bog labels, seven mire, three fen, one marsh, one drained lake and three unknown labels. The three unassigned source sites remain in this frame. Registered rows are not admitted pollen counts; owner reconciliation does not authenticate original acquisition or establish source rights.

The Swedish LandClim II metadata retains all 84 sequence rows: 37 lake, 40 bog and seven lake/bog. Their sample totals are publication claims, recorded separately from Neotoma sample rows. No name or coordinate match merges these populations. The two LandClim I workbooks each retain 81 Swedish source rows across five explicitly labelled context windows, including blanks. Their 405 context cells per workbook are repeated source representations, not 810 independent sequences. The Marquer workbook retains its native `Basin type` field: the 35 Swedish rows comprise 18 lake, 16 bog and one Bog/Lake label. The mixed label remains unresolved as a historical regime and receives no lake radius.

## Interpretation and limits

Lake and bog labels select separate review routes. Drained and mixed labels require dated regimes; fen, marsh and mire require their own wetland interpretation. Unknown or compound labels remain unresolved. LandClim I `L` and `B` symbols retain their original window labels and cell locators, including changes between windows. Other labels are not assigned a historical period. A source window is not independent validation of a dated environmental transition.

Every row remains in the source inventory. No row receives an admitted lake radius, qualified footprint or scientific model from its environment label. A raised bog retains its registered sample support without receiving a lake radius. Water depth, collection type, a nearby lake and a present-day polygon do not establish a historical receptor. Separate physical identity, dated context, geometry, chronology, taxonomy and model-input review remain necessary.

## Private products and reproduction

The producer writes `basin-roles.csv`, `context-matrix.csv`, `context-matrix.svg`, `context-review.html` and a hash manifest into a new private directory beneath ignored repository artifacts. The matrix keeps source partitions and periods distinct. Nullable literal-context and source-period cells use JSON spelling in CSV so `null` and an empty string remain distinguishable. The manifest records the command, repository revision and identified inputs. Hashes establish byte identity, not source truth or publication permission.

Restore the governed Neotoma raw and relational authorities under their normal repository paths. Set `REGISTER_PATH` and `REGISTER_SHA` to the verified register, and `PUBLICATION_BRIDGE` and `BRIDGE_SHA` to the verified bridge directory and its manifest hash. The bridge must retain native header cells; a count-only or older derivative is insufficient. From the repository root:

```sh
export UV_PROJECT_ENVIRONMENT="$PWD/artifacts/depositional-context-python"
export UV_CACHE_DIR="$PWD/artifacts/uv-cache"
uv sync --frozen --package bijux-pollenomics-dev --extra source-register --no-default-groups --python 3.11
uv run --no-sync python -m bijux_pollenomics_dev.source_completion.depositional_context.products \
  --repository . --register "$REGISTER_PATH" --register-sha256 "$REGISTER_SHA" \
  --publication-bridge "$PUBLICATION_BRIDGE" --bridge-manifest-sha256 "$BRIDGE_SHA" \
  --output artifacts/swedish-depositional-context
```

The source reader checks native Neotoma authority and selected ownership, exact register and bridge identities, sample-to-unit ownership and complete selected-unit membership. Publication window headers and symbols remain source-qualified metadata. Outputs use restricted permissions and refuse replacement; a failed write may leave private evidence requiring inspection. Rechecking source bytes does not provide an atomic observation of concurrent source writers. Keep inputs stable during generation and review source-use rights before sharing any product.
