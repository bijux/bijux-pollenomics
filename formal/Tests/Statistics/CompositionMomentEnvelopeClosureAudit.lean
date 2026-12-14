import Pollenomics.Statistics.CompositionMomentEnvelopes

open Pollenomics.CompositionMoments Pollenomics.CompositionMomentEnvelopes

example (draws : List WeightedVector) (scale tolerance : Int)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (closed : momentMass draws = 55*scale)
    (ab : 3*scale-tolerance ≤ moment draws WeightedVector.a WeightedVector.b)
    (bc : 3*scale-tolerance ≤ moment draws WeightedVector.b WeightedVector.c)
    (cd : 3*scale-tolerance ≤ moment draws WeightedVector.c WeightedVector.d)
    (de : 3*scale-tolerance ≤ moment draws WeightedVector.d WeightedVector.e)
    (ea : 3*scale-tolerance ≤ moment draws WeightedVector.e WeightedVector.a)
    : 5*scale ≤ 20*tolerance :=
  closed_horn_error_radius draws scale tolerance valid closed ab bc cd de ea

#print axioms Pollenomics.CompositionMomentEnvelopes.closed_horn_error_radius
