# Conditional REVEALS covariance

Fix a counted panel, physical response $K_{si}>0$, and labelled PPE $P_i>0$.
For site or count owner $s$ and taxon $i$, let
$u_i=\sum_s n_{si}/(K_{si}P_i)$, $W=\sum_i u_i>0$, and $q_i=u_i/W$.
The count and PPE derivatives are

$$
(J_s)_{ij}=\frac{\delta_{ij}-q_i}{W K_{sj}P_j},
\qquad
H_{ij}=-(\delta_{ij}-q_i)\frac{q_j}{P_j}.
$$

The closure derivative's diagonal is the sum of the other shares. This form
preserves the small positive complement when the dominant share is rounded near
one. On a two-taxon panel, both diagonals use the opposite share, so each
represented derivative column has opposite entries.

## Counting, pairing and closure

Under fixed-total multinomial counting with the plug-in proportions
$p_s=n_s/N_s$, the count covariance is
$C_s=N_s(\operatorname{diag}(p_s)-p_sp_s^\mathsf{T})$.
Its quadratic form equals $N_s\sum_i p_{si}(v_i-\sum_jp_{sj}v_j)^2$.
A result uses a count block for each declared owner to which it is sensitive.
Two geometries that reuse the same owner use the same count block. Disjoint
fixed windows or distinct collection units have independent counts only under
the declared sampling assumption. A request requires one collection-unit
parent for each native dataset. Partly overlapping memberships use the native
aliquot path when individual count owners are resolved. Fixed-window requests
with unresolved overlap are refused.

Given a symmetric PSD PPE covariance $C_P$ independent of the counting
blocks, the exact first-order result is
$\Sigma=\sum_s J_s C_s J_s^\mathsf{T}+H C_P H^\mathsf{T}$.
Each quadratic form is nonnegative by congruence, and each summand is
symmetric. Both derivative matrices have zero summed entries over the taxa
of each closed result, so the exact covariance annihilates each result's
closure vector. For signed differences with contrast matrix $L$, the
covariance is $L\Sigma L^\mathsf{T}$. If two sensitivities to one driver
are identical, that driver's contribution to their difference is zero.
Cross-window PPE terms remain present when the windows share the model's PPE
vector. Unknown count–PPE dependence requires additional cross-covariance
terms and is outside this calculation.

For a common PPE scaling direction, $HP=0$ in exact arithmetic. For the
controlled counts $[23,87]$, PPE $[1,3]$, unit factors and covariance
$PP^\mathsf{T}/64$, the exact source contribution is zero. Contracting the
represented binary64 Jacobian in rational arithmetic gives a first diagonal
of approximately $3.01\times 10^{-36}$. The raw binary64 contraction on
the checked runtime gives approximately $-3.57\times 10^{-20}$, enclosed by
the computed-Jacobian arithmetic allowance of approximately
$1.69\times 10^{-18}$. The displayed entry has unresolved sign within that
allowance. This calculation establishes neither exact floating-point PSD nor
an empirical PPE covariance. Dropping nonzero entries during conversion to
binary64 is refused before they can be interpreted as exact structural zeros.

## Conditional nonlinear remainder

The covariance above describes the derivative approximation under the
declared count and PPE model. A finite remainder bound additionally needs a
bounded perturbation domain. For count perturbations $d_{si}$ that preserve
each nonnegative fixed-total count simplex and PPE perturbations $e_i$
with $P_i+e_i\in[L_i,U_i]$ and $L_i>0$, the exact change in an unclosed
weight has linear part and remainder

$$
\ell_{si}=\frac{P_i d_{si}-n_{si}e_i}{K_{si}P_i^2},
\qquad
r_{si}=-\ell_{si}\frac{e_i}{P_i+e_i}.
$$

Sum these terms across sites to obtain $\ell_i,r_i$, and across taxa to
obtain $\ell_+,r_+$. Put $\Delta W=\ell_++r_+$ and $W'=W+\Delta W$.
The exact normalized remainder after subtracting the first-order term is

$$
\frac{r_i-q_i r_+}{W'}
-\frac{\Delta W(\ell_i-q_i\ell_+)}{W W'}.
$$

For declared $|d_{si}|\le D_{si}$ and $|e_i|\le E_i$, bound
$|\ell_{si}|$ using $(P_i D_{si}+n_{si}E_i)/(K_{si}P_i^2)$, and
$|r_{si}|$ using this bound times $E_i/L_i$. Also
$W'\ge\sum_s N_s\min_i(1/(K_{si}U_i))>0$.
Substituting these finite bounds into the two remainder terms gives a
uniform deterministic remainder on that domain. PPE moments alone supply
neither this domain nor a probability of belonging to it. The calculation
does not give nonlinear distribution or empirical interval coverage.

## Verification on the retained Krageholm panel

The active producer checks dataset 23013, collection unit 16622 and chronology
13366 against the pinned source counts and calibrated point memberships.
The 24 occupied half-open windows and the empty window are retained, as are
the two original geometry scenarios. The Betula and Poaceae PPE values and
the analyst-declared diagonal PPE covariance remain fixed. Across-window
count independence is the declared fixed-window assumption.

The numerical verification reads six exact retained input members. It runs
the maintained marginal and joint APIs and checks each cover, derivative and
covariance against independent rational arithmetic on the represented
inputs. It checks all signs of the paired contrasts, including the
cross-window blocks. Numerical acceptance uses a component-local conditional
binary64 allowance, with unit roundoff $u=2^{-53}$ and
$\gamma_{64}=64u/(1-64u)$. For these two-axis ordinary-scale inputs, the
positive normalization needs at most eight rounding factors, and the count
and PPE derivative terms need at most eighteen. The local covariance scale
uses the absolute terms before multinomial subtraction and before paired
contrast subtraction. Each count covariance cell has at most one nonzero
count-owner block. The two two-term contractions, component addition and
four-term paired contrast leave the operation depth below 64 under the
declared binary64 arithmetic model. The exact reference comparison also
checks these bounds on the retained inputs. A result whose error interval
includes zero has unresolved sign.

Run the developer environment's Python from the repository root with the
authorized staged input root.

    python reports/science/krageholm-static-geometry-sensitivity/paired_covariance.py \
      --verify-current-arithmetic \
      --source-root artifacts/krageholm/verified-numerical-inputs \
      --output-root artifacts/krageholm/current-arithmetic

This comparison has a separate receipt. The original complete-packet command
still verifies the historical independent audit, private-source support, and
terminal in addition to the numerical inputs. Those three archival members
were unavailable in this verification. Neither report supplies new source
rights, an inferred basin or chronology, or evidence of vegetation accuracy.
