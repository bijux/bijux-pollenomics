# Reference conversion cycles

For strictly positive taxon productivities A, B and C, an oriented ratio A/B composed with B/C gives A/C. The same B appears in both edges: uncertain reference values must be drawn jointly before conversion. In the synthetic paired states (A,B,C)=(2,1,3) and (2,10,3), both conversions are 2/3. Incorrectly combining A/B from the first state with B/C from the second yields 20/3, a ratio not produced by either declared joint state. This does not assume a probability distribution for B.

For a declared oriented closed cycle, exact ratios multiply to one when mutually compatible. `cycle_consistent` checks |product−1| against an explicit nonnegative tolerance; `(2,3,1/6)` passes at zero tolerance and `(2,3,1/5)` fails. A passing cycle is necessary for these exact ratios to share a common scale, not proof of source accuracy. A discrepancy identifies inconsistency in the cycle, not which study is wrong. `convert_via_shared` and the cycle checker reject zero or negative productivity; zero handling requires a different scientific model.

These are exact synthetic algebraic controls for #2174, not a source-qualified Swedish conversion graph. Native concepts, reference identities, editions, units, rights, joint calibration uncertainty and effects on regional requests remain necessary before any scientific conversion or closure.
