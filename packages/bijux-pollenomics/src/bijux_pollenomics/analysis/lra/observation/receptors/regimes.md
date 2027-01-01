# Period-specific receptor response support

For each requested basin and half-open time interval, retain its declared
physical receptor class and compare it with response records explicitly
qualified for the same basin, class and entire interval. No matching response
is unsupported; multiple responses remain ambiguous rather than selecting one
by fit. One matching record yields supported **within the supplied response
roster**. Every request retains its identity and disposition.

A synthetic mixed history has basin A as lake on [0,1) and peat on [1,2).
A lake-only response qualified for A on [0,2) supports the first request and
leaves the peat request unsupported. A lake response for another basin cannot
fill the gap, and two competing responses do not become an arbitrary winner.
The checker records caller-supplied source identifiers but cannot authenticate
source rights, physical validity, the completeness of the response roster or
the environmental classification. A matching label is not a proof of physics.

This advances the mixed-history refusal obligation in #2169 without running a
peat or lake model. Actual Swedish basin histories, response formulations,
time support, wind assumptions and deposition evidence remain required.
