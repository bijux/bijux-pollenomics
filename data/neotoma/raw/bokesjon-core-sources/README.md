# Bökesjön public core sources

Official Neotoma metadata retrieved on14November2026 binds pollen dataset54001
and dating dataset54000 to site28872, collection unit39241, handleBOKE.
[source.json](source.json) records exact URLs, retrieval times, sizes and hashes.
The two dataset-declared pollen DOI records are retained separately, with every
rights notice, including the newer Local Contexts Open to Collaborate notice.

Attribute the Neotoma Paleoecology Database, European Pollen Database and
Marie-José Gaillard-Lemdahl. Attribute the selected LANDCLIM chronology to
Anna-Kari Trondman. The public pollen metadata declares
[CC BY4.0](https://creativecommons.org/licenses/by/4.0/);
[Neotoma V.2025 policy](https://www.neotomadb.org/data/data-use-and-embargo-policy)
separately covers its public data, including the dating record. These source
licenses do not release the privately supplied BOKE workbook or grant scientific
endorsement.

The dating download supplies29 controls with their native age labels. They
are not sample-age uncertainty bounds. The source core GPS, collection date,
water depth and device remain unreported; a lake-centre site point is not measured
core GPS. This packet does not establish an ancient shoreline, regional
representativeness, a qualified taxon/PPE profile or independent vegetation accuracy.

[basin-sources.json](basin-sources.json) is a separate authored extraction of
selected modern-area/radius facts and exact citation locators for conditional
static-circle sensitivity. It is not an original provider response or an ancient
shoreline measurement. The original HTTP metadata manifest above still identifies
its six source bodies; the basin card retains its own scientific scope.

## Review dating observations

Run the source-audit reader from a clean checkout with the retained inputs:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot \
  --repository /path/to/checkout \
  --output /path/to/checkout/artifacts/bokesjon-source-audit
```

In `metadata.json`, `chronology.dating_control_review` lists the measured
age and its original type, errors and material alongside the control fields,
with a separate control ID for each observation. It groups equal source depths
and flags decreases in reported radiocarbon ages at adjacent dated depths.
The reported source thickness is retained; no depth-interval convention is
inferred. Those flags do not calibrate dates or establish sample-age bounds.
The public-data attribution above applies; the private workbook is not needed.

The same review reports the nearest eligible observed control depth centres
surrounding the three declared pilot depths (290, 300 and 305 cm), then repeats
the comparison with each neighboring control omitted separately. Eligibility
here is the source's Carbon-14, radiocarbon-years-BP and terrestrial plant
macroremains labels; multiple controls at the same centre remain distinct.
The full bracket must retain unique control 117457 at 287.5 cm and unique
control 117458 at 312.5 cm as its nearest neighbours before omission scenarios
are reported. A missing omission target, missing side or intervening eligible
control yields no common bracket. Each omission also requires the documented
fallback control identities at 267.5 or 317.5 cm. This is a depth-support
screen, not a calibrated fit,
sample-age interval, membership calculation or claim about the original fit.
A qualified alternative fit still requires an explicit calibration curve,
control eligibility, fitting method, replicate-depth treatment and support rules;
these inputs and qualified chronology review are listed as not supplied to this
audit.
