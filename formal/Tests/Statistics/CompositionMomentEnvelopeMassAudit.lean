import Pollenomics.Statistics.CompositionMomentEnvelopes

open Pollenomics.CompositionMoments Pollenomics.CompositionMomentEnvelopes

example (draws : List WeightedVector) (total : Int)
    (closed : ∀ row ∈ draws, row.a+row.b+row.c+row.d+row.e = total) :
    momentMass draws = (draws.map fun row => row.weight).sum * total * total :=
  momentMass_fixed_total draws total closed

#print axioms Pollenomics.CompositionMomentEnvelopes.momentMass_fixed_total
