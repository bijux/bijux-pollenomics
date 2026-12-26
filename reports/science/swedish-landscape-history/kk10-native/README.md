# Original KK10 scenario: bounded Nordic source check

[Native receipt](native-receipt.json) · [Packed Nordic sample](nordic-sample.npz) · [Raster comparison](raster-check.json)

[100–350 BP point-label check](window-100-350.json) · [350–700 BP point-label check](window-350-700.json)

The admitted file is the original KK10 preindustrial anthropogenic land-cover change scenario, not a renamed OpenLand predictor or a later hybrid. Source: Kaplan, Jed O.; Krumhardt, Kristen M. (2011), *The KK10 Anthropogenic Land Cover Change scenario for the preindustrial Holocene*, [PANGAEA 871369](https://doi.org/10.1594/PANGAEA.871369), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The deposited archive identifies its `land_use` variable as the total fraction of each five-arcminute grid cell under any land use. It is not cereal cover, observed pollen, or a direct estimate of open vegetation.

The 18,564,827,802-byte native `KK10.nc` file has local SHA-256 `88f1fc02479286df18cc5eb9273bcd335120ebe4714a8f6ce77aa22665ee6bef`. This fingerprint identifies the locally inspected bytes; it is not a publisher-supplied checksum or independent authentication. The extracted coordinate arrays contain 4,320 longitudes and **2,160** latitudes, at five-arcminute center spacing. A pole-to-pole span of 180° contains 2,160 five-minute intervals; 2,180 such intervals span 181°40′ and cannot describe the same global latitude lattice. The catalogue description says 4,320 by 2,180, but the source of that wording has not been confirmed with the provider. The actual inspected variable is `(7901, 2160, 4320)`, and the native time array contains all 7,901 annual labels from 8000 to 100 BP, with BP relative to 1950. The corresponding 100 BP endpoint is 1850 CE. The separate year labels omit zero; no assumption about ambiguous ancient year labels or a post-1850 continuation follows from the index.

The retained sample covers 216 × 336 native cells whose centers are 54.0417–71.9583° N and 4.0417–31.9583° E, at 8000, 4050 and 100 BP. This bounded Nordic area includes foreign areas and water; it is not a Swedish land intersection. Native packed values use signed 16-bit integers, fill −32768, valid packed range 0–10000 and a float32 scale of approximately 0.0001. Fill is preserved before scaling and denotes missing source data, not a water classification. At 63.0417° N, 18.0417° E the three packed source values are 96, 737 and 1136; transposing the relative Nordic axes instead selects 68.0417° N, 13.0417° E with 126, 127 and 127. The shape and sentinel checks reject that transposition. These examples illustrate the source scenario, not observed land-use history.

The h5py and netCDF4 interfaces agree on the packed samples and decoded masks; forward and reversed chunk traversals agree. A separate Rasterio/GDAL raster interface agrees on all 217,728 packed values in the three slabs, including fill, when native coordinate centers and reversed raster-row order are used. Its inferred southwest center differs from the native array: approximately (4.042602° E, 54.066698° N) versus (4.041667° E, 54.041667° N). The cause has not been established; the inferred affine is not used as authority for native membership. These interfaces may share lower-level NetCDF/HDF5 libraries and do not provide independent source truth or ecological validation.

At the native center 63.0417° N, 18.0417° E, the readers also agree on all 250 source points labelled [100,350) BP and all 350 labelled [350,700) BP. Their equal-weight packed-value summaries decode to approximately 0.1121524 and 0.1073083 of the whole cell. These are means of annual *point labels* under a declared equal-weight convention, not evidence that each point is an annual interval mean or that pollen and land-use support is matched. A missing source point refuses the summary; no interpolation is performed. The two intervals have disjoint boundary ownership.

No separately qualified historical coastal land mask is admitted here. Coastal membership is unresolved, and a fill value cannot decide whether a cell is water. The publisher describes fractions of the entire cell; converting a coastal fraction to an area of *land* requires independently qualified land geometry. As a sensitivity control, a 0.3 fraction over a 100 km² cell gives 30 km² under a whole-cell denominator and 18 km² under a 60 km² land-only denominator. A whole-cell interpreted area greater than available land requires investigation. These are conditional arithmetic examples, not measurements from the source.

The file supplies one archived scenario. It does not by itself recover six study variants, an ensemble spread, data after 1850, a pollen-window average or independent agreement with pollen. Those comparisons remain unsupported unless their separate source identities, physical and temporal support and assumptions are qualified.

With the locked optional reader dependencies installed, use the original source file without copying it into the repository. Replace `<path-to-KK10.nc>` with the locally acquired source:

```sh
uv sync --locked --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev --python 3.11
uv run --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev python -m bijux_pollenomics_dev.source_completion.land_use.kk10.native \
  --source <path-to-KK10.nc> --output artifacts/kk10-native
uv run --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev python -m bijux_pollenomics_dev.source_completion.land_use.kk10.raster \
  --source <path-to-KK10.nc> --sample artifacts/kk10-native/sample.npz > artifacts/kk10-raster-check.json
uv run --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev python -m bijux_pollenomics_dev.source_completion.land_use.kk10.raster \
  --source <path-to-KK10.nc> --window 100 350 --row 1836 --column 2376 > artifacts/kk10-window-100-350.json
uv run --package bijux-pollenomics-dev --extra land-use-netcdf --no-dev python -m bijux_pollenomics_dev.source_completion.land_use.kk10.raster \
  --source <path-to-KK10.nc> --window 350 700 --row 1836 --column 2376 > artifacts/kk10-window-350-700.json
```

The inspected runtime used Python 3.11, NumPy 2.4.6, h5py 3.16.0, netCDF4 1.7.6, Rasterio 1.4.4 and GDAL 3.10.3; the execution lock SHA-256 was `9f949942fad7aa5de5c9112e88ad34d1d3c417640a3b6a497555e3dc025126da`. The native receipt also records the calculation-owner hash. The native producer refuses a different size or digest and writes the receipt last. Pre/post source and reader hashes detect changes but do not provide an atomic snapshot. An abrupt interruption may leave an incomplete output directory without a receipt. Output identities and reader versions may depend on the locked runtime and platform.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The locally fingerprinted native file supports the reported axes, packing and bounded scenario sample under the stated decoding.

**Unsupported claim.** These checks do not validate historical land use, a coastal land mask, independent pollen agreement, post-1850 values or a multi-scenario spread.

**Actual verification performed.** The native file was hashed before and after inspection; two native interfaces and the GDAL raster interface were compared over the retained slabs, with synthetic axis, packing, chunk-order and interruption controls.

**Remaining input or review.** Catalogue dimension wording, ancient year-label interpretation and coastal land geometry remain unresolved. Resolver: source and geometry custodians. Reopen when: authoritative source clarifications and a permitted historical land mask are available.

**Cause category.** data|comparability|qualified review

**Consequence.** Do not infer domestic land area, local use, model agreement or later windows from these bounded source values.

**Precise next acceptance route.** Reconcile an independently qualified historical land mask and temporal conventions before matching model estimates to Swedish land or pollen windows.

**Negative or refused result.** Native fill remains missing; the inferred GDAL affine and later hybrid years are not admitted as equivalent native data.

**Matched denominator.** One native scenario; three annual slices across 216 × 336 Nordic source cells, not an inventory of Swedish sites or land.

Retained evidence: [native receipt](native-receipt.json), [bounded sample](nordic-sample.npz) and [raster comparison](raster-check.json).
<!-- scientific-verification-and-limits:end -->
