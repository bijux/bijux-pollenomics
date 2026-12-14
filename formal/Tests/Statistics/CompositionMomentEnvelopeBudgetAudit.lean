import Pollenomics.Statistics.CompositionMomentEnvelopes

open Pollenomics.CompositionMoments Pollenomics.CompositionMomentEnvelopes

example (draws : List WeightedVector) (scale : Int) (limits : HornAllowance)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (aa : moment draws WeightedVector.a WeightedVector.a ≤ 5*scale+limits.aa)
    (bb : moment draws WeightedVector.b WeightedVector.b ≤ 5*scale+limits.bb)
    (cc : moment draws WeightedVector.c WeightedVector.c ≤ 5*scale+limits.cc)
    (dd : moment draws WeightedVector.d WeightedVector.d ≤ 5*scale+limits.dd)
    (ee : moment draws WeightedVector.e WeightedVector.e ≤ 5*scale+limits.ee)
    (ac : moment draws WeightedVector.a WeightedVector.c ≤ limits.ac)
    (ad : moment draws WeightedVector.a WeightedVector.d ≤ limits.ad)
    (bd : moment draws WeightedVector.b WeightedVector.d ≤ limits.bd)
    (be : moment draws WeightedVector.b WeightedVector.e ≤ limits.be)
    (ce : moment draws WeightedVector.c WeightedVector.e ≤ limits.ce)
    (ab : 3*scale-limits.ab ≤ moment draws WeightedVector.a WeightedVector.b)
    (bc : 3*scale-limits.bc ≤ moment draws WeightedVector.b WeightedVector.c)
    (cd : 3*scale-limits.cd ≤ moment draws WeightedVector.c WeightedVector.d)
    (de : 3*scale-limits.de ≤ moment draws WeightedVector.d WeightedVector.e)
    (ea : 3*scale-limits.ea ≤ moment draws WeightedVector.e WeightedVector.a)
    : 5*scale ≤ limits.aa + limits.bb + limits.cc + limits.dd + limits.ee + 2 * (limits.ac + limits.ad +
      limits.bd + limits.be + limits.ce) + 2 * (limits.ab + limits.bc + limits.cd + limits.de +
      limits.ea) :=
  horn_error_budget draws scale limits valid aa bb cc dd ee ac ad bd be ce ab bc cd de ea

#print axioms Pollenomics.CompositionMomentEnvelopes.horn_error_budget
