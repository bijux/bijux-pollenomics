# IntCal20 native and bracketing operators

The saved ABBO physical-rate profile invokes the unmodified rbacon 4.0.2
native sampler with the explicitly selected rintcal 1.4.2 IntCal20 directory,
`normal=FALSE`, `t.a=3`, `t.b=4`, and `postbomb=0`. The declared three-column
curve has SHA-256
`0e03064baac546e7b67fca62b8e2365deabd8ee0a66881ad93aeb83e1c423eed`;
the corresponding full curve has SHA-256
`974a66649f2ac8a53e6c99e256b019ac6982f999b12dcf7193162d4c1c09168e`.
The profile pins the rbacon archive at
`be84e057411fde7bfad86af9f1148285ca10adf64af18331a08703ed8f95aa42`.
The upstream rbacon and rintcal distributions declare GPL version 2 or later.
The source-control and pollen use rights remain those in the original protocol.
The source package and curve are supplied separately and are not vendored here.

A separately named observer captures and authenticates the three-column bytes,
requires a strictly increasing age axis, and chooses the two enclosing rows.
At a knot it selects the interval beginning at that knot, except that the last
endpoint uses the final interval. It linearly interpolates the mean and the
reported uncertainty column independently using exact rational arithmetic.
It refuses extrapolation. This is a declared bracketing operator; it does not
replace the native sampler's operator or change previously saved outputs.
An optional adjacent-bracket adapter checks the returned knot identities and
endpoint convention with a caller-trusted Lean executable. Source authenticity,
Python encoding and interpolation values remain separate from that check.
A combined optional adapter also checks the returned mean and uncertainty with
the linear-bracket executable and verifies the reported interpolation weight.
The represented equations have unique outputs between their endpoint values;
nonnegative endpoint uncertainty stays nonnegative. The caller supplies both
checker binaries, and source authenticity and host encoding remain assumptions.

In the pinned native source, the 5,000–15,000 BP row selection and branch
comparisons produce a different between-knot operator. The comparison uses
both source columns in the Student-t determination energy. A controlled
native-source observer finds equal means and uncertainties at the 2,001 knots
from 5,000 through 15,000 BP, but energy differences above `1e-10` at 1,919 of
the 2,000 midpoint pairs. At 14,999.999999 BP, native and enclosing-bracket
mean/sigma are approximately 12,596.9999988/39 and
12,594.9999992/38.0000002. The exact branch boundaries use the source's
scale-dependent comparison tolerance; neither a rounded display nor an assumed
universal absolute tolerance defines that rule.

For synthetic Poz-4514 values `y=8000`, measurement error `35`, `a=3` and
`b=4`, two candidate calendar ages 8,817.5 and 8,822.5 BP have native squared
residual/variance ratios `1/1625` and `1/1666`; enclosing-bracket ratios are
`9/1666` and `25/1666`. The positive Student-t energy is increasing in that
ratio, so the two operators reverse the ordering on this controlled example.
These are hypothetical age arguments, not two fitted chronologies.

The native-source regression test accepts separately supplied, hash-verified
rbacon archive and curve paths. It compiles an observer around the unmodified
native classes, exercises the full knot/midpoint set, boundary neighborhoods,
the t-determination and a changed-curve control, and runs no sampler. The
separate Lean checker establishes the exact bracketing equations on decoded
integer witnesses; its limits and consumer connection are described in the
[formal workspace](../../../../formal/README.md). Neither check authenticates
historic execution receipts, estimates the effect on the saved conditional
posterior, chooses the intended upstream interpretation, or establishes a
chronology or ecological error. The earlier failed run and later conditional
sampler qualification retain their original scope.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The represented enclosing-bracket equations have unique interpolated outputs between their endpoints; the retained native-source comparison reports a different between-knot operator for the stated calibration range.

**Unsupported claim.** An authenticated historical sampler execution, a quantified change in the saved posterior, an upstream interpretation decision, or a chronology or ecological error.

**Actual verification performed.** The account and its retained native-source regression test were inspected. The test records the stated knot and midpoint comparison; the separately supplied source archive and curve were not rerun for this qualification.

**Remaining input or review.** Source authenticity, host encoding and the effect on the saved conditional posterior require their own evidence. Resolver: calibration-source and chronology reviewers. Reopen when: The pinned external sources and historical execution are authenticated and a matched posterior comparison is completed.

**Cause category.** source custody | numerical operator | scientific review

**Consequence.** Keep the native and enclosing-bracket operators distinct; do not substitute the formal bracket result for a native sampler result.

**Precise next acceptance route.** Verify the pinned external source bytes and execution receipts, then compare the operators in a controlled posterior analysis before assessing any scientific effect.

**Negative or refused result.** The bracketing observer refuses extrapolation; the controlled operator comparison does not establish which interpretation is intended.

**Matched denominator.** The retained native-source test compares 2,001 knots and 2,000 midpoint pairs from 5,000 through 15,000 BP; its two candidate ages are a synthetic example, not two fitted chronologies.

Retained evidence: [physical-rate protocol](physical-rate-protocol.json), [sampler accuracy result](sampler-accuracy-result.json), [formal workspace](../../../../formal/README.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
