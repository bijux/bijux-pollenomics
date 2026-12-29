# Conditional Swedish local-operator comparison

This account describes a previously exposed, two-taxon Bökesjön source-point case and a private numerical comparison. It is a calculation correspondence check, not an independent validation of historical vegetation or a national reconstruction. Its source and background rosters, chronology, incomplete pollen panel and assumed terrestrial geometry do not establish scientific admission.

The case retains its historical point-only selection. Two regional source points have negative younger bounds and are refused by the current comparable-age policy. The private result records that smaller comparable roster separately; it does not silently substitute that roster into the historical background calculation or call the original point-only set admitted. The constrained-looking clip and closure is a separate conditioning rule, not proof that an infeasible signed solution is valid. Both signed and conditioned forward predictions and residuals are reported.

## Source use and reference

The internal computation requires the exact three source datasets, current-public correspondence, the retained Neotoma policy and separate count, chronology and metadata authority, including joint derivative use. The private result retains the source identities and licence conditions. Attribution is required; this internal permission is not a grant to publish the result, precise locations or source records. The corresponding Neotoma/European Pollen Database records have the dataset identifiers and DOI information in the retained authority inputs. The source-use reader explains the [decision boundary](../../source-relations/neotoma/swedish-source-use/README.md).

The exact rational affine calculation is separately implemented on the same frozen factors and assumptions. Where R is available, a second replay invokes `lov` from the pinned, GPL-licensed DISQOVER 0.9.14 archive. The maintained Python function is source-compatible with that upstream R parent; this is not independent code ancestry. The R wrapper supplies effective weights `n/(a/PPE)` and background `sr=lambda*c/a`; its conditioning and forward diagnostics are shared wrapper calculations. Only inputs are passed to R, but the historical case and outcomes were already exposed, so no independent human blinding is claimed. The [upstream R source identity](../../method-certification/disqover-source-identity/README.md) and [original R reference](../../method-certification/original-r-reference/README.md) describe their separate evidence and licence.

Theuerkauf and Couwenberg's 2024 [LOVE paper account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/loveoptim-paper.md) concerns artificial ponds and a simulated landscape. That experiment, the later DISQOVER package example and this conditional Swedish case are distinct. Matching the Gaussian-plume and Lagrangian stochastic dispersal models or the original paper's simulated landscape is not established; the upstream equation replay does not imply such equivalence.

## Private reproduction

With the repository's locked developer and LRA dependencies installed, set `RAW_ROOT`, `NORMALIZED_ROOT`, `NEOTOMA_POLICY`, `PUBLIC_CAPTURE`, `PUBLIC_CAPTURE_SHA256` and `PUBLIC_RESPONSES` to the retained, authorized inputs. Choose an absent destination below this checkout's `artifacts/`:

```sh
uv run --package bijux-pollenomics-dev --extra source-register python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison.comparison \
  --repository . --raw-root "$RAW_ROOT" --normalized-root "$NORMALIZED_ROOT" \
  --policy "$NEOTOMA_POLICY" --capture-receipt "$PUBLIC_CAPTURE" \
  --trusted-capture-sha256 "$PUBLIC_CAPTURE_SHA256" --public-responses "$PUBLIC_RESPONSES" \
  --output artifacts/swedish-local-operator-comparison
```

The publisher writes a new private directory. It records source-use authorities, conditions, source and selected-owner hashes, the Git checkout revision and numerical outputs. Git HEAD and file hashes identify observed inputs; they do not independently attest original acquisition, the execution environment or a clean checkout. The source custody validators parse retained inputs before the analytical callback. If Rscript is unavailable or its run fails, the R replay is explicitly unavailable or refused; that state is not counted as agreement. The command has no reviewer-decision input and is appropriate only when no applicable reviewer decisions exist. When decisions exist, use the programmatic source-use boundary with its verifier so explicit denials are considered before computation.
