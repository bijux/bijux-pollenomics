# Exact margins for represented parameter correspondence

The retained LandClim author profile, published parameter candidates and their
31-row correspondence are identified by SHA-256 before a fresh calculation.
Their bytes are retained evidence; matching them does not establish source
truth, taxon equivalence, ecological accuracy or permission to substitute a
parameter profile. The existing publisher remains unchanged, and its retained
report can be reproduced byte for byte under its documented runtime.

The published matching rule requires equal represented fall speed and an alpha
(relative pollen productivity, RPP) distance no greater than the source owner's
`0.00050001` display threshold. For each author target, the account reports
all compatible candidates, each exact inclusion margin `t - |a-p|`, and all
nearest excluded candidates with the same FSP and their margin `|a-p| - t`.
Equality is admitted; equal-distance competitors are all retained. Other FSPs
are excluded categorically and counted separately, rather than assigned a
numeric PPE margin. The account reports whether the full mapping is unique
and one-to-one. Fall speed is represented in m/s; RPP and SD margins use the
RPP scale.

For nonnegative variance `v`, displayed SD `s` and tolerance `t`, the exact
rule `|sqrt(v)-s| <= t` is equivalent to

```
max(0, s-t)^2 <= v <= (s+t)^2.
```

The decision uses these exact rational inequalities, including equality; its
lower and upper variance margins are on the squared RPP scale. When `s < t`,
the lower bound zero is imposed by the nonnegative root domain, so a zero lower
variance margin does not itself mean the tolerance is saturated. The square root
itself need not be rational. A separate 12-decimal rational enclosure bounds
it and hence the signed tolerance margin; that enclosure is not substituted
for the exact squared decision. Exact equality to the printed SD is claimed
only when `v = s^2`. The full source account reproduces the retained 31 pair
identities and its 28 within/3 outside SD classifications under the frozen
threshold. The values do not explain the three SD differences or authorize a
new source profile.

Run an on-demand account from the repository root:

```sh
python -m bijux_pollenomics_dev.source_completion.parameter_correspondence \
  --repository .
```

An optional `--tolerance` is a nonnegative finite decimal and is a hypothetical
sensitivity scenario, not a new publication rule. When it changes, SD margins
remain associated with the retained published pair even if the alpha matching
becomes ambiguous or incomplete. Inputs are read once per file and checked
against retained digests; this is not an atomic multi-file acquisition or a
replay of the original source study. The pure rational helpers assume trusted
local inputs.
