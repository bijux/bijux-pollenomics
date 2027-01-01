# Paired direction before and after projection

Keep each exact signed model vector, its componentwise nonnegative clipping,
and the subsequent closure as distinct layers. A negative raw value is not a
physically admissible cover estimate merely because a projected vector can be
formed. The shared axis and common raw denominator must be independently
qualified before comparing a real pair.

For the synthetic three-component signed vectors
`x=(2/5,3/5,0)` and `y=(1/2,−1/2,1)`, both raw sums are one and the first
component rises by 1/10. Clipping changes y to `(1/2,0,1)` and closure changes
it to `(1/3,0,2/3)`, so that component falls from 2/5 to 1/3, a reversal of
1/15. If both vectors are already nonnegative and closed, clipping and closure
change neither direction. An all-nonpositive vector has zero projected total
and is refused instead of being normalized to zero. The calculation uses exact
fractions; it is neither a finite-precision error bound nor evidence that a
Swedish model produced a negative value.

This advances the signed-versus-projected component obligation in #2155.
Qualified local solutions, taxonomy, common denominators and source-linked
site results remain required for interpretation.
