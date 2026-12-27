# Ancestry of Swedish pollen and land-use comparisons

[Comparison and window account](account.json) records documented shared inputs,
unknown ancestry, source identities and the evidence needed to resolve them.
It contains source metadata only: it does not reproduce OpenLand slice values,
private archive members or pollen records. These are European source families
with possible Swedish use, not a national Swedish comparison.

[Githumbi et al. (2022)](https://doi.org/10.3389/fevo.2022.795794) describe
OpenLand as a spatial statistical model using pollen-derived REVEALS estimates
and a standard KK10 land-use covariate, alongside coordinates and elevation.
Comparing that modeled output with either of its study-described inputs is
therefore not independent validation. The paper attributes KK10's population
drivers to McEvedy and Jones back to 3,000 BP and Lemmen earlier in the
Holocene. Their exact input tables and whether a retained HYDE release reused
them remain unverified. Correlation or a shared place name cannot establish
independence, dependence of particular observations, or a causal land-use
change.

The [OpenLand intake](../../../../docs/report/source-relations/openland-intake/README.md)
identifies 25 modeled slices against pinned upstream Git metadata and gives their
source windows. The account lists the 25 labels and declared window bounds, but
not their member values. It records the study-level KK10 description for each;
it does **not** establish the exact covariate file, processing, or temporal
extension for any individual slice. In particular the 0–100 BP slice cannot
be assumed to use a verified continuation of the original KK10 scenario. The
one-degree spatial description has no qualified CRS in this intake. Source
members remain private-source-review only; this account does not change that
decision or their redistribution terms.

The paper cites [PANGAEA 931856](https://doi.org/10.1594/PANGAEA.931856)
for REVEALS inputs. The retained [DOI lineage](../../../../docs/report/source-relations/openland-intake/doi-lineage.md)
records its successor, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
but not a matching input-row join. The predecessor has restricted access and
unknown licence terms; the successor's CC BY 4.0 does not transfer rights to
OpenLand or establish identical pollen observations. OpenLand versus the
successor remains **unresolved**, rather than a demonstrated independent
reference or a claimed match of specific rows.

The [HYDE source account](../../hyde-cropland-source-account.md) leaves the
release-specific input inventory, rights, historical calendar and physical
comparison support unresolved. A comparison of the local KK10 candidate and
retained HYDE is therefore unresolved for shared demographic priors; the [Uppåkra archaeological article](../../uppakra-landscape-source.md) is a named
contextual source whose possible use in HYDE calibration remains unresolved.
Its archaeological records are not pollen measurements, and permission to
redistribute its PDF or figures is not established. The locally fingerprinted PANGAEA 871369 native KK10 release
has not been linked to the paper's slice-specific covariate. A missing source
relation is never treated as proof that a reference is independent. These
comparisons remain descriptive or unavailable under their separate source-use
rules.

The two dependent controls use the documented study input relations. A separate
synthetic test exercises a genuinely disconnected, explicitly reviewed
reference and another inserts an indirect shared input through an alias. The
former is only disjoint under its declared complete graph; it is not proof of
statistical independence. The retained empirical source graph is incomplete
and does not clear any new independent comparison. Existing source results have
already been examined; no untouched holdout is established by this account.
A restricted source or unqualified derivative is not released by a successful
lineage check. Each comparison records its common place and time support as
unestablished; the source-level window labels are not matched-area evidence.

The maintained [pollen and land-use comparison](../../swedish-landscape-history/land-use-comparison/README.md) consumes these ancestry dispositions for its 650 published LandClim grid-window requests. Each row retains its source location, window, pollen availability and separately withheld LandClim-to-KK10 and LandClim-to-HYDE validation statuses. No model comparison is admitted merely by a lineage check; physical and temporal support must also be qualified. The comparison has zero verified untouched validation rows within this frame because neither preregistered untouched selection nor a matched model panel has been established. Actual prior exposure is unknown; this does not assert that every row was used to train a model. The existing [Swedish pollen-model lineage](../../../../docs/report/countries/sweden/pollen-model-lineage/README.md) addresses Neotoma versus LandClim reuse separately. No OpenLand member or HYDE source is released or incorporated into a numerical comparison here.

The account also retains explicitly synthetic controls for unmatched successor and unknown predecessor pollen identities, shared population and archaeological aliases, a post-exposure threshold change, and a common elevation-like driver. These establish only the behavior of the declared controls. The real source rows, matched demographic and archaeological accessions, independent spatial blocks and unexposed reference remain unresolved. No raw agreement, residual or fitted model is presented as causal evidence.

The conditional KK10-ablation experiment has not been run. Reproduction requires the source-bound covariate and any extension for each OpenLand slice, verified removal through its transformations and caches, permitted fitting inputs and executable configuration, and a prespecified held-out regional design. The current account therefore estimates neither KK10 influence nor predictive improvement.

Regenerate the account from a complete checkout and locked development
installation:

```sh
uv sync --locked --group dev
uv run python -m bijux_pollenomics_dev.source_completion.land_use.ancestry.publication \
  --repository . --destination artifacts/swedish-land-use-lineage
```

The command reads the maintained source metadata and does not open OpenLand
member files. It refuses changed source dispositions, missing or repeated slice
identities and mixed-checkout owner modules. Its source hashes establish the
retained bytes, not fresh provider acquisition or original input-row custody.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The cited OpenLand study describes REVEALS and standard KK10 as model inputs; the retained metadata enumerate 25 modeled windows and record a DOI succession.

**Unsupported claim.** DOI succession does not prove source-row identity; neither modeled agreement nor a declared disjoint graph establishes independent vegetation truth or human causation.

**Actual verification performed.** The maintained intake disposition, window roster and DOI relation were checked alongside synthetic shared-parent, disconnected-reference, unknown-ancestry and cycle controls.

**Remaining input or review.** Slice-level KK10 construction, exact REVEALS rows, native source editions, HYDE demographic inputs, archaeological source reuse and derivative permissions remain unresolved. Resolver: source and data-use custodians. Reopen when: exact input and use records are qualified for the intended comparison.

**Cause category.** data|assumption|access/rights|qualified review

**Consequence.** Parent-derived comparisons cannot serve as independent validation; unknown ancestry remains unresolved rather than cleared.

**Precise next acceptance route.** Bind the original OpenLand REVEALS and KK10 inputs per window, obtain HYDE and archaeological source inventories, and review permissions and common spatial-temporal support before comparison.

**Negative or refused result.** No OpenLand member is admitted for public export or as an independent benchmark by this account; no new independent empirical reference is cleared.

**Matched denominator.** The public metadata account covers 25 modeled-window labels and eight declared source comparisons, not all European or Swedish source records.

Retained evidence: [lineage account](account.json), [OpenLand intake](../../../../docs/report/source-relations/openland-intake/README.md), [HYDE source account](../../hyde-cropland-source-account.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
