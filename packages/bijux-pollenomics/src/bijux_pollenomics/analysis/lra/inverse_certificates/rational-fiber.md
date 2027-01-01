# A rational response and real feasible fibers

Consider a synthetic two-parameter ecological state `(x,z)` in `[0,1]²`, and the response `F(x,z)=x²/(1+x²)`. Both coordinates are dimensionless proportions. The denominator is at least one over the entire compact semialgebraic domain. This illustrative rational response is not a claim about an implemented REVEALS or LOVE kernel or a Swedish reconstruction.

For rational `p`, `F≤p` is equivalent to `x²−p(1+x²)≤0`; the direction follows from the positive denominator. Multiplying by an unqualified denominator, imposing an unrelated sign, extending the box to an unbounded domain, or replacing a transcendental transport kernel by this expression without an enclosure is not justified. Coefficients in the cross-product must remain linked to the same parameter state.

The global bound `x≤1` has the exact preordering certificate `1−x=(1−x)²+x(1−x)`. Both terms on the right are nonnegative on `[0,1]`. The checker validates nonnegative rational weights and every polynomial coefficient, so changing either weight invalidates this certificate. This finite certificate proves this encoded bound; it does not claim that all true semialgebraic bounds admit a certificate in an arbitrary representation.

An observation constraint supplies a sharper nontrivial bound. When `F≤1/5`, positivity gives `1/5−4x²/5≥0`; the independently checked identity `1/4−x²=(5/4)(1/5−4x²/5)` then implies `x≤1/2` because `x≥0`. The feasible endpoint `x=1/2` attains both the observation and cover bounds. Altering the multiplier breaks the exact coefficient check.

For two feasible states `(x,z),(x′,z′)`, equality of the rational responses is equivalent to `x²=x′²` because denominators are positive. On nonnegative `x,x′`, this implies `x=x′`: the target `q=x` is constant on every feasible fiber. The target `z` is not identified: `(1/2,0)` and `(1/2,1)` give the same observation with distinct `z`. This describes the full real feasible fiber, rather than only complex solutions to eliminated equations.

At observation `F=1/2`, clearing the positive denominator yields the zero-dimensional real algebraic equation `x²−1=0`: both algebraic roots `±1` are real, but only `+1` lies in the physical interval. At the incompatible observation `F=−1/2`, the equation is `3x²+1=0`, with complex roots but no real feasible root. The latter observation is outside the response range. Algebraic roots do not acquire ecological validity without domain and denominator checks.

A maintained physical response, transport and calibration inputs must be qualified independently before transferring any bound to pollen data. The construction does not approximate a transcendental dispersal kernel or establish vegetation history. Related feasible-set and exact-certificate requirements are tracked in #2549 and #2582.
