# A bounded synthetic minimax kernel comparison

For nonempty compact cover and kernel spaces C and K and continuous finite
loss L(c,k), the maximum over K is continuous in c (uniform continuity on
C×K), and the minimum over C exists by compactness. This establishes existence,
not historical truth or validity of the kernel family.

For a synthetic dimensionless model take C=[0,1], K=[a,b]⊆[0,1] and
L(c,k)=(c−k)². For fixed c the worst k is an endpoint; therefore the worst loss
is `max((c−a)²,(c−b)²)`. The triangle inequality gives
`max(|c−a|,|c−b|)≥(b−a)/2` for every c. The midpoint c*=(a+b)/2 attains
this lower bound, proving the exact global optimum `(b−a)²/4`. This is a
lower and upper certificate on the whole continuous domain, not a grid search
or a solver convergence claim. For [0,1], c*=1/2 and the optimum is 1/4; both
endpoints attain the worst loss. A point estimate fitted only at kernel 0 is
c=0 and has loss 1 under the feasible kernel 1.

| Joint kernel interval | Point-only cover | Minimax cover | Worst loss |
| --- | --- | --- | --- |
| [0,1] | 0 | 1/2 | 1/4 |
| [1/4,3/4] | 1/4 | 1/2 | 1/16 |
| [1/3,1/3] | 1/3 | 1/3 | 0 |

The exact implementation rejects empty, reversed or unbounded/non-unit
intervals and values outside its model domain. Noncompact C or K do not by
themselves prove nonexistence, but the compactness argument above then does
not apply; an undefined forward response is not a finite loss. The interval
is an assumed joint kernel family, not a source-qualified physical fall-speed
range. Maintained REVEALS transport, units, observational loss and justified
Swedish kernel bounds remain needed before applying this model. This example
relates to #1287, #2576 and #2169 without replacing the maintained estimator.
