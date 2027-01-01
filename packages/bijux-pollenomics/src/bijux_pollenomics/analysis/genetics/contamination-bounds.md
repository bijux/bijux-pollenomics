# Contamination and ancestry contrasts

For two reference populations with stated allele frequencies p₀ and p₁, a
two-source ancient frequency is `(1−θ)p₀+θp₁`, where θ is in [0,1]. The
observation model is `p_obs=(1−η)p_ancient+ηp_contaminant`, with each
contamination fraction and contaminant frequency in [0,1]. For two individuals
the target is the first θ minus the second. The checker enumerates a finite,
explicit joint roster of reference frequencies, individual ancestry and
contamination states. It admits a state only when both predicted frequencies
lie inside the stated closed observation intervals, then returns exact attained
contrast minima and maxima with their full joint-state witnesses. It does not
assemble independently chosen marginal endpoints. An empty compatible set
means incompatibility only within the declared roster and observation model.

With p₀=0 and p₁=1, ancient ancestry 1/5 with zero contamination produces
observed frequency 1/5. Ancient ancestry 4/5 with η=3/4 and contaminant
frequency zero produces the same observation. If a second clean individual's
ancestry is 1/2, these two jointly admitted states give contrast −3/10 and
3/10, respectively. A conflicting second observation has no feasible state in
this roster. These exact rational witnesses are synthetic; they do not claim
that either state describes a particular genome.

For fixed source and contaminant frequencies, the difference between two
ancient-frequency predictions is multiplied by `(1−η)`. With η=99/100 it is
attenuated by 1/100; at η=1 it is exactly zero regardless of ancient ancestry.
This is a conditional boundary result, not a universal contamination
threshold for all observations, multiple loci or coupled evidence. A real
analysis needs rights-qualified sequencing and contamination estimates, source
population frequencies, uncertainty and joint observation assumptions. An
ancestry contrast is not a direct measure of settlement or cultivation.
