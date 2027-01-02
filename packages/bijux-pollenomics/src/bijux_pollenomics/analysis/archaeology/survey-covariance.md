# Settlement association and survey support

Let `Sᵢ,Aⱼ` be binary true settlement and agriculture indicators on two distinct finite spatial cells, and `Dˢᵢ,Dᵃⱼ` their detection indicators. Records are `Oˢᵢ=SᵢDˢᵢ` and `Oᵃⱼ=AⱼDᵃⱼ`. The estimand is the cross-cell indicator covariance `Cov(Sᵢ,Aⱼ)`, with dimensionless per-cell probabilities; it is neither a continuous-space pair-correlation function nor a causal effect. Let `U` be a declared survey stratum. If the complete true indicator vector is independent of the complete detection vector conditional on `U`, write `pˢᵢ(U)=E[Sᵢ|U]`, `pᵃⱼ(U)=E[Aⱼ|U]`, `pˢᵃᵢⱼ(U)=E[SᵢAⱼ|U]`, and analogously `dˢᵢ(U),dᵃⱼ(U),dˢᵃᵢⱼ(U)`. All exist because variables are binary. Then `E[Oˢᵢ]=E[pˢᵢdˢᵢ]`, `E[Oᵃⱼ]=E[pᵃⱼdᵃⱼ]`, and `E[OˢᵢOᵃⱼ]=E[pˢᵃᵢⱼdˢᵃᵢⱼ]`. Detection indicators need not be mutually independent; their joint moment is retained. Observed covariance subtracts the product of the observed first moments. The exact finite checker computes moments directly, and separately checks the conditional vector factorization; the equations cannot be invoked solely because two catalogues differ.

## Observation-process ledger

| Synthetic law | True process | Detection process | Recorded joint law |
| --- | --- | --- | --- |
| Common survey | Four cell/channel indicators independent fair binary | One fair survey stratum `U` controls every detection | Observed marginal 1/4 and cross pair 1/8 |
| Survey-only clustering | All true indicators constantly one | One common fair detection indicator | All four recorded indicators jointly zero or one, each with probability 1/2 |
| True clustering | One fair true indicator shared by all cells and channels | Every indicator detected | The same all-zero/all-one recorded law |

In the first row `Cov(S₁,A₂)=0`, yet observed covariance is `1/8−(1/4)²=1/16`. The [synthetic support map](survey-covariance.svg) depicts the shared high/low detection stratum; it is not a Swedish map. The second and third rows induce the same complete four-indicator observation distribution, but true cross covariance is respectively 0 and 1/4. Their within-stratum true and detection vectors factor. This demonstrates nonidentifiability of historical clustering from the recorded pattern under the declared alternatives; it does not establish that a particular record is affected.

If independently measured survey data supply positive `dˢᵢ(U)`, `dᵃⱼ(U)` and `dˢᵃᵢⱼ(U)` in every stratum, and the conditional factorization is justified, the three true moments within each stratum equal their recorded counterparts divided by the corresponding detection moments. Weighting over the known stratum distribution identifies this finite covariance. Zero pair-detection probability leaves that cross moment unsupported, and knowledge of marginal detection alone does not identify correlated joint detection. A randomized survey or independent effort measurements can support these quantities only under their own verified sampling model.

Actual Swedish RAÄ phase identity, archaeological survey intensity, preservation, chronology, spatial support and reuse rights remain unqualified. These finite indicators do not imply continuously occupied sites, population size, causal agricultural effects or a historical clustered process. Coordinate #2749, #2751 and #2803.

## Shared chronology and sequence

For an exact finite example on forward calendar time, a common climatic event
occurs at 9, a settlement appears at 10 and a pollen transition at 11. The
observed date of each proxy is its event time plus one shared calibration
shift of 1, so both observations lie within [11,12]. The two proxy outcomes
are separate responses to the common forcing, with no settlement-to-pollen
causal arrow in this declared model. This is a feasible noncausal history for
the settlement-before-pollen sequence. A second retained history reverses the
proxy order and is also compatible with the same overlapping date supports;
the observations therefore do not force that order. A third candidate with
shared shift 4 lies outside the supports. The executable finite roster retains
one calibration identity and one shared shift per complete history; separate
shifts for the two proxies cannot be combined into a claimed joint witness.
A simultaneous event does not satisfy the strictly earlier settlement claim.
The checker returns all compatible histories and those satisfying the strict
order, and returns empty sets for a model–evidence conflict. Times use
one abstract year scale and exact rational arithmetic.

This is a synthetic sequence, not a qualified Swedish chronology. The
independent archaeology needed for a quantitative land-cover change bound has
not been established here, so no minimum change or exclusion of zero is
asserted. Survey detection, spatial support, pollen response, source rights and
actual calibrated date uncertainties remain separate prerequisites.
