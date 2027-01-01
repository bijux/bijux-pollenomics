# Synthetic focusing and lake mass balance

For nonnegative observed accumulation `Y=fD`, the focusing factor `f` is
strictly positive and atmospheric deposition `D≥0`. If `f∈[a,b]` with
`0<a≤b`, the sharp attainable interval is `[Y/b,Y/a]`. Independent
calibration `a=b` identifies `D` within this model. If `a=0<b` and `Y>0`, the
upper bound is unbounded as positive `f` approaches zero; zero observed
accumulation still forces `D=0`. The checker rejects an empty positive family.

For a complete finite joint family of deposition and focusing states, the
checker retains only pairs satisfying the observation and returns the global
minimum `|f−1|` with an attaining pair; an incompatible observation returns no
witness. For `Y=2`, `(D,f)=(1,2)` has deviation 1, while adding `(2,1)` gives
an attainable no-focusing deviation 0. This is an exact finite-family bound,
not an assertion that focusing is the only explanation.

For a closed finite lake with normalized area weights `w`, atmospheric input
`D` and internal redistribution `R`, `Y=D+R` and `ΣwR=0` imply
`ΣwY=ΣwD`. No external import, export or unmodeled sink is included. Local
cores need not equal local deposition even when this lake-wide identity holds:

| Synthetic core | Atmospheric input | Redistribution | Core accumulation |
| --- | ---: | ---: | ---: |
| 1 | 3 | −1 | 2 |
| 2 | 1 | 1 | 2 |

Equal area weights give mean 2 for both quantities. The checker rejects
negative local accumulation and nonconserving redistribution. A figure of
these values can be regenerated from the repository root:

```sh
mkdir -p artifacts
PYTHONPATH=packages/bijux-pollenomics/src python -m bijux_pollenomics.analysis.lra.observation.transport.focusing > artifacts/focusing.svg
```

Actual representativeness requires source-qualified atmospheric inputs,
core geometry, sediment transport, chronology and export assumptions. This
synthetic lake does not establish any observed Swedish focusing factor.

For the conditional control requested by #2207, hold vegetation and its
atmospheric deposition fixed by assumption at `D=1`. Changing only focusing
from `f=1` to `f=2` changes modeled core accumulation from 1 to 2. This is a
witness that a deposition-setting change can mimic a change in the sediment
record without a change in the specified atmospheric input. It does not show
that a real basin changed, nor that vegetation alone determines input. A
source-qualified Swedish basin, dated hydrology, independent chronology,
receptor history and permitted matched observations remain necessary.
