# Spatial-field forwarding between three physical places

The current numerical result certifies all eighteen strict coefficient widths
and positive lower bounds for six frozen captured-A cases. It does not add a
forecast or establish field accuracy. The related development comparisons and
historical refusals below retain their distinct laws and denominators.

| Question | Result and scope |
| --- | --- |
| Strict continuous-law coefficient precision | [Six cases, eighteen bounds below `1e-9`](#receiver-angle-study-strict-coefficient-widths), independently replayed on the frozen captured-A law. |
| Continuous-law development ordering | [Geometry-only contribution scheduling](#contribution-study-independently-separated-continuous-law-scores) separates aggregate centre-minus-spatial MAE/TV: `[0.00102032786791026, 0.00114664850002645]`. BOKE drives the aggregate; spatial remains poorer at BUS and SOLSOE83. |
| Original exposed development comparison | All 18 held-place/window predictions and 54 matched scores remain. Spatial MAE/TV is `0.204875686`, centre-cover `0.205958107`, direct pollen IDW `0.220493174`; spatial versus centre remains numerically unresolved under the corrected score ranges for the original eight-ring prediction brackets. |
| Historical and field interpretation | Historical A, qualified physical geometry, measured vegetation and untouched confirmation remain open. Neither numerical result establishes an independent vegetation benchmark or unconditional spatial superiority. |

## Captured cover closure

The conditional closed-cover comparison now checks protocol-owned target and
anchor identities and all eighteen place-window contexts in an authorized
prediction packet. It reports each saved anchor cover's exact binary64 closure
residual, checks the separately normalized complementary covers, and compares
both saved pollen fractions with exact arithmetic on the represented original
covers and anchor factors. The normalization effect is reported separately;
no numerical acceptance tolerance is inferred.

For the local checked-forward packet from source commit
`a26678f3e06c717efc1897fe12ce73528c8adc6d` (SHA-256
`79e9e1ade4976790f9ad466330896e557bb35f29a2081a04045b2af46da13d07`),
the largest absolute anchor closure residual was about `1.67e-16`, the largest
saved-pollen residual about `1.10e-16`, and the largest absolute normalization
effect about `2.01e-17`. These are exact rational differences rounded upward
for display. The local packet contains source counts and is not redistributed.
Its digest is distinct from the original historical prediction freeze; this
comparison does not authenticate that earlier packet, projection or field law.
The compiled checker covers the normalized finite arithmetic, while source
identity, runtime execution and scientific interpretation remain separate.

With access to that exact packet and a compiled `closed-cover-checker`, the
comparison can be repeated without publishing the packet. Set
`BIJUX_SPATIAL_CAPTURE` and `BIJUX_LRA_CLOSED_COVER_CHECKER` to their paths:

```sh
python - <<'PYCODE'
import os
from pathlib import Path
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.captured_cover import compare_capture

packet = Path(os.environ["BIJUX_SPATIAL_CAPTURE"]).read_bytes()
protocol = Path("reports/science/pollen-reconstruction/spatial-field-forward/protocol.json").read_bytes()
rows = compare_capture(
    packet, "79e9e1ade4976790f9ad466330896e557bb35f29a2081a04045b2af46da13d07",
    protocol, "39d3bc46bfa42f06e157e4c8fe25a39299db290b49e1485093e3c398c99c620c",
    Path(os.environ["BIJUX_LRA_CLOSED_COVER_CHECKER"]),
)
print("contexts", len(rows))
print("maximum closure residual", max(abs(v) for row in rows for v in row.anchor_closure_residuals))
print("maximum saved-pollen residual", max(v for row in rows for v in row.saved_pollen_residuals))
print("maximum normalization effect", max(abs(row.normalization_effect) for row in rows))
PYCODE
```

For a packet whose producer is known to use the deterministic fixed-site cover
calculation, `compare_capture(..., fixed_site_cover_inputs=True)` also refuses
different captured covers for the same owner, window, sample roster, counts,
homogeneous factors and PPE. Different declared inputs are not conflated, and
fold-specific fits must not select this contract. The comparison is host-side:
matching packet fields do not authenticate source inputs or prove physical
cover, and the closed-cover checker does not prove this cross-context identity.

## Receiver-angle study: strict coefficient widths

The receiver-angle method independently certifies **all eighteen original
`1e-9` full coefficient widths and all eighteen positive lower bounds** for the
six retained captured-A geometries. The [protocol](continuous-receiver/receiver-angle-moments.json)
keeps the original law, support, precision and resource ceilings. Analytic
angle moments reduce the two-dimensional correction to one-dimensional
quadrature, with a rigorous whole-integral series remainder. The
[exact numerical result](continuous-receiver/receiver-angle-moments-result.json)
retains every case's rational bounds, flags and source/protocol identities.

The producer used committed `59b7165c8871dcb810f2b8d77f32ae215861398e`;
the final independent observer used
`d7ec2f4127420e06369246034a69cfbfedfbce43`. All six owners and 84 domains
close. The observer replays all 281 saved leaves and 1,967 fixed nodes with
its own equations and derivative bounds. The independent full widths below
are rounded upward, in units of `1e-9`; every value is below the threshold of 1.

| Core | Taxon | K | B1 | B2 |
| --- | --- | ---: | ---: | ---: |
| BOKE | Betula | 0.342674 | 0.733977 | 0.399577 |
| BOKE | Ulmus | 0.279755 | 0.633035 | 0.358829 |
| BUS | Betula | 0.346278 | 0.541884 | 0.202149 |
| BUS | Ulmus | 0.282939 | 0.687995 | 0.409584 |
| SOLSOE83 | Betula | 0.492195 | 0.495306 | 0.455260 |
| SOLSOE83 | Ulmus | 0.415560 | 0.327825 | 0.294014 |

Two preceding observer refusals remain retained: 10/18 widths before
normalizing a dimensional endpoint-mean reciprocal, then 17/18 before
preserving the common Q dependence in complementary B2. The latter BOKE/Betula
B2 width was `1.0766498793820573e-9`. The final observer intersects `K-B1`
with the exact identity `(1-h(R))*Q(R)-(1-h(L))*Q(L)-J`; independent rational
controls prove containment and strict tightening at the same epsilon.
The producer, law, saved leaves and original criterion are unchanged.

| Consumer | Whole process seconds | Native peak RSS bytes | All output bytes |
| --- | ---: | ---: | ---: |
| Producer | 70.409550 | 205,733,888 | 188,983 |
| Final independent observer | 38.580526 | 207,716,352 | 30,846 |

Both jobs exit zero within the original 160-second shared work, 180-second
process, 768 MiB observed RSS and 5 MB output ceilings. External supervisors
enforce the process deadline; completed-process RSS/output postchecks include
receipts and logs, without an OS memory-quota claim. Source and inputs remain
stable. Times are rounded; exact observations remain in the numerical result.
Auxiliary local integral and endpoint-product allocations remain false in all
six cases; the passed claim is the eighteen final coefficient criteria.

This conditional numerical certificate authenticates neither historical A nor
the original native environment. It adds no observation, fit, forecast, score,
source admission or field-accuracy claim. The original thirty saved-native-point
diagnostics are not re-evaluated, and prior two-dimensional/ring refusals retain
their scopes. [PR #354](https://github.com/bijux/bijux-pollenomics/pull/354)
delivers the implementation, protocol and numerical account. Raw execution
proof is retained through the existing artifact archive; runtime contexts and
logs are outside the committed numerical summary.

## Corrected score ranges for the original prediction freeze

The historical [score table](scores.csv) and [compact result](result.json) are preserved as originally published. Their score range fields are superseded: 70 of the 162 displayed point/range pairs in 26 of the 54 keyed rows exclude their own recorded point, and the former complement-based range calculation does not enclose both independently represented prediction axes. Consequently the original row ranges and all aggregate and pairwise ranges derived from them are not validated enclosures, even where an individual point happens to lie inside. Their historical separation labels must not be used as numerical evidence.

The original 92,013-byte prediction freeze and 258,956-byte terminal result have been recovered and matched to both SHA-256 and byte-length identities in the preserved compact account. The terminal result binds the original 18 observations to the same source epoch and prediction identity. The maintained scorer has reopened the original two-axis ranges and recomputed all 54 keyed rows; their owner, sample, window and point fields match the historical table. The [corrected score table](corrected-scores.csv) and [corrected summary](corrected-summary.json) are a separately identified derivative; no original input packet or raw count table is republished. The [current-runtime replay](corrected-current-runtime.json) records a later source-bound rerun: it reproduces the same table and numerical summary while identifying the current workbook reader and metric implementation. The original corrected summary retains its historical runtime identities. Runtime source inputs, attribution and policy receipts are checked against the historical result. The checks are endpoint checks, not an atomic snapshot or a claim of historical HTTP-wire custody.

All 162 corrected point scores lie within their printed ranges. Row bounds enclose both represented axes independently; place, equal-place and difference bounds are recomputed from the exact displayed decimal endpoints and widened outward. Under that fixed-input numerical interpretation, direct-minus-spatial Hellinger is approximately [0.01035458, 0.01467605]; centre-minus-spatial Hellinger is approximately [−0.00123449, 0.00308698] and remains unresolved. These corrected conditional ranges do not establish physical-kernel error, ecological accuracy or jointly attainable endpoints. The separately qualified continuous-law calculation remains a distinct result.

The original protocol's Neotoma/EPD and PANGAEA attribution and its source-use limitations below continue to apply. The original freeze contains count data and remains in the authorized source store. The one selected Nordic metadata coordinate was independently reproduced on this runtime from the pinned public Neotoma polygon; that comparison does not qualify the other author metadata or validate the centroid scientifically.

To repeat this correction with the authorized source store and the two original
packets, set `BIJUX_SOURCE_ROOT`, `BIJUX_SPATIAL_PREDICTION` and
`BIJUX_SPATIAL_RESULT` to their respective locations. With this repository's
development package available, run the maintained scorer into a fresh output:

```sh
mkdir -p artifacts/jobs
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.score_correction \
  --repository "$PWD" --source-root "$BIJUX_SOURCE_ROOT" \
  --prediction "$BIJUX_SPATIAL_PREDICTION" --result "$BIJUX_SPATIAL_RESULT" \
  --output "$PWD/artifacts/jobs/spatial-score-correction"
cmp artifacts/jobs/spatial-score-correction/scores.csv \
  reports/science/pollen-reconstruction/spatial-field-forward/corrected-scores.csv
cmp artifacts/jobs/spatial-score-correction/summary.json \
  reports/science/pollen-reconstruction/spatial-field-forward/corrected-current-runtime.json
```

The local run requires the declared binary64 rounding profile. Runtime owner
digests are recorded in the summary; a changed owner or floating-point
implementation may require a separately qualified reproduction.

## Original three-place development comparison

### Checked one-ring forwarding on the same exposed cases

We reran the existing producer with its opt-in
`exact-binary64-one-ring-two-taxon-forward.v1` profile on the frozen BOKE,
BUS and Danish SOLSOE83 packet. All **147** source samples remain accounted
for: **59** selected and **88** outside the requested windows. The run
returned all **18** place/window contexts and **54** scored family outcomes,
including 18 direct-pollen rows and 36 forward-family rows. These are repeated
comparisons at three physical places, not 54 independent sites.

We joined the new outcomes to the retained [legacy scores](scores.csv) by
context and family, checking place, sample IDs and status before comparing
the two predicted fractions, two observed fractions, two signed errors and
three score metrics. All 54 rows matched that support. The largest absolute
point difference was `1.1102230246251565e-16` for a predicted fraction,
signed error, MAE or TV, and `5.551115123125783e-17` for Hellinger distance.
For MAE, five centre-forward rows increased and seven decreased at this
floating-point scale; six were identical. Four spatial-forward rows decreased
and 14 were identical. These signs do not establish an improved or worsened
scientific predictor. The historical ranges and comparisons are superseded by the corrected
ranges above and remain separate from this point-value check.

The run used repository revision `2c2ee06033d665aa282076bbbf54de1d2e2ec84b`;
its prediction and result SHA-256 values were respectively
`a371abd4c29af2031f825d089681cfacd00e22fc59f15b2d5a6c449ffbf35776` and
`70096240b27041fc54645df91d747bf095d424421fd70697e1459c8acb191fe1`.
The local run took 4.67 seconds, with 276,119,552 bytes of posthoc child RSS.
Its two producer files total 352,086 bytes; with the 1,087-byte execution
receipt, retained output totals 353,173 bytes. RSS is an observed postcheck,
not an operating-system memory cap. The prediction packet contains source
counts and remains local;
the aggregate account here does not redistribute that packet. The source
packet, fixed geometry, previously exposed target outcomes, chronology and
source-use rights retain the limits described below. This does not establish
measured vegetation accuracy, historical geometry or independent validation.

With an authorized copy of the exact source store and the host, developer and
LRA packages installed from the same checkout, the following invokes the
existing owner into a new absent destination. It prints only aggregate
comparisons; the owner retains its detailed local artifacts under `artifacts/`.
Set `BIJUX_SOURCE_ROOT` to the authorized source-store root before running it.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python - <<'PY'
import csv, hashlib, json, os
from collections import Counter, defaultdict
from pathlib import Path
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.producer import publish

root = Path.cwd()
legacy = root / 'reports/science/pollen-reconstruction/spatial-field-forward/scores.csv'
assert hashlib.sha256(legacy.read_bytes()).hexdigest() == '144ed988bc604c9eb8fe807aa6b2b80b198eb953dc54d2d8da7782982cd9965c'
protocol = root / 'reports/science/pollen-reconstruction/spatial-field-forward/protocol.json'
assert hashlib.sha256(protocol.read_bytes()).hexdigest() == '39d3bc46bfa42f06e157e4c8fe25a39299db290b49e1485093e3c398c99c620c'
cores = {core['id']: core for core in json.loads(protocol.read_bytes())['cores']}
with legacy.open(newline='') as source:
    rows = list(csv.DictReader(source))
old = {(row['context_id'], row['family']): row for row in rows}
result = publish(root, Path(os.environ['BIJUX_SOURCE_ROOT']),
                 root / 'artifacts/jobs/spatial-forward-checked',
                 forward_profile='exact-binary64-one-ring-two-taxon-forward.v1')
new = {(row['context_id'], row['family']): row for row in result['scores']}
assert len(old) == len(rows) == len(new) == len(result['scores']) == 54
assert old.keys() == new.keys()
fields = {
    'predicted_Betula': ('predicted_fraction', 0),
    'predicted_Ulmus': ('predicted_fraction', 1),
    'observed_Betula': ('observed_fraction', 0),
    'observed_Ulmus': ('observed_fraction', 1),
    'signed_error_Betula': ('signed_fraction_error', 0),
    'signed_error_Ulmus': ('signed_fraction_error', 1),
    'mean_absolute_fraction_error': ('mean_absolute_fraction_error', None),
    'total_variation': ('total_variation', None),
    'hellinger_distance': ('hellinger_distance', None),
}
gaps = {name: 0.0 for name in fields}
directions = defaultdict(Counter)
for key, row in new.items():
    prior = old[key]
    assert row['status'] == prior['status'] == 'scored'
    assert row['core'] == prior['core']
    assert row['sample_ids'] == [int(x) for x in prior['sample_ids'].split(';')]
    assert tuple(row['window']) == (int(prior['window_younger_native_bp']),
                                    int(prior['window_older_native_bp']))
    assert cores[row['core']]['dataset_id'] == int(prior['dataset_id'])
    assert cores[row['core']]['chronology_id'] == int(prior['chronology_id'])
    delta = row['mean_absolute_fraction_error'] - float(prior['mean_absolute_fraction_error'])
    directions[row['family']]['increased' if delta > 0 else 'decreased' if delta < 0 else 'equal'] += 1
    for name, (field, index) in fields.items():
        value = row[field] if index is None else row[field][index]
        gaps[name] = max(gaps[name], abs(value - float(prior[name])))
print('matched contexts / family outcomes:', result['requested_contexts'], len(new))
print('maximum absolute gaps:', gaps)
print('MAE direction counts:', dict(directions))
PY
```

The owner requires an absent output under `artifacts/` and verifies its
declared source identities. An external supervisor is still needed to enforce
the 180-second process deadline; the memory and output limits are postchecks.

[protocol.json](protocol.json) fixes the question, source identities, original sample IDs, geometry, three prediction families, metrics and resource budgets before execution. [result.json](result.json) exports the compact derived population, geometry and complete-family summaries. [scores.csv](scores.csv) retains every context/family identity, both predicted and observed fractions, both signed errors, all three scalar metrics and their historical, superseded numerical ranges. It contains 54 rows and no copied native count table. The original prediction freeze and terminal result were recovered from the retained historical object store, authenticated against this account, and remain local because they include source counts.

The six native BP windows are [2700,3200), [3200,3700), [3700,4200), [4200,4700), [4700,5200), [5200,5700). Named source point ages remain fixed. AD 1950 is a declared reference interpretation; no CE conversion, chronology refit or age uncertainty was introduced. Every place is excluded from its own field construction, including all SOLSOE81 material from the SOLSOE83 physical place. Two other places supply each target's anchors. Prediction packets contain target geometry and sample identities without matching target counts; the producer closes `prediction-freeze.json` before the separate scorer opens it and receives the target observations. The score rows retain that prediction file's SHA-256.

| Core | Dataset / site / unit / chronology | Native / selected samples | Source panel N | Projected Betula/Ulmus N | Excluded source-panel N | All reported pollen NISP | Outside source axis N |
|---|---|---:|---:|---:|---:|---:|---:|
| BOKE | 54001 / 28872 / 39241 / 38422 | 52 / 20 | 5116 | 4385 | 731 | 18207 | 13091 |
| BUS | 53995 / 28869 / 39238 / 38418 | 69 / 21 | 1756 | 1756 | 0 | 22991 | 21235 |
| SOLSOE83 | 4446 / 3432 / 4304 / 25740 | 26 / 18 | 12367 | 4114 | 8253 | 19626 | 7259 |

All 147 native samples have an account: 59 belong to the frozen subset and 88 are outside the requested windows. No in-window sample was refused. The inherited completeness filters require BOKE's three-taxon, BUS's two-taxon and Solsø's six-taxon source panels before projection to Betula/Ulmus. This is not a claim to include every possible two-taxon-eligible sample. Original datum IDs explicitly pair Betula with 29 and Ulmus with 310; absence is never replaced by zero. Source-panel totals, projected totals and all reported pollen totals have distinct denominators.

The source-cover anchors use their **own** homogeneous receiver factors: `c_s = closure(n_s/(K_s*PPE))`. Interpreting these regional inversions as point anchors is an explicit two-stage hypothesis; it does not jointly fit a self-consistent landscape. The source fractions or source covers are interpolated with inverse squared Euclidean distance in each target's WGS84 azimuthal-equidistant metre frame. The spatial family integrates the same cover field over the land annulus and uniformly receiving disk; the centre-cover baseline forwards its centre value homogeneously. Direct pollen IDW uses the same anchors, windows and target observations.

Static circular radii 80, 69 and 89 m come from LandClimII workbook rows 977, 978 and 95 and its explicit metre definition. They are conditional geometry hypotheses. Native core GPS is null for all three units. BOKE and BUS use their native site Points; BUS's separate inventory point discrepancy remains unresolved. Solsø uses the saved qualified Nordic analysis centroid from planar longitude/latitude shoelace arithmetic, not a surveyed core position or a newly computed geodesic centroid. No historical shoreline or lake identity admission is asserted.

Literal public means/FSP are Betula 5.106 / 0.024 m/s and Ulmus 1.27 / 0.032 m/s. Wind 3 m/s, empirical GPM coefficient 0.12, turbulence parameter 0.25 and 100 km extent are fixed. There is no count/PPE/geometry/field uncertainty law, basin vegetation, anisotropy or separate regional background. Source transfer and two-component closure remain conditional assumptions.

| Family | Equal-place MAE = TV | Conditional numerical range | Hellinger | Conditional numerical range |
|---|---:|---:|---:|---:|
| Direct pollen IDW | 0.220493174 | See corrected summary | 0.193455357 | See corrected summary |
| Centre cover IDW + homogeneous forward | 0.205958107 | See corrected summary | 0.181866295 | See corrected summary |
| Spatial cover IDW + receiver integration | 0.204875686 | See corrected summary | 0.181110167 | See corrected summary |

Signed errors are prediction minus observation. MAE averages absolute errors over the two components; TV is half their sum and coincides here. Hellinger uses the maintained stable implementation. Each place averages its six windows equally, then the three places receive equal weight. All families and metrics remain reported; there was no score-based parameter or metric selection.

| Target | Direct MAE/TV | Centre MAE/TV | Spatial MAE/TV | Spatial numerical range |
|---|---:|---:|---:|---:|
| BOKE | 0.251166705 | 0.247605383 | 0.244295509 | See corrected summary |
| BUS | 0.253346274 | 0.253097684 | 0.253160184 | See corrected summary |
| SOLSOE83 | 0.156966544 | 0.117171252 | 0.117171366 | See corrected summary |

Direct-minus-spatial aggregate MAE/TV is 0.015617488 and Hellinger difference is 0.012345190. Centre-minus-spatial MAE/TV is 0.001082421 and Hellinger is 0.000756127; the corrected range for each still contains zero. Direct-minus-centre differences are 0.014535068 MAE/TV and 0.011589063 Hellinger. The [corrected summary](corrected-summary.json) gives the separately recomputed numerical ranges for all metrics and pairs. These descriptive comparisons do not establish ecological accuracy.

Six count-free primary integrals used fixed absolute/relative settings 1e-9/1e-8. Six standalone homogeneous responses keep the baselines independent of new-method failure. Forty-eight unchanged homogeneous ring calls produce the independent eight-log-annulus step brackets. All geometries passed the frozen domain, partition and bracket checks. Maximum absolute partition residual was 2.273181642920008e-13; maximum weighted adaptive error estimate was 2.355850376029061e-10. The full coefficient brackets, widths and separate homogeneous/ring error estimates are exported in `result.json`.

The current step-bound function refuses an endpoint weight rounded to zero or
one, or a positive weighted ring mass rounded to zero, instead of reporting a
zero response for an anchor whose conditional support was lost. This is a
numerical refusal, not a physical-kernel certificate; the retained results
above have not been regenerated by this change.

The step brackets condition on computed homogeneous ring factors. Their widths do not certify the primary tolerance, and adaptive quadrature estimates are nonrigorous. Normalization can enlarge the set of physically compatible coefficients. The corrected score endpoints are conditional numerical diagnostics, not ecological confidence limits or guaranteed true-integral bounds; endpoints need not be physically attainable. The same geometry is shared across six windows, so aggregate endpoints do not identify one jointly attaining model. Printed digits do not establish finer accuracy.

The sole native execution consumed commit `dbe099e7df3718098d0dc13b1412335d44702af5`. Owned tool session 33773 terminated with exit 0 in 4.918875041 s; producer time was 3.009508042 s and geometry time 2.431124708 s. macOS `/usr/bin/time -l` reported peak RSS 295665664 bytes. The two scientific outputs total 350969 bytes, within the 180 s overall / 120 s geometry / 768 MiB posthoc / 10 MB budgets. Exact command, one-thread environment, UTC boundaries and input identities are retained in `artifacts/physical-core/spatial-field-forward/native-execution/execution.json`; stdout and literal time/stderr accompany it.

The actual invocation used inline `signal.alarm(180)` and the committed module CLI but omitted explicit Python `-B` and the bytecode environment override. This execution deviation was disclosed during the run; no rerun was made. A timestamp audit identified exactly the new spatial `__main__` and `sources` bytecode files created within the run; only those two were removed. Preexisting spatial and engine caches were preserved. The audit/removal observations remain beside the execution account. Working-tree controlled checks and their corrected fixture/list-versus-tuple failures are separately retained; the native run had no scientific refusal and no model fit.

The separately committed independent checker at `7deffa682499d0763b5c06f66b7aac77c962266c` verified all 147 original samples, 59 selected samples, 18 contexts and 54 scores, including native IDs/panel denominators, disjoint folds, frozen prediction identities, all three prediction formulas, Hellinger and equal-place summaries. It used direct angular quadrature at 256/512 nodes, an ellipsoidal distance/azimuth reconstruction of the projection, and the unchanged homogeneous receiver primitive rather than the new angular reduction as its oracle. Scalar ledger/angular comparisons used absolute allowances of 2e-12 with `rel=0`; projected-vector comparison used 1e-5 m absolute plus 1e-12 relative. Maximum angular-resolution discrepancy was 3.3306690738754696e-16, estimated ring-mass error 3.22655967175272e-9 and independent coefficient bracket width 0.002801955587572096. These are separate numerical diagnostics, not verification of true accuracy to the primary tolerance. All three centre-versus-spatial pair/metric differences remain numerically unresolved. Owned session **91200** exited zero: **one test passed in 5.45 s**, **6.18 s** process wall time and **313,229,312 bytes** peak RSS, with no skips or model/producer rerun. Both saved scientific files and all original input identities remained unchanged. The command, compact numerical summary and stdout/stderr are retained in `artifacts/spatial-field-forward/independent-check/`, within the predeclared 180-second, 768-MiB posthoc and 1-MB verification-output bounds.

Its exact command was:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /usr/bin/time -l .venv/bin/python -B -m pytest -c configs/pytest.ini \
  packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_result.py::test_saved_spatial_study_matches_originals_and_independent_arithmetic \
  --basetemp=artifacts/spatial-field-forward/independent-check/pytest \
  --timeout=180 --maxfail=1 -s -q
```

Use a fresh basetemp for another invocation so completed-run evidence remains retained.

Count attribution is to Neotoma, the European Pollen Database and the original investigators: Marie-José Gaillard-Lemdahl (BOKE, [A5HN-WW50](https://doi.org/10.21233/A5HN-WW50), [0msh-1a51](https://doi.org/10.21233/0msh-1a51)); Joachim Regnéll (BUS, [PQFT-GY26](https://doi.org/10.21233/PQFT-GY26), [mhqn-eq25](https://doi.org/10.21233/mhqn-eq25)); Bent V. Odgaard (Solsø, [mtmk-d772](https://doi.org/10.21233/mtmk-d772)). All native DOI strings and retained publication metadata remain in the terminal native result. Current Neotoma/EPD CC BY 4.0 policy evidence is bound in the protocol. Public parameters/site metadata are attributed to [LandClimII PANGAEA.937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0. Reusing the old normalized count bodies does not recover their original HTTP wire custody or establish current provider-value parity. No private author count table was consumed or redistributed.


## Finer conditional radial envelope

The original eight-ring point comparison above remains unchanged and numerically unresolved in its original context. A separate [fixed refinement protocol](radial-envelope/protocol.json) asks how a finer partition and complementary anchor factors bound the same exposed comparison. It adds no fit, inversion, new point prediction, parameter search, count input or age input.

Each original ring is split into sixteen logarithmic subrings, preserving every old boundary: 128 rings for each of six taxon/place geometries, or 768 homogeneous ring calls. Each returned positive binary64 mass is treated as an exact conditional constant. The new total is their exact rational sum, `K_refined`; it is not substituted for an old total in an old result. An exact circle-mean identity and its fixed-sign radial derivative give monotone endpoint bounds. Integer-square-root inequalities on a fixed 96-bit lattice enclose angular values. Positive ring masses then bound the first anchor coefficient, with the second exactly complementary to `K_refined`. Sign-aware affine deposition and positive two-component closure give prediction ranges.

All eighteen count-free ranges were saved and closed before the old scored observations were parsed. Scoring retains both finite observed components without forcing their sum to one. MAE/TV bounds use the absolute-error minimizer interval; Hellinger uses its constrained stationary point and constructive square-root difference intervals. Every original family/context remains present, with six windows per place and equal weights across three places. Old baseline scores are fixed finite references; their exact means are kept distinct from old printed aggregate rounding. Interval endpoints across contexts need not be jointly attainable.

| Quantity | Refined conditional range, approximately |
| --- | ---: |
| Spatial equal-place MAE / TV | [0.204811632, 0.204937641] |
| Spatial equal-place Hellinger | [0.181063648, 0.181155224] |
| Centre minus spatial MAE / TV | [0.001020466, 0.001146475] |
| Centre minus spatial Hellinger | [0.000711071, 0.000802647] |

These displayed decimals are rounded illustrations; the saved rational endpoints carry the certificates. All three family pairs are separated for all three metrics **only within this new conditional finite-mass context**. Spatial forwarding remains poorer than centre forwarding at BUS: MAE/TV [0.253148169, 0.253172351] versus 0.253097684. It is also slightly poorer at SOLSOE83: [0.117171357832, 0.117171373525] versus 0.117171252466. BOKE supplies the aggregate improvement: [0.244115368, 0.244469197] versus 0.247605383. There is no universal place-level improvement or measured vegetation validation.

All 768 calls returned positive finite masses without refusal. All eighteen old point vectors pass componentwise membership, all old spatial scalar scores lie in the new ranges, and all six geometry/taxon mass diagnostics pass. The largest absolute difference across refined-versus-old standalone, primary homogeneous and primary partition totals is about 3.550e-13. Maximum first-coefficient width is 0.000171683 (BOKE/Betula), versus the earlier diagnostic width 0.002801956. The largest sum of adaptive ring error estimates is 1.556e-9. Those error estimates remain nonrigorous: the exact certificates concern the finite returned masses, not true physical integrals, quadrature accuracy or historical basin geometry. Componentwise membership does not prove joint feasibility of an exactly closed old vector or of its old coefficient pair.

The producer (`9d7f47065`) and independent checker (`aec105a2d`) were committed before actual execution; both actual jobs consumed frozen HEAD `aec105a2dae494c3abd09dc2df12300aee1706e2`. The producer ran once, session 99069 / terminal cc573b, exit zero in 10.11 s, peak RSS 140,607,488 bytes. Its closed `prediction-ranges.json` and `result.json` total 533,256 bytes under `artifacts/physical-core/spatial-field-forward/radial-envelope/native-run/`. Exact command, one-thread environment, input identities and terminal facts are adjacent under `radial-envelope/native-execution/`. Result SHA-256 is `2ceed22d2e30fe32e20fff76982e81ea01c2606c5a6185d6f7b2b98e129f3807`.

The independent original-algebra/rational observer read those closed outputs once without repeating ring integration. Terminal a94c12 exited zero in 0.395 s with 53,788,672 bytes RSS; its 797-byte check and execution facts remain under `artifacts/wetland-source-review/radial-envelope/`. It verifies every ring outcome, angular certificate, complementary coefficient, affine/closure calculation, eighteen held-place contexts, all fifty-four scores and complete summaries. Independent literal-circle Gauss–Legendre orders 256/512 give maximum angular correspondence gap 2.220e-16 and resolution gap 3.331e-16; geodesic/projection correspondence differs by at most 3.420e-9 m. Both actual jobs fit the 180 s, 768 MiB posthoc and 5 MB budgets, with unchanged consumed inputs and HEAD/index. Unconsumed register-retirement edits existed separately; no whole-worktree-clean execution is claimed. Twenty-nine producer controls and seventy-one independent synthetic controls passed, with configured lint and strict types. Initial fixture/import/typing corrections remain recorded with their controlled attempts; neither actual scientific job required a retry.

This resolves a conditional finite-mass numerical separation question. It does not convert the original unresolved diagnostic into a true-integral certificate, prove ecological ordering, supply independent measurements, or close the broader physical reconstruction and qualified-review outcomes.


## Original two-dimensional coefficient-precision refusal

The finite-mass refinement does not bound the underlying continuous receiver
integrals. The maintained `continuous_receiver` package now supplies outward
rational elementary functions, analytic derivatives, contact-free geometry and
positive Simpson certificates for that separate question. Its initial cost
control **refused numerical resolution**. The first actual six-case calculation is recorded below; it also refuses
resolution. The original predictions, anchor inversions, scores and finite-mass
result remain unchanged.

The intended continuous target fixes the serialized radii and projected anchors
as exact dyadic rationals and uses a separately captured native rounded
`A = -math.log(float(gpm_values(1, ...)))`. Historical A bit patterns were not
recorded; a future capture must be named as its own fixed continuous law rather
than authenticated historical floating arithmetic. The exponent is exactly
one eighth, with receiver radius R > 0 and outer radius L > R. The old q=745
truncation and floating operations remain separate from that ideal law.

For the disk-averaged outside probability Q(r), r ≥ R,

```text
d² = (r − R)² + 4rR sin²(phi/2)
Q(r) = integral_0^pi exp(−A d^(1/8)) 2r² sin²(phi)/(pi d²) dphi
K = Q(R) − Q(L)
B1 = h(R)Q(R) − h(L)Q(L) + integral_R^L Q(r)h'(r) dr
B2 = K − B1
```

Here h is the same exact circle-mean two-anchor inverse-square weight used by
the earlier envelope. Independent disk-overlap integration by parts confirms
the signs and measure. Splitting the normalized radius/angle square into two
triangles and applying `(x,y)=(v,v*u)` or `(v*u,v)`, `v=t^8`, cancels the contact
singularity exactly. Proved positive denominators and the entire sinc function
retain the zero endpoint; no contact collar, omitted mass or coordinate clipping
is introduced. Kernel entry points refuse coordinates outside the unit domain
where these proofs apply. The primitives reuse the existing 96-bit outward
lattice and integer root inequalities, with rational Machin/Taylor remainders.

A Simpson panel of length ell has error **radius** at most
`ell^5 * sup(abs(f'''')) / 2880`. Tensor panels use the sum of the two positive
weighted directional remainders, without a mixed derivative assumption.
Certificates include both signs of that error and every primitive/node
uncertainty. A finite-work refusal retains the parent until both children
close, preserving a complete wide enclosure; failure before all initial panels
close explicitly supplies no coefficient certificate.

The prospective final full-width target remains **1e-9** for each K, B1 and B2.
Endpoint-Q widths are allocated at most epsilon/32 each, endpoint-product
widths epsilon/16 each and the two triangle-integral widths epsilon/16 each.
No old floating coefficient is certified merely by a narrow new interval:
its maximum distance from both endpoints must separately satisfy the requested
tolerance. The original relative correspondence diagnostic remains distinct.
Each response shares at most 4,096 accepted leaves across its four integrals,
8,191 panel attempts, 73,719 node evaluations and 4,096 queued leaves. The
prospective six-case bounds remain 180 s / 768 MiB / 5 MB; this control does
not establish that those limits are achievable.

The sole long-annulus cost control used literal synthetic values `A=3/5`,
`R=1`, `L=1025`, with anchors `(137,41)` and `(-293,107)`. It opened no real
geometry packet, count table, target score or source document. At a working
prototype before commit, session 47915 / terminal 17eb1b returned exit zero with
numerical status **refuse_unresolved**: 45.13 s process wall time,
25,608,192 B peak RSS and 197,697 bytes across its report and certificate.
These fit the predeclared 60 s / 512 MiB / 1 MiB synthetic-control bounds;
45 s of internal work left time for closure. Source-stability guards passed.

Q(R) used 527 leaves but reached only full width approximately 5.886e-11,
above its 3.125e-11 allocation. The other three integrals retained their initial
panels. The resulting complete bounds were very wide: K width approximately
2.4314 and B1/B2 widths approximately 2.5627e39. Exact rational endpoints,
all leaves, counters and literal process output remain under
`artifacts/physical-core/spatial-field-forward/continuous-receiver/feasibility/long-annulus-cost/`
and its adjacent stdout/time files. The earlier missing-parent shell redirection
failed before Python and made no integrand calls. Neither attempt was repeated.

Fifty-five focused primitive, derivative, geometry, polynomial-quadrature,
refusal and byte-limit controls pass, with configured lint, formatting and strict
types. After the cost terminal, only exact argument/domain guards and the
prospective metadata export were corrected; no interior integrand formula, tolerance, partition
rule or resource limit changed, and the old probe is not relabeled an execution
of the later source. It establishes a cost obstacle for this implementation,
not a successful physical certificate. Fifty-two independent controls then passed in 0.67 s (0.96 s process wall time,
57,032,704 B peak RSS), with configured lint, formatting and strict types.
Exact checks cover root/series bounds, analytic jets, polynomial remainders,
complete refused partitions and positive Peano kernels. Decimal comparisons to
the original Duffy geometry are explicitly correspondence diagnostics. The
observer's first exception-class assumption failed and was corrected without
changing production mathematics. The standalone serialized leaf certificate does
not bind geometry or supply an external verifier: any actual study must bind
captured A, radii, anchors, arithmetic contract and complete response ownership.

A higher-order positive rule is a separate prospective numerical route. An exact
independent Peano-kernel check confirms the seven-node closed Newton-Cotes rule
has positive weights, degree-seven exactness and radius constant
`ell^9 * sup(abs(f^(8))) / 1567641600`. Tensor remainders require eighth
partial derivatives, including the ninth underlying derivative of h. The
maintained implementation now passes 74 author and 72 independent controls,
including actual signed degree-eight errors, nonunit tensor scaling, exact
jet8/h9 identities, all node charges, early unknown/mixed-rule refusals and
complete resource-refused domains. The independent selection passed in 1.94 s
(2.30 s process wall time, 58,572,800 B RSS); configured lint/format/types pass.
The new rule is explicit in result, integral and leaf records under certificate
v2. Default order-four Simpson and its literal v1 bytes remain unchanged.
The one subsequent source-free cost control ran against committed source
`75e2b12aaae6866c153a87abec5badf138eb47ff`, with unchanged source, HEAD and index.
Session 89485 / terminal fa0b48 returned **refuse_unresolved** in 45.08 s process
wall time (45.005217125 s internal), with 25,509,888 B final process peak RSS
and 39,880 bytes across all output files. The report's earlier RSS sample was
25,460,736 B; the whole-process observation above governs the resource check.
All original 60 s / 512 MiB / 1 MiB control limits remained satisfied.

Both endpoint-Q allocations now pass, using 25 and 11 leaves. Their reported
K full width is 5.945532e-11. Weighted integration still refuses: the first
triangle has 37 leaves and width approximately 3.229e-6; the second retains
its initial panel, and B1/B2 widths remain approximately 7.74758e68. All four
domains remain covered. The closed certificate and actual counters are under
`artifacts/physical-core/spatial-field-forward/continuous-receiver/feasibility/seven-node-cost/`.
A separate direct Fraction inspection checks every leaf's disjoint complete
partition, signed radius with outward 96-bit rounding, and all aggregate
coefficient arithmetic. Its initial sum omitted that explicit lattice rounding;
the corrected inspection changes no producer bytes, interval or tolerance and
performs no primitive reevaluation.

These endpoint results are for the literal synthetic geometry, not the six
saved physical cases. The original Simpson refusal remains unchanged. A
separate exact radial-conditioning proof retains the original receiver radius
while restricting contact Duffy integration to the first dyadic radial band;
regular bands have a uniformly bounded scaled distance denominator. That
representation may address the remaining large-aspect-ratio derivative boxes.
The maintained explicit conditioning option now passes 89 author controls,
with its final allocation trace checked separately, and 24 independent controls
in 7.33 s (7.71 s process, 58,523,648 B RSS). Configured lint, format and strict
types pass. No band, failed factor or source observation may be dropped.

The exact bands are `[2^j R, min(2^(j+1) R,L)]`, with a finite eleven-band
ceiling that refuses rather than truncates any remaining tail. Only the first
band uses the two contact patches. In every regular band `[a,b]`,
`x=r/a`, `rho=R/a` give scaled squared distance
`Dhat=(x-rho)^2+4*rho*x*sin²(pi*u/2)` in `[1/4,25/4]`. The physical radius is
still `r=a+(b-a)s`, and attenuation is exactly
`exp(-A*a^(1/8)*Dhat^(1/16))`. The same original disk radius R remains in all
bands. Original Q(R) and Q(L) are the only endpoint-survival calculations.

All fourteen possible initial domains close before refinement: two endpoints,
two contact patches and ten regular squares, costing 602 initial nodes and
26 directional derivative boxes. One shared budget governs the whole response;
no per-band reset is allowed. The same total radial width allowance epsilon/8
is divided among its twelve radial domains before evaluation. Certificate v3
records exact A, R, L and anchors, contiguous bands, domain ownership, rule,
local allocations/enclosures and their global radial sum. Old v1/v2 bytes remain
unchanged. An external study still needs its independent protocol-to-geometry
and numerical verification; serialized metadata alone cannot authenticate it.
The single conditioned source-free cost control then ran at committed
`01ba73270f081ee217d1a250883918d11b671880`. Session 40184 / terminal 765f87
returned **refuse_unresolved** in 45.08 s process time (45.006332 s internal),
25,509,888 B peak RSS and 49,862 total output bytes, within the same original
control limits. Source, HEAD and index remained unchanged. All fourteen initial
domains stayed covered; the first contact patch reached 31 leaves and width
approximately 1.095e-7, while the remaining radial domains retained initial
panels. K width remains 5.945532e-11; B1/B2 widths remain approximately
4.7369275e21. Raw report/certificate and adjacent process files remain under
`artifacts/physical-core/spatial-field-forward/continuous-receiver/feasibility/dyadic-radial-cost/`.

That trace identifies a separate allocation obstacle: sequential refinement
spent the remaining work on one contribution. The prospective
[actual six-case protocol](continuous-receiver/protocol.json) instead declares
all case/domain initial coverage before a global deterministic width frontier.
It retains the same final epsilon, original geometry and total resources;
auxiliary local allocations remain separate from the actual final-width
criterion. The next consumer takes only geometry into refinement and compares
saved numerical references after closing certificates. Previously exposed
metadata do not create untouched observations. No actual six-case integration
or new forecast has run; prototype refusal is not a reason to invent a missing
source dependency or declare this mathematical route exhausted. The maintained
population frontier passes 21 scheduler controls and six existing default-rule/
certificate compatibility checks, with configured lint, formatting and strict
types. All eligible case roots precede adaptation; work ceilings freeze only
the affected owner, and interrupted splits retain their parent. This qualifies
the scheduling behavior, not the physical integrals. The prospective protocol
and its two exact original-data pins are closed before any native prefix or
actual geometry integration; producer and independent replay code remain under
controlled preparation. The source reader and bounded study wrapper now pass
38 fake-input/fake-frontier controls in 1.49 s, with configured lint, formatting
and strict types. They bind all six owners, the three coefficient labels and
18-value population, native-prefix capture rules and separate auxiliary/final
precision flags; certificate closure precedes every saved-reference comparison.
These controls invoke no real prefix or physical integral. The independent
fixed-leaf implementation now passes 39 controlled fake/synthetic checks,
including independent cosine/polynomial geometry, regular and contact replay,
nonuniform coverage, raw-source/prefix ownership, minimum ancestor node and
derivative work, output integrity and tampering. Its initial Interval-left/Jet
adapter error was corrected only in the observer and remains recorded.

The complete consumer selection passes **283 tests in 37.64 s** (38.22 s
process wall time, 170,278,912 B peak RSS); configured lint, formatting and
strict types pass. The checker has separate maintained modules for geometry,
certificates, sources, population accounting and execution. It reuses the
independently controlled elementary interval/jet library, not the producer's
geometry, quadrature or assembly. Fixed saved leaves produce its own valid
coefficient enclosures; full acceptance requires its own eighteen widths to
meet epsilon, not merely overlap with the producer. Both actual jobs were unexecuted at that controlled-source checkpoint; the
following execution records their subsequent result.


## Actual continuous study: complete coverage, unresolved precision

The original two-dimensional producer widths span approximately `4.60e6–6.58e6`
for K and `6.19e17–1.29e18` for B. These historical bounds preclude useful
normalized prediction propagation; the later receiver-angle result has its
own method and scope.

The producer and independent fixed-leaf observer both consumed committed
`6ea7d2e1845350ab506fb49f669389198abf40bb`, the prospective
[continuous protocol](continuous-receiver/protocol.json), and its two pinned
public inputs. Both closed with unchanged consumed source, inputs, HEAD and raw
Git index. Native S1/A were captured once per taxon before integration; these
are a newly declared continuous law, not authenticated historical A bits.

The producer retained all six BOKE/BUS/SOLSOE83 × Betula/Ulmus cases and complete
coverage in every case. It returned **refuse_unresolved** after its shared
160-second integration allowance. None of the eighteen full coefficient widths
meets 1e-9; none has a usable positive lower bound. All thirty saved-reference
checks remain uncertified under both the absolute and original correspondence
criteria. These broad enclosures cannot support normalized prediction or score
propagation. They must not be substituted for the qualified finite-mass result.

| Owner | Producer K full width, approximate | Producer B1 full width, approximate | Saved leaves |
| --- | ---: | ---: | ---: |
| BOKE / Betula | 4.6893e6 | 1.2473e18 | 22 |
| BOKE / Ulmus | 6.4747e6 | 1.0324e18 | 21 |
| BUS / Betula | 4.5967e6 | 1.2746e18 | 16 |
| BUS / Ulmus | 6.3373e6 | 6.1868e17 | 16 |
| SOLSOE83 / Betula | 4.7575e6 | 1.2909e18 | 69 |
| SOLSOE83 / Ulmus | 6.5760e6 | 1.1726e18 | 62 |

The global frontier closed every initial domain before refinement, then spent
most refinement work on the largest weighted-factor widths. All endpoint-Q
roots remain initial. The limiting issue is the cost and breadth of interval
high derivatives across the two-dimensional domains, not absent source geometry.
The run charged 329 attempted panels, 15,617 reserved / 15,589 completed nodes,
646 derivative boxes and 207 leaf reservations; an interrupted split retained
its closed parent, leaving 206 actual saved leaves.

The independent observer replayed the saved leaves with its own geometry,
quadrature and aggregation. It verified source/prefix ownership, complete
partitions, every retained result flag, work accounting and reference comparison.
Its own enclosures also fail all eighteen widths and positive-lower-bound gates.
Thus **accounting_verified=true** coexists with **refuse_unresolved**; no true-
integral precision, historical geometry, vegetation accuracy or field acceptance
is claimed.

Producer session 58309 / terminal 0db88e exited zero in **161.54 s**, peak RSS
**144,523,264 B**, with **186,842 B** across its three products and stdout/time
logs. Observer session 61255 / terminal ef4ab8 exited one for the explicit
numerical refusal in **70.39 s**, RSS **143,327,232 B**, **35,899 B** total.
Both respect their original 180 s / 768 MiB / 5 MB bounds. Producer products
are under `artifacts/physical-core/spatial-field-forward/continuous-receiver/study/`,
with adjacent `study.stdout.txt` and `study.time.txt`; the observer is under
`artifacts/verification/continuous-receiver-study/`. Exact rational endpoints
and all failed width/reference decisions remain in those closed products.

Both commands used the shared environment with `PYTHONDONTWRITEBYTECODE=1`,
`-B` and OPENBLAS/OMP/MKL/NUMEXPR/VECLIB thread counts set to one:

```sh
/usr/bin/time -l .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.continuous_receiver.study \
  --repository "$PWD" \
  --protocol "$PWD/reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/protocol.json" \
  --output "$PWD/artifacts/physical-core/spatial-field-forward/continuous-receiver/study"
/usr/bin/time -l .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.continuous_receiver.verification \
  --repository "$PWD" \
  --protocol "$PWD/reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/protocol.json" \
  --study-output "$PWD/artifacts/physical-core/spatial-field-forward/continuous-receiver/study" \
  --output "$PWD/artifacts/verification/continuous-receiver-study/verification.json"
```

These locations belong to the completed run; another invocation requires fresh
owned outputs. An unchanged rerun or a larger time/tolerance allowance would
not answer a new question. A useful next numerical route must address the
observed derivative/conditioning cost or derive informative continuous bounds
by a different justified calculation before prediction propagation.


## Analytic receiver-angle contraction

The internal `continuous_receiver.angle_moments` primitive supplies a different
representation of the same captured-A law. It does not change the original
receiver radius, source annulus, anchors, exponent or six owners. The complete
two-dimensional refusals above remain unchanged. The fixed-input receiver-angle
study below evaluates this representation on the original six frozen owners.

Write `delta=|b|²−|a|²`, `N=|a+b|²`, `D=|a−b|²`, `c=a·b` and `C0=ND`.
The original angular mean gives

```text
F(w) = h'(sqrt(w))/sqrt(w) = -2 delta D / [4(w-c)²+C0]^(3/2).
```

Translate the source point `(r cos(phi),r sin(phi))` by the receiver-edge
vector `(R,0)` and call its displacement polar coordinates `(d,theta)`.
Then `r²=R²+d²+2Rd cos(theta)`, `r sin(phi)=d sin(theta)` and
`r dr dphi=d dd dtheta`. Consequently the original radial correction is exactly

```text
J = integral (2d/pi) exp(-A d^(1/8)) F(R²+d²+2Rd cos(theta)) sin²(theta) dd dtheta.
```

For the explicitly supported `L>3R` domain, displacement support is complete:
`0<=d<=2R` uses angles from zero to `acos(-d/(2R))`; `2R<=d<=L-R` uses
all angles from zero to pi; and `L-R<=d<=L+R` uses angles from
`acos((L²-R²-d²)/(2Rd))` to pi. Displacement distance is not a replacement
source radius. No collar, tail or contact mass is omitted.

Set `w0=R²+d²`, `v=2Rd cos(theta)` and `W0=4(w0-c)²+C0`. Expanding
`(1+q)^(-3/2)`, where `q=[8(w0-c)v+4v²]/W0`, through powers zero to five
leaves a degree-ten angular polynomial. The implementation integrates that
finite function with its own Taylor derivatives. It does not label those
derivatives as derivatives of the full original F. With `B=2R(L+R)`,

```text
qbar = 2B/sqrt(C0) + 4B²/C0 < 14/15
T = (3003/1024) qbar^6 / (1-15qbar/14)
absolute whole-J remainder <= (L+R)² |delta| D T / [C0 sqrt(C0)].
```

The geometric majorant applies to every angle and displacement; `S<=1` and
`integral_0^pi sin²(theta)dtheta=pi/2` bound its entire original-domain error.
Certified root lower bounds keep this inequality outward. On the unchanged
frozen geometry, the bounds below apply to both retained taxon A values.

| Geometry | Uniform q upper bound, approximate | Whole-J absolute remainder upper bound, approximate |
| --- | ---: | ---: |
| BOKE | 0.000339408 | 5.636e-22 |
| BUS | 0.000248408 | 5.301e-23 |
| SOLSOE83 | 0.002069562 | 5.465e-18 |

All are below `epsilon/256`. This is a rigorous truncation bound, not a bound
on the still-unevaluated one-dimensional quadrature error. A complete coefficient
certificate must widen the summed finite-polynomial J by this global radius in
both directions exactly once.

The angular primitives satisfy `M0=(theta-sin(theta)cos(theta))/2`,
`M1=sin³(theta)/3` and
`(m+2)Mm=sin³(theta)cos^(m-1)(theta)+(m-1)M_(m-2)` for `m>=2`.
Outer tails retain negative odd moments. The inner parameterization
`d=2R sin(eta)`, `eta=pi*t^8/2` removes the contact root; its exact measure
factor is `32R²*t^7*sin(eta)*cos(eta)`. The outer parameterization
`d=-R cos(theta)+sqrt(L²-R²sin²(theta))`, `theta=pi*t` removes inverse-angle
endpoint singularities. Full-angle displacement bands remain dyadic and bounded.
Equal-norm anchors give exact `J=0`, including noncoincident antipodal anchors;
original Geometry validation and the original Q/K calculation remain required.

Dimensionless scaling is essential on the fixed absolute 96-bit lattice.
The implementation multiplies by the exact scalar `1/C0` before reciprocation,
then uses `(-2 delta D/C0)/sqrt(C0)` and the dimensionless denominator.
It avoids an intermediate reciprocal near `1e-33` that the absolute lattice
cannot resolve. A synthetic large-anchor point control narrows the interval
from approximately `1.77e-7` to `5.05e-29` without increasing arithmetic precision.
Independent polynomial-annulus identities for `F(w)=1,w,w²`, moment identities,
contact/outer endpoint derivatives, signed tails and original admission guards
provide focused controls. These establish the representation and remainder,
not success within the original 160-second work / 180-second process,
768 MiB / 5 MB study limits or any of the eighteen `1e-9` coefficient goals.

The opt-in population and [fixed-input protocol](continuous-receiver/receiver-angle-moments.json)
retain the original shared frontier, eighteen final-width goals and all numerical
resource ceilings. Their one-dimensional certificates separate the finite J sum
from the whole-J remainder. A saved-leaf observer derives cosine primitives,
Horner angular polynomials, cap Jacobians and complementary coefficients
independently; it never calls the producer's changed moment helper. Both sets of
actual coefficient bounds and width/positivity flags must pass before a precision
or usable-denominator claim. Overlap alone establishes consistency.

The maintained producer and observer are the modules
`continuous_receiver.angle_moments.study` and
`continuous_receiver.angle_moments.observe` under
`bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward`.
They require committed source, all four package imports from that checkout,
the authenticated 3,915-byte retained input freeze and fresh root `artifacts/`
outputs. The reader interprets canonical rational geometry strings directly;
the original result and protocol predecessors are checked as opaque bytes.
No target or saved native-reference value enters this study. An external
180-second whole-process supervisor, final native peak-RSS and all-output byte
checks remain required in addition to the internal alarm and shared 160-second
integration clock. The original posthoc RSS policy does not imply an OS memory
quota. The execution evidence below is separate from these source-free controls.

## True survival endpoints and monotone ring bounds

The actual wide two-dimensional certificates motivate a different continuous
bound. The prospective [monotone-ring protocol](continuous-receiver/monotone-rings.json)
fixes the same 128 nested rings and all six owners. It reuses the already
captured A values and existing fixed training covers/PPE. No new prefix capture,
projection, source inversion, point forecast or old 768-call integration repeats.

The angular Q formula is the survival function of the distance of U+D from
the receiver centre, where U is uniform on the receiving disk and D has positive
isotropic displacement density derived from exp(-A*d^(1/8)). Integrating the
disk-overlap fraction by parts gives the stated Q integrand. Its weight
`2*sin²(phi)/(1-2*t*cos(phi)+t²)`, with t=R/r, integrates to pi; at r=R its
removable limit is `1+cos(phi)`. Therefore Q lies in [0,1] and strictly decreases
for A>0: each true annulus mass is Q(r_i)-Q(r_(i+1))>0. Independent derivations
using both the positive displacement measure and the weight's monotone
likelihood ratio agree. No contact mass or collar is omitted.

Since h has a fixed-sign derivative, its endpoint extrema bound the coefficient
on each ring. For each exact lower or upper ring weight a_i, evaluate

```text
sum_i a_i (Q_i - Q_(i+1))
  = a_0 Q_0 + sum_(i=1..n-1) (a_i - a_(i-1)) Q_i - a_(n-1) Q_n
```

before interval arithmetic, retaining each shared Q once. Compute complementary
weights 1-h and affine deposition weights c2+(c1-c2)*h before evaluation too.
This preserves cancellation and signed source-cover inputs. Proven probability
and monotonicity constraints can tighten raw Q intervals; they cannot substitute
for the raw endpoint precision check or imply jointly attainable endpoints.

The maintained ring-bound module passes **23 synthetic controls in 5.55 s**,
with configured Ruff, formatting and strict types. These include exact shared-Q
complement/constant-cover laws, signed covers, interrupted-child parent retention,
case-local caps, the common clock and a complete six-by-129 degree-seven
polynomial population with 5,418 node evaluations. No actual Q endpoint was
integrated for these controls.

The endpoint full-width goal 1e-10 is auxiliary. The original eighteen
coefficient full-width targets remain 1e-9; finite-ring variation can leave them
unresolved even if all endpoints qualify. Informative, independently valid wider
bounds can instead support conservative prediction and score ranges. Centre
and spatial forwarding must use the same continuous K; direct pollen remains
its saved finite reference. All eighteen count-free contexts close before the
already exposed observations are parsed. The source/prediction/scoring consumers now pass 31 controlled cases (15
source guards, two fake-frontier closures and fourteen prediction/score controls).
They preserve all 774 endpoint dispositions, eighteen contexts and fifty-four
family slots, with separate precision and usable-deposition decisions. Strict
source ownership and frozen prediction-file reopening are checked. These are
controlled source qualifications; no actual Q study has yet run.
The original 180 s / 768 MiB / 5 MB limits, 160-second shared work allowance
and per-case work ceilings remain unchanged.


The independent true-ring observer now passes 53 constructed source/numerical/
full-packet controls, plus three closed-file/source-epoch I/O checks. It derives
its own Q geometry, endpoint leaf enclosures, telescoped coefficients, affine
prediction ranges and every score/aggregate. The full consumer selection passes
**393 tests in 54.22 s** (54.79 s process wall time, 164,036,608 B peak RSS).
All fifteen new Python paths pass configured lint, formatting and strict types.
Independent metadata-only binding agrees on all six owners, 774 exact endpoints
and nine raw source files. The earlier synthetic Hellinger expectation ignored
the final square-root lattice granularity; only that fixture threshold changed
to the primitive-derived 2^-48. The last unattempted leaf reservation also has an
explicit refusal control. No actual true-Q integration or study observer has
run at this source-qualification checkpoint.


## Raw-width true-ring study: valid predictions, unresolved ranking

The true-Q producer and independent fixed-leaf observer both consumed frozen
`3626a75d66f304eea734642014cbeb99d13ee9b0`. Consumed source, all nine input
identities, HEAD and the raw Git index remained unchanged through both terminal
results. All six cases retain complete 129-endpoint partitions: **774 endpoints,
18 prediction contexts and 54 family dispositions**, without a dropped or
reweighted row. Each case has positive K/B1/B2 lower bounds, permitting the
continuous centre and spatial deposition/normalization calculations.

The observer returns **passed / accounting_verified=true** for independently
valid complete continuous-law prediction and score bounds. This is a separate
claim from numerical resolution: **zero of 774 raw Q widths** reaches 1e-10,
**zero of eighteen coefficient widths** reaches 1e-9, and every pairwise metric
range includes zero. The independent observer's own precision flags are also
false. Its success does not relabel those failed precision or ranking criteria.

| Quantity | Independent continuous-law range, approximately |
| --- | ---: |
| Centre equal-place MAE / TV | [0.026509806, 0.470843876] |
| Spatial equal-place MAE / TV | [0.026195808, 0.470274473] |
| Centre minus spatial MAE / TV | [-0.443764666, 0.444648067] |
| Centre minus spatial Hellinger | [-0.378525817, 0.379318643] |

Displayed decimals illustrate the saved exact rational endpoints. Direct-pollen
MAE/TV remains the unchanged finite reference 0.220493174. Its comparisons with
both physical families are unresolved too. The intervals concern the explicitly
reused captured-A law and fixed source covers/PPE/geometry; they do not establish
historical floating-bit reproduction, measured vegetation or field accuracy.
The older qualified finite-mass separation remains its own distinct result.

The producer exits zero, session 3666 / terminal d8998b: **162.21 s** process
wall time, **143,392,768 B** peak RSS, **875,594 B** across the three scientific
products and stdout/time logs. It records 1,886 attempted panels, 13,202 reserved /
13,195 completed nodes, 1,886 derivative boxes and 1,330 leaf reservations.
The closed partitions contain 1,329 saved leaves; the interrupted split keeps
its parent. These are within the original 180 s / 768 MiB / 5 MB bounds.

The observer exits zero, session 16466 / terminal 6296ef: **76.62 s** process
wall time, **147,996,672 B** RSS and **98,369 B** total output. It independently
replays every present endpoint partition and derives its own constrained Q,
complementary coefficients, centre/spatial predictions, all scores and aggregates.
Interval overlap is correspondence; its own enclosures carry its independent
validity claim. Producer and observer expressions need not yield identical widths.

The actual command pair uses the same shared environment, -B/no bytecode and
all five numerical thread counts at one:

```sh
/usr/bin/time -l .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.continuous_receiver.ring_study \
  --repository "$PWD" \
  --protocol "$PWD/reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/monotone-rings.json" \
  --output "$PWD/artifacts/physical-core/spatial-field-forward/continuous-receiver/monotone-rings"
/usr/bin/time -l .venv/bin/python -B -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward.continuous_receiver.ring_verification \
  --repository "$PWD" \
  --protocol "$PWD/reports/science/pollen-reconstruction/spatial-field-forward/continuous-receiver/monotone-rings.json" \
  --study-output "$PWD/artifacts/physical-core/spatial-field-forward/continuous-receiver/monotone-rings" \
  --output "$PWD/artifacts/verification/continuous-receiver-monotone-rings/verification.json"
```

Exact endpoint/leaf records are in `certificates.json`; count-free prediction
ranges close in `prediction-ranges.json` before the old observations are parsed;
all fifty-four scores and summaries are in `result.json`. Adjacent stdout/time
logs and the independent `verification.json` retain actual execution facts.
These are completed-run locations; an unchanged repeat is not justified.

The remaining numerical obstacle is allocation of finite work. Each Q(R) received
three leaves but still has raw width about 5.5–5.7; every Q(L) remains one leaf
with width about 0.0011–0.0026. Meanwhile 43–46 interior endpoints per case were
refined, and their largest remaining raw widths are about 14–21. The controller
therefore spends work on huge raw intervals even when proved probability/
monotonic constraints and small telescoping coefficients make their effect on
the intended coefficients small. A geometry-only contribution-priority correction
is being assessed on these closed certificates; no larger budget, relaxed
precision, score-selected parameter or unchanged integration retry is adopted.


## Geometry-only contribution priority

The closed-certificate diagnosis supports a changed scheduler rather than an
unchanged retry. The separate [contribution protocol](continuous-receiver/coefficient-contribution.json)
keeps the same captured law, sources, 129 boundaries per case, full population,
all precision diagnostics and resource limits. The existing raw-width strategy
and its immutable protocol remain available unchanged by default.

Let k, l and u be the telescoped coefficient vectors for K and the lower/upper
B1 forms. Complementary B2 uses k-u and k-l before evaluation. Endpoint j has
sensitivity s_j=max(|k_j|,|l_j|,|u_j|,|k_j-u_j|,|k_j-l_j|), so priority is
s_j times its constrained Q width. The endpoint sensitivities are one; interior
sensitivities are differences of neighboring h bounds. Geometry is cached once;
only the selected case's mathematical constraints and priorities change after
both child certificates close. No observation, source cover or score enters
this priority.

For each of the five fixed forms, sum_j |c_j|*width(Q_j) is its rectangular-Q
full-width contribution. The explicit stopping target EPS/16 bounds this Q
uncertainty only. Fixed-ring h variation and outward arithmetic remain separate;
the original 1e-9 full coefficient and 1e-10 raw endpoint flags are unchanged.
A broad raw endpoint at the contribution stop retains an explicit unresolved
reason. Case-local resource ceilings still freeze only that owner, and all 774
initial domains precede any refinement.

The combined selection passes **432 controls in 60.18 s** (60.73 s process,
167,215,104 B RSS), with configured lint, formatting and strict types on all
fifteen Python paths. Thirty-seven scheduler/algebra controls include raw-default
trace equality, five exact spreads, objective differences, geometric caching,
refusal/cap/interruption behavior and refinement below the auxiliary raw target.
Seventy-three independent controls check the optional profile, stop reasons,
full populations and independent Q-spread diagnostics. The sole failed added
packet fixture had inconsistent refusal metadata; only that fixture field was
corrected. Root's remaining two test-style findings were import order and
comparison orientation, corrected without mathematical change. The independent
reader also matches the actual fixed source metadata for the new profile without
integrating Q. No contribution-profile study had run at that source-qualification checkpoint. The following execution records the subsequent result.


## Contribution study: independently separated continuous-law scores

The changed scheduler resolves the numerical aggregate ordering within the
newly declared continuous captured-A law. Both actual jobs consumed committed
`a53992eaaeddbfb7278ec99231cc2a03be2fb0ae` and the fixed
[contribution protocol](continuous-receiver/coefficient-contribution.json).
All nine scientific inputs, consumed source, HEAD and raw Git index stayed
unchanged through both terminals. This reuses the same exposed 18 contexts and
54 family slots; it adds no observations, fits, point forecasts, age processing,
parameter search or native prefix capture.

The independent observer derives these exact-rational enclosures; displayed
decimals below are outward-rounded illustrations:

| Quantity | Independent continuous-law range |
| --- | ---: |
| Centre equal-place MAE / TV | [0.205958100, 0.205958114] |
| Spatial equal-place MAE / TV | [0.204811464, 0.204937773] |
| Centre minus spatial MAE / TV | [0.001020327, 0.001146649] |
| Centre minus spatial Hellinger | [0.000710966, 0.000802777] |

All three family pairs are separated for every reported metric. MAE and TV are
the same two-component loss, not independent confirmations. Direct-pollen
MAE/TV remains the saved finite reference 0.220493174; centre and spatial both
use the same certified continuous K with the fixed source covers/PPE. The
separation is a numerical ordering of these exposed development observations,
not a sampling-confidence interval, independent vegetation validation or
universal ecological ranking. Interval endpoints need not be jointly attainable.

The place-level result retains its negative findings:

| Place | Centre MAE / TV | Spatial MAE / TV |
| --- | ---: | ---: |
| BOKE | [0.247605375, 0.247605392] | [0.244114921, 0.244469530] |
| BUS | [0.253097679, 0.253097689] | [0.253148134, 0.253172390] |
| SOLSOE83 | [0.117171245, 0.117171260] | [0.117171337, 0.117171398] |

BOKE supplies the aggregate improvement. Spatial forwarding is strictly poorer
than centre forwarding at BUS and SOLSOE83 under these bounds. No place, window,
failed auxiliary precision criterion or less favourable result is removed.

All six geometry/taxon cases retain complete partitions at all 774 endpoints,
positive coefficients and all eighteen usable prediction contexts. **Zero raw
endpoint targets and zero declared coefficient-width targets pass.** The five-form
Q-uncertainty target also remains unmet in every case. These flags stay false
in both producer and independent observation: informative score bounds do not
imply 1e-9 coefficient accuracy or by itself settle other method obligations.
The fixed 128-ring h envelope and remaining Q uncertainty limit that stronger
claim. The coefficient full-width target belongs to this declared
numerical study; it is not a universal gate on unrelated inherited acceptance
criteria, which must be assessed on their own original terms. The original two-dimensional refusal, raw-width broad result, eight-ring
diagnostic and qualified finite-mass context remain unchanged.

Producer session 40473 / terminal d40cd5 exits zero in **162.13 s**, peak RSS
**142,196,736 B**, **890,464 B** total output including stdout/time. It charges
1,863 attempted panels, 13,041 reserved / 13,034 completed nodes, 1,863 derivative
boxes and 1,319 leaf reservations; closed proofs retain 1,318 leaves. All six
case backend reasons remain `wall_seconds`.

Independent observer session 28646 / terminal 43d826 exits zero in **78.53 s**,
peak RSS **148,307,968 B**, **118,405 B** total output. It verifies complete
source/case/partition/work/forecast/score/aggregation accounting and recomputes
its own Q, complementary coefficients, affine deposition and metrics. Its own
centre-minus-spatial MAE/TV range is exactly
`[0.00102032786791026..., 0.0011466485000264496...]` as a decimal illustration;
the saved rational strings are authoritative. The corresponding Hellinger
illustration is `[0.0007109660197353096, 0.0008027760124864743]`.
All original 180 s / 768 MiB /
5 MB resource limits pass for both jobs.

Commands are the same `ring_study` and `ring_verification` invocations shown
for the raw-width study, with protocol `continuous-receiver/coefficient-contribution.json`
and fresh owned products under
`artifacts/physical-core/spatial-field-forward/continuous-receiver/coefficient-contribution/`
and `artifacts/verification/continuous-receiver-coefficient-contribution/`.
The producer closes `certificates.json` and `prediction-ranges.json` before
parsing target observations, then writes all scores and summaries in `result.json`.
Adjacent stdout/time files and the independent `verification.json` retain the
literal execution. No unchanged repeat is justified by this qualified result.

This completes the stated continuous-law score-separation subquestion. Static
radii, source chronology/taxon/denominator/parameter transfer, fixed training
inversions and previously exposed targets remain assumptions. Historical A bits, source-complete physical reconstruction, measured vegetation,
untouched confirmation and qualified scientific review remain open. The later
receiver-angle study separately evaluates strict coefficient precision on the
same frozen captured-A geometry; it does not change the ring-profile flags.

## Exact elementary ranges on the frozen receivers

The continuous arithmetic now intersects its Taylor enclosures with the exact
global ranges of sine and cosine, and the bound
`|sinc^(n)(z)| <= 1/(n+1)`. The latter follows by differentiating
`sinc(z) = integral_0^1 cos(t*z) dt` and integrating `t^n`.
The rational bounds are rounded outward before intersection, preserving the
existing 96-bit lattice and all original tolerances.

A paired comparison isolated this change on 24 fixed seven-node unit panels:
the six original receivers, each with Q(R), Q(L), and both first-band Duffy
triangles. Every new enclosure lay inside its accepted-main enclosure.
Their full widths were respectively 43.07–43.41%, 20.33–20.73%, 5.977–6.001%
and 7.299–7.353% of the original widths. This comparison took 14.38 seconds;
it did not certify a complete integral.

An actual adaptive evaluation at Git revision `88e319b915703026e41cf1802c52caa20effad93`
then called the maintained `enclose_population` API on the original frozen
six geometries and attenuation coefficients. The recovered input freeze was
3,915 bytes, SHA-256
`c32b78b844f31d11e587bcc69a91cb50bb8fae943ee37f0cad057b4b6c807c4f`.
No native prefix was recaptured. All six owners, 84 complete integration
domains and 203 saved leaves were retained when the shared 160-second work
deadline was reached.
The complete process took 160.132312 seconds, below its separate 180-second
process cap, used 172,212,224 bytes peak RSS and wrote 163,847 bytes.
Every case retained its `wall_seconds` refusal.

| Coefficient | New full-width range across the six owners | New/historical width |
| --- | ---: | ---: |
| K | 1.9952e6–2.8322e6 | 43.07–43.41% |
| B1 and B2 | 8.9883e16–2.3316e17 | 14.53–18.76% |

Displayed widths and ratios are rounded; the closed certificates retain exact
rational values.

The historical adaptive result used revision `6ea7d2e1` and a different timed
work allocation. This same-input comparison does not isolate the cause of its
entire adaptive width difference; the paired fixed panels above do isolate
the elementary-function change. All 18 final `1e-9` width tests and all 18
positive-lower-bound tests still failed. These bounds do not support normalized
predictions or close the continuous coefficient-precision requirement.

The independent observer replayed all six owners, 203 leaves and 9,443 fixed
nodes using its own geometry and Peano assembly. Accounting passed; its own
18 coefficient-width tests remained unresolved. It took 67.866 seconds and
168,312,832 bytes peak RSS. HEAD, index, consumed sources, the original freeze
and closed producer proofs stayed unchanged through both executions. The
fixed-input evaluation and observer are distinct from native-environment
qualification of the original recapturing study command. Their raw results,
certificates and driver remain under
`artifacts/verification/continuous-receiver-analytic-ranges/`; earlier refused
studies, later score-separation evidence and all physical/source limitations
retain their original scopes. No prediction, refit or score was produced.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Matched whole-place-excluded predictions retain all family metrics; their corrected numerical ranges are identified separately from superseded historical endpoints. The fixed 128-ring finite-mass refinement separates aggregate scores in its own conditional context. Independently replayed continuous captured-A contribution bounds separate all three aggregate family pairs on the same exposed support; BOKE drives the improvement, while spatial remains poorer at BUS and SOLSOE83. The receiver-angle study separately certifies all eighteen strict coefficient widths and positive lower bounds for six frozen captured-A cases.

**Unsupported claim.** Measured or jointly fitted vegetation field, untouched confirmation, unconditional spatial superiority, coefficient accuracy outside the six-case captured-A law, authenticated historical floating-kernel bounds, jointly attaining aggregate endpoints, qualified historical basin/core geometry or field accuracy.

**Actual verification performed.** The original producer froze predictions before scoring; independent checks covered source IDs, denominators, folds, projection, formulas and all scores. The finite-mass refinement checked all 768 ring outcomes. The historical two-dimensional, raw-width true-ring and contribution studies retain their independent accounting and distinct precision flags in the sections above. The contribution observer independently separated all nine aggregate pair/metric comparisons. The receiver-angle producer at `59b7165c8871dcb810f2b8d77f32ae215861398e` and observer at `d7ec2f4127420e06369246034a69cfbfedfbce43` close all six cases; the observer independently replays 281 leaves and passes all eighteen width and positivity criteria. Their actual resource observations, exact rational bounds and fixed protocol are linked in the receiver-angle section. This editorial summary does not rerun those consumers.

**Remaining input or review.** Static radii, BUS coordinate ambiguity, inherited source-panel completeness, source chronology/taxon/denominator/parameter transfer and two-stage anchor inversion remain assumptions. The corrected original eight-ring centre-versus-spatial comparisons remain unresolved; finite-mass certificates and later continuous-law results keep their own scopes. Strict coefficient precision is qualified only for the six frozen captured-A cases, without historical-A, native-environment or field qualification. Resolver: Analyst for a predeclared numerical/spatial model question; source and vegetation-reference experts only for historical geometry, ecological accuracy or an admitted field interpretation. Reopen when: A broader numerical claim needs declared support and independently checked bounds; historical or field claims require exact core/geometry support and independent measured targets.

**Cause category.** assumption|algorithm/numerical|comparability

**Consequence.** Retain the matched development comparison and conservative ranges, including per-place negative findings and common geometry dependence.

**Precise next acceptance route.** Reuse the qualified continuous-law score separation and six-case coefficient bounds within their fixed scopes. Keep historical, field, source and review criteria separate. A stronger numerical question requires a justified changed method, prospective bounds and an independent actual consumer; no unchanged retry or target-score tuning.

**Negative or refused result.** No original context or family was dropped: all 54 scores remain. Original eight-ring aggregate centre-versus-spatial comparisons are unresolved. BUS and SOLSOE83 spatial forwarding remain poorer. Source-free continuous probes, the original two-dimensional six-case study and the raw-width true-ring study retain their precision refusals; the latter has zero of 774 raw-endpoint and zero of eighteen coefficient-width successes, with unresolved ranking. Contribution scheduling separates aggregate ordering but still fails its raw-Q, coefficient-width and Q-spread criteria. The receiver-angle observer's earlier 10/18 and 17/18 width results remain refused; its final 18/18 result changes neither those flags nor the original thirty saved-native-point diagnostics. No tolerance/resource increase, target correction or ecological winner was adopted.

**Matched denominator.** Three physical places, 147 native accounts, 59 selected and 88 outside six frozen windows. Three/two/six-taxon source panels project to literal Betula/Ulmus: 18 target contexts and 54 outcomes across three families. Finite-mass refinement: 128 rings × six geometries = 768 calls. Historical true-ring population: six owners, 774 endpoints, eighteen positive prediction contexts and 54 family dispositions. Receiver-angle verification: six cases, 84 domains, 281 leaves, eighteen independent width and positivity passes; zero new observations, predictions or scores.

Retained evidence: [reports/science/pollen-reconstruction/spatial-field-forward/result.json](result.json), [reports/science/pollen-reconstruction/spatial-field-forward/scores.csv](scores.csv), [reports/science/pollen-reconstruction/spatial-field-forward/radial-envelope/protocol.json](radial-envelope/protocol.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
