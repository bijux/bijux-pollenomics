# Source-owner deletion in a pooled REVEALS panel

`source_account(repository, output, checker)` in the BÖKE pilot's
`owner_deletion` module uses the maintained native sample and point-age source
owner, the pinned request, and the actual REVEALS execution/reader. It binds the
three selected sample IDs, their literal two-taxon counts, the common taxon axis,
and the PPE and deposition values used by the source consumer. It returns the
source and request identities, producer hashes, exact input representations and
checked comparisons. Source use follows the public Neotoma packet and its
additional notices; this does not establish historical sample membership,
physical core geometry or vegetation truth.

Each represented owner is a native **sample** from one core. The explicit
four-position word repeats the first sample twice solely to illustrate a
hypothetical repeated input: it is not a new core or an independent ecological
replicate. Each action records the ordered word and removed positions. An
occurrence action removes the selected position; an owner action removes all
positions with that owner ID. The checker verifies that the ordered word has
exactly each declared multiplicity, contains only declared distinct owners,
and has the selected owner at the selected index. Reordering is allowed only
when the index and word remain consistent. The calculation retains one common
axis and response pair across the named owners.

For represented unclosed first-taxon mass `A`, total `T`, removed first mass
`u` and total removed mass `m`, the deleted-minus-included share has numerator
`A*m-u*T` and positive denominator `T*(T-m)` when `0 <= m < T`. The Lean
checker computes the source-row sums and selected deletion count, requires
these inequalities, and checks the claimed numerator and denominator. Its
algebra theorem proves the cross-product identity. Equal-share deletion is
invariant when `A*m = u*T`; deleting all mass is refused. Lean certifies the
represented integer common-scale rows, not Python's source parsing, rational
encoding, floating-point execution or the true physical provenance.

For owner `i`, let `a_i` be its first mass, `t_i > 0` its corrected total and
`r_i` its occurrence count. Its closed share is `p_i = a_i/t_i`, its pool
weight is `w_i = r_i*t_i/T`, and `T = Σ r_i*t_i`. Termwise cancellation gives
`w_i*p_i = r_i*a_i/T`; summing the finite roster gives
`Σ w_i*p_i = (Σ r_i*a_i)/T = A/T`. Lean proves the positive-denominator
cross-product for every member of the finite roster and identifies the
common-denominator numerator sum; Python
computes and checks the normalized rational sum. Lean does not directly prove
the rational division or Python encoding. The independent equal-owner and
equal-occurrence means use different declared
weights; none is a replacement for the other. The retained source baseline is
checked against the actual pooled and equal-sample host outputs on the same
support. The six hypothetical actions are also compared with the actual
unrounded REVEALS consumer, within the explicitly tested binary64 tolerance.
The exact rational account uses the represented binary64 PPE and deposition
values, not an error enclosure for physical responses.

The local checker accepts at most 64 owners, 4,096 word positions and 2,048-bit
input numerators, denominators and common scale. Every input owner must have
positive total represented mass; this restriction permits each owner share to
be defined. These are computational admission limits, not biological bounds.
The source reader's before/after checks do not establish an atomic snapshot or
exclude a change and restoration between reads.
