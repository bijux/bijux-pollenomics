# Land-use scenarios and shared evidence

This inventory covers the retained original KK10 scenario and the candidate HYDE source for the Swedish landscape comparison. It is not a catalogue of all historical land-use models. The retained evidence does not establish an ensemble probability law or independent replication. Scenario differences, where qualified, are therefore reported as **scenario sensitivity**, not sampling uncertainty.

| Candidate | Retained identity and support | Generation ancestry and category | Comparison status |
| --- | --- | --- | --- |
| Original KK10 | Kaplan and Krumhardt (2011), [PANGAEA 871369](https://doi.org/10.1594/PANGAEA.871369), CC BY 3.0. The inspected local file has SHA-256 `88f1fc02479286df18cc5eb9273bcd335120ebe4714a8f6ce77aa22665ee6bef`; this is a local fingerprint, not publisher authentication. The native grid has five-arcminute cells and annual point labels 8000–100 BP, relative to 1950. | One deterministic preindustrial anthropogenic land-cover change scenario. Its `land_use` means fraction of the whole grid cell under any land use. Study-described KK10 demographic drivers include McEvedy and Jones (1978) back to 3000 BP and Lemmen (2009) for the earlier Holocene; the exact input tables and their relationship to this retained native file are unresolved. The receipt does not establish the full generation-input lineage or its relationship to the retained pollen product. Six distinct variants cannot be inferred from this file. | Native source evidence is retained, but common terrestrial area, time-interval semantics and an ecological crosswalk are not qualified. |
| HYDE | No exact source edition, native country-code geometry or permissions is admitted for this comparison. | Scenario versions, inputs and category meanings for the target comparison remain unresolved. | No HYDE value or probability weight is admitted. |
| Pollen-derived target | Fyfe and colleagues (2021), LandClimII, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0. Published regional grid windows are a modeled vegetation product, not raw independent pollen samples. | OL and AL represent vegetation cover in percent; AL is a component of OL. Exact shared ancestry with the retained KK10 inputs remains unresolved. | The retained ledger has 650 requested grid-window rows and zero qualified multisource comparisons. No numerical land-use versus pollen difference is justified. |

The KK10 [native receipt and support description](../kk10-native/README.md) document the bounded source and its local fingerprint. The [comparison ledger](../land-use-comparison/README.md) retains source identities, 650 requested rows, point-label support, losses and explicit missing qualifications. In particular, a complete set of point labels does not establish an interval mean; source fill is not a water mask. Both an ecological category mapping and matched spatial and temporal supports are needed before comparing these quantities. Source agreement alone would not validate historical truth. Qualified source editions, generation inputs, ancestral calibration and permissions must be recorded before expanding this inventory. See #2315, #2573 and #2672 for empirical matching, shared evidence and historical land-domain requirements.

## Finite shared-input control

This calculation is hypothetical; it does not assign a probability to KK10 or HYDE. Let a binary hypothesis H have one binary measurement X, with P(X=1 | H=1)=3/4 and P(X=1 | H=0)=1/4. Two hypothetical deterministic scenario outputs both copy X; they are not separate measurements. For two positive reports, the correct joint likelihoods are 3/4 and 1/4: the likelihood ratio is **3**. Incorrectly treating the reports as independent conditional measurements squares the likelihoods to 9/16 and 1/16 and gives a likelihood ratio of **9**. The correct shared-input model sums over one common X; it does not assert that all sources with shared ancestry are identical or exhibit this particular dependence.

Measurement error is represented here by X's conditional distribution. Scenario sensitivity concerns output changes under declared alternative deterministic scenarios; it is not the same quantity. Structural model uncertainty concerns limitations of the model family, and neither a range of scenarios nor this replication calculation estimates it. A probabilistic ensemble would need an explicit joint generative model and defensible weights; none is claimed here. The exact rational arithmetic control is in `bijux_pollenomics_dev.source_completion.land_use.scenario_ancestry` and its tests.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The retained accounts identify one original KK10 source and the LandClim target, their bounded support and unresolved ancestry. The finite shared-input example gives likelihood ratios 3 and 9 under its two specified models.

**Unsupported claim.** Neither the example nor source provenance establishes independent empirical replication, a probability distribution over scenarios, historical truth or a qualified matched HYDE–KK10–pollen comparison.

**Actual verification performed.** The published source accounts and retained comparison denominator were inspected; exact rational shared-input and independent-model controls, invalid probability and invalid model controls were executed.

**Remaining input or review.** HYDE edition, permissions and support, KK10 generation inputs, target ancestry and common masks and categories remain unresolved. Resolver: source and scientific-data custodians. Reopen when: qualified native editions and matching physical, temporal and ecological support become available.

**Cause category.** data|comparability|assumption|access/rights

**Consequence.** No observed cross-source difference, empirical independence or sampling uncertainty is inferred.

**Precise next acceptance route.** Qualify the missing source editions and generation ancestry, then establish common masks, periods and category crosswalks before reporting matched scenario sensitivity.

**Negative or refused result.** The existing comparison ledger admits no multisource comparison, and no HYDE value is admitted.

**Matched denominator.** One retained KK10 scenario, one pollen-derived target and an unqualified HYDE candidate; 650 requested grid-window rows and zero matched multisource comparisons.

Retained evidence: [native KK10 source](../kk10-native/README.md), [comparison ledger](../land-use-comparison/README.md), [ancestry account](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/ancestry/account.py).
<!-- scientific-verification-and-limits:end -->
