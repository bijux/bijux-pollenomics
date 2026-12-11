# Dags Mosse laboratory and retained chronology correspondence

The [1984 University of Lund radiocarbon report](https://doi.org/10.1017/S0033822200006767),
pp. 393–394, describes Dags Mosse Series II samples collected in 1982. It
places the three depths below the bog surface at the time of the investigation;
they are not independently established depths in the later Neotoma composite
core or ROOTSI worksheet. These are conventional radiocarbon ages, not
calibrated calendar ages or modeled pollen-sample ages.

| Laboratory ID | Source depth (cm) | Calculated midpoint (cm) | Radiocarbon age BP | δ13C (‰) | Material |
| --- | ---: | ---: | ---: | ---: | --- |
| Lu-2106 | 503.5–506.5 | 505 | 7010 ± 70 | −29.9 | Coarse detritus gyttja, rootlets |
| Lu-2107 | 493.5–496.5 | 495 | 7000 ± 70 | −27.5 | Coarse detritus gyttja, reed rootlets |
| Lu-2108 | 446–449 | 447.5 | 6970 ± 70 | −28.1 | Reed peat |

Göransson's comment in the report gives rapid accumulation, penetrating
rootlets in the first two assays, or both as possible explanations for the
similar ages. It says the Lu-2108 horizon date agrees with other studies; this
is not proof that it is unbiased. No contamination adjustment or sedimentation
rate is derived here.

A separate [source-bound comparison](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/dags_mosse/laboratory_correspondence.py)
reads the existing Neotoma download snapshot dated 1 April 2026, SHA-256
`dbaa23a3d1db9a3cdeda52c68573fd90e5f7054996fb732e6b3b21975a4564eb`.
It identifies dataset 4011, site 3077 and collection unit 3884. The collection
unit references chronology 30604; the separate chronology 30605 is labelled
Giesecke et al. 2014 (MADCAP), with calibrated-BP model ages and 21 controls.
Both chronology records assert the default flag, so that flag alone does not
resolve the selection. All 21 geochronology laboratory-number fields in 30605
are null. No published assay can be matched by laboratory ID in those 30605 controls.

One 30605 control, 96590, records **6970 ± 70 radiocarbon years BP** at depth
547.5 cm. Its raw age and symmetric error match Lu-2108 numerically, but its
depth differs by 100 cm from the published interval midpoint. The two other
published age/error pairs have no exact numerical counterpart among those 21
controls. A numerical coincidence is not a laboratory or specimen match; it
neither establishes a composite-depth transformation nor authorizes applying a
100 cm offset. Neotoma model age, raw geochronology age and publication assay
remain distinct. This is a retained snapshot, not a fresh API result.

A source-owner crosswalk is still needed to connect the sampling campaigns,
composite-core depth and workbook samples. The separate site-coordinate conflict,
source use permissions, chronology validity and qualified scientific review
remain open. No control, coordinate, calibration or chronology is changed. The
publication is cited for factual source interpretation; its PDF is not copied
or redistributed here. The associated numerical tests check source identity and
refuse treating a null lab ID as a match; they do not verify the source paper or
prove physical sample identity.
