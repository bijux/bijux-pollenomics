# Joint conditioning on chronology order

For an explicitly weighted joint law P and admission event A with P(A)>0,
`P(E|A)=P(E∩A)/P(A)`. This equals P(E) exactly when E and A are independent;
a feasible but unweighted scenario list does not supply these probabilities.

Take independent fair binary ages U,V and admit A={U≤V}. The accepted pairs
(0,0), (0,1), (1,1) each have conditional probability 1/3. For E={U=V},
P(E)=1/2 but P(E|A)=2/3: admission and E are dependent. Conditional
marginals are P(U=1|A)=1/3 and P(V=1|A)=2/3. Recombining those marginals
independently gives P(U=V)=4/9 and assigns probability 1/9 to the excluded
pair (1,0); neither is the admitted joint law. The represented order is a
synthetic increasing calendar coordinate, not an inferred age ordering.

`condition_order` enumerates exact binary joint masses and refuses zero-mass
admission or a non-normalized law. It advances the joint-admission control in
#2134. Real chronology draws, source controls, shared calibrations and a
qualified probability law remain necessary for a Swedish uncertainty result.
