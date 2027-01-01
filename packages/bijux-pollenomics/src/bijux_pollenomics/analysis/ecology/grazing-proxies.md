# Synthetic grazing, fire and proxy fibers

For each declared unit-duration period, a synthetic joint history specifies a
shared site and chronology, nonnegative grazing `g`, fire `f`, climate forcing
`c`, and open cover `x[t+1]=a*x[t]+g[t]+f[t]+c[t]`, constrained to `[0,1]`.
It supplies fungal productivity `p`, common recovery `r` and charcoal
background `b`, with dung signal `r*p*g` and charcoal signal `r*f+b`.
These are explicit response assumptions, not empirical calibrations. Finite
histories retain the same recovery and chronology across proxy channels;
separate observations are not assumed independent. For stated interval
observations, the consumer enumerates the admissible joint histories, returning
attained extrema and all witnesses for total unit-period grazing and fire.
Missing proxy observations are distinct from zeros, and incompatible data
produce an empty result.

| Site | Period | Evidence used | Source qualification |
| --- | --- | --- | --- |
| synthetic-lake | one unit period | cover, hypothetical dung and charcoal | synthetic; no Swedish source assigned |
| Långhultamyren, Halland (central and marginal sequences) | report age–depth scale | report displays pollen, *Sporormiella* and sedimentary charcoal | candidate only: sample identity, channel matching, permissions and proxy calibration not established |

At open cover `1/2`, vegetation alone admits grazing totals `0` through `1/2`.
A fungal observation `1/2` with known productivity 1 separates `g=1/2` from
the zero-grazing alternative. If productivity can instead be 1 or 2, it
also admits `(g,f,p)=(1/4,1/4,2)`, so grazing spans `[1/4,1/2]`. A
qualified zero-background charcoal observation of zero excludes this second
history in the stated family. Conversely, when charcoal background can vary,
`(g,f,p,b)=(1/2,0,1,1/4)` and `(1/4,1/4,2,0)` have identical open cover,
fungal signal and charcoal signal; independently qualifying background zero
excludes the former. The [sensitivity figure](grazing-proxies.svg) is generated
by `python -m bijux_pollenomics.analysis.ecology.grazing_proxies` with the
package source on `PYTHONPATH`; both endpoints come from the consumer.

A [Halland county report on Långhultamyren](https://www.lansstyrelsen.se/download/18.68fbc90d193243b379e48fef/1732528432358/Reconstructing%20Ecosystem%20dynamics%2C%20Fire%20History%20and%20long-term%20anthropogenic%20impact%20at%20L%C3%A5nghultamyren%20Nature%20Reserve%2C%20Halland%2C%20Southwest%20Sweden.pdf)
shows pollen, *Sporormiella* and charcoal and describes a calibrated age–depth
model. It provides a candidate site, not an admitted joint dataset. The report
distinguishes central and marginal sequences; physical sample matching,
underlying counts, source permissions, taxon response, shared chronology and
proxy transport/recovery calibrations remain unqualified here. The represented grazing intensity is not a livestock count,
and the example does not establish historical fire or human causation.
