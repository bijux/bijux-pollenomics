# Swedish receptor response support

The private comparison uses 21 occupied calendar windows from the retained
Bussjösjön transfer case, Neotoma dataset 53995 and chronology 38418. Each
comparison uses the same 21 conditional pollen counts, productivity values,
fall speeds and sample support for both receptors. The input is the larger-grass
proxy scenario with its original sparse-zero and partition hypotheses.
`Cerealia-t` remains a parameterised proxy. The comparison supplies no accepted
terrestrial pollen denominator, open-land fraction or observed cereal estimate.

## Response and cutoff

The neutral branches of the maintained DISQOVER 0.9.14 implementation retain two
source conventions. The lake LOESS integral receives the nominal 69 m radius.
The archived 2 m ring schedule ends at 68 m and normalizes by that ring's
disk area. The peat point response uses the 138 m diameter as its inner
distance. These dimensions describe the metadata scenario only. The calculation
uses the 50 km and 100 km cutoff arguments as distances, with declared wind
speeds of 2, 3 and 4 m/s. Historical wind height,
wind direction and the unidentified “whitehorse” shorthand remain unqualified.

At the declared 3 m/s, the 0–100 cal BP window has 1,018 counts across the
conditional panel and a sum of absolute changes of 1.470127 percentage points at
50 km and 1.561847 at 100 km. The `Cerealia-t` proxy rises from 4.050660 to
4.705469% and from 4.167711 to 4.864153%, respectively, on switching from the lake
branch to the peat branch. Those changes follow from the response selection on
fixed inputs and establish no land-use change.

An independent isotropic displacement calculation uses the neutral GPM survival
law `S(d)` with diffusion 0.12 and turbulence 0.25. For radius `r` and centre
cutoff `C`, the fraction outside the cutoff lies between `S(C+r)` and `S(C−r)`.
The triangle inequality gives these bounds at every receptor point and therefore
also for an average over the disk. In the 3 m/s scenario the 50 km bounds are
55.8842–55.8954% for the 0.006 m/s Filipendula parameter and 0.29709–0.29769% for the
0.060 m/s `Cerealia-t` parameter. At 100 km they are 53.0201–53.0259% and
0.17555–0.17574%, respectively. The bounds apply to represented radial response
under the named law. Floating-point evaluations are rounded here, and they
supply no donor abundance, cross-border attribution or error bound for the
historical lake LOESS. An independent finite-annulus quadrature checks the slow
settling enclosure. Agreement of the two branches gives no physical calibration.

## Historical source decisions

Two LandClim I workbooks record the same seven row positions with both lake and
bog labels across their source periods. The product keeps all 70 claims,
including blanks with their own refusal reason, and preserves each original
workbook cell. Workbook agreement supplies neither distinct physical basins nor
an independently dated lake-to-peat transition. No labelled or blank period
has a qualified physical receptor to enter a regional or local fit. The private
comparison assigns zero newly admitted non-lake profiles to both routes.
Aquatic vegetation, catchment input, cross-border support and suitable
transitional physics remain unresolved.

## Private replay

Use the reviewed Swedish publication bridge from the depositional-context
inventory and a checkout with the development package's `source-register`
extra. The built-in source authority requires bridge revision
`709ecd310da53739a260dd4afb924eefbc88f427` with its exact manifest and CSV.
Set `BRIDGE` to that private bridge directory.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.receptor_response \
  --publication-bridge "$BRIDGE" --output artifacts/swedish-receptor-response
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.receptor_response \
  --publication-bridge "$BRIDGE" --verify artifacts/swedish-receptor-response
```

The manifest records input and execution identities, row counts, units and
limits. `deposition-regimes.parquet` holds the period decisions,
`response-functions.parquet` records the factors and settling bounds, and
`same-count-response.parquet` carries the paired percentages and signed
contrasts. Verification reopens the exact input owners and compares the full
typed tables. Keep the products and original restricted source material private.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** On the retained Bussjösjön case, changing the stated receptor branch changes conditional cover on fixed inputs. Under the separate neutral isotropic law, the omitted response differs by settling speed.

**Unsupported claim.** A valid dated lake-to-peat regime, calibrated historical transport, admitted regional or local non-lake reconstruction, or a full open-land and cereal decomposition requires separate evidence.

**Actual verification performed.** Reopened 21 retained windows with the same counts, parameters and response supports. Compared both receptor calculations at two cutoffs and three declared winds. An independent finite-annulus calculation falls inside the separate slow-settling cutoff enclosure. Reopened the exact workbook cells and refused independently rehashed changes to historical admissions, receptor scores and cutoffs.

**Remaining input or review.** Independent physical identity, dated basin and vegetation evidence, historical wind assumptions and donor geography still require review. Resolver: Swedish deposition and regional reconstruction owners. Reopen when: the same historical receiver and period have an independently linked physical state and applicable response model.

**Cause category.** identity|assumptions|comparability|qualified review

**Consequence.** The paired differences quantify a conditional receptor sensitivity. The cutoff bounds apply to represented radial response under the declared neutral law.

**Precise next acceptance route.** Link documented time-specific receptor states and geometric supports, then test compatible transport and donor scenarios on the corresponding admitted site-window requests.

**Negative or refused result.** All 70 workbook period claims are withheld from receptor admission. No new non-lake profile enters a regional or local fit.

**Matched denominator.** One retained native dataset, 21 occupied windows, 21 conditional taxa, two cutoffs and three declared winds. Historical evidence retains seven paired workbook positions across five periods per edition.

Retained evidence: [Bussjösjön source scope](../bussjosjon-point-reveals/README.md), [parameter transfer cases](../../../../docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/README.md), [Swedish depositional context](../../../../docs/report/pollen-reconstruction/swedish-depositional-context/README.md).

<!-- scientific-verification-and-limits:end -->
