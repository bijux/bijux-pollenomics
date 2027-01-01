# Soil recovery, fallow and conversion under a finite model

The synthetic model has finitely many equal-area cells with integer soil states
`0 ≤ s ≤ S`, a finite annual horizon, nonnegative integer depletion `r` and
recovery `g`, and a nonnegative yield table. Each active cell is cultivated
(`u=1`) or fallow (`u=0`), with transition `s' = s − r u + g(1−u)`; a move
outside the soil bounds is refused. An initially inactive cell can be activated
once and then remains active. It does not recover before activation. Annual
harvest plus specified external imports must meet the stated annual target.
The checker enumerates all such action sequences and returns complete witnesses;
if the search cap is reached, it refuses an incomplete optimization certificate.

With one active cell, `S=r=g=1`, yields `(0,1)`, no imports and annual targets
`(1,0,1)`, the unique feasible sequence is cultivation, fallow, cultivation.
Its minimum fallow is one cell-year. Consecutive cultivation fails because the
second year's state cannot sustain its target. With one additional initially
inactive cell and targets `(1,1)`, one newly converted cell is necessary and
sufficient without imports; one unit imported in the second year reduces the
minimum conversion to zero. A first-year target of three is infeasible for two
unit-yield cells. These minima are global only over the declared finite model.

For any indefinitely repeated feasible period with C cultivation and F fallow
years, exact return to the starting state requires `r C = g F`. If `r+g>0`,
the fallow fraction is `r/(r+g)`; if both vanish, any fraction is possible.
When `g=0<r` a periodic schedule cannot cultivate; when `r=0<g` it cannot
fallow. A finite initial reserve can support cultivation before exhaustion.
The average identity is necessary but not sufficient under within-period
state bounds: with `S=r=g=1` and initial state 1, C,C,F,F has the required
average but violates the lower bound, whereas C,F,C,F is feasible.

This model assumes rather than establishes soil transitions, yields, imports,
cell areas and production targets. Qualified soils, climatic and yield data,
land ownership, historical population demand and trade evidence are needed
for a real application; cereal pollen alone does not identify a fallow cycle.
