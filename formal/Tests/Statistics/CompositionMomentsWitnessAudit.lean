import Pollenomics.Statistics.CompositionMoments

open Pollenomics.CompositionMoments

example (draws : List WeightedVector) (scale : Int)
    (positive : 0 < scale)
    (valid : ∀ row ∈ draws, 0 ≤ row.weight ∧ 0 ≤ row.a ∧ 0 ≤ row.b ∧
      0 ≤ row.c ∧ 0 ≤ row.d ∧ 0 ≤ row.e)
    (aa : moment draws WeightedVector.a WeightedVector.a = 5 * scale)
    (bb : moment draws WeightedVector.b WeightedVector.b = 5 * scale)
    (cc : moment draws WeightedVector.c WeightedVector.c = 5 * scale)
    (dd : moment draws WeightedVector.d WeightedVector.d = 5 * scale)
    (ee : moment draws WeightedVector.e WeightedVector.e = 5 * scale)
    (ac : moment draws WeightedVector.a WeightedVector.c = 0) (ad : moment draws WeightedVector.a WeightedVector.d = 0)
    (bd : moment draws WeightedVector.b WeightedVector.d = 0) (be : moment draws WeightedVector.b WeightedVector.e = 0)
    (ce : moment draws WeightedVector.c WeightedVector.e = 0)
    (ab : moment draws WeightedVector.a WeightedVector.b = 3 * scale)
    (bc : moment draws WeightedVector.b WeightedVector.c = 3 * scale)
    (cd : moment draws WeightedVector.c WeightedVector.d = 3 * scale)
    (de : moment draws WeightedVector.d WeightedVector.e = 3 * scale)
    (ea : moment draws WeightedVector.e WeightedVector.a = 3 * scale) : False :=
  five_taxon_no_finite_witness draws scale positive valid aa bb cc dd ee ac ad bd be ce ab bc cd de ea

example : matrixPairing secondMomentNumerator hornMatrix = -5 := five_taxon_matrix_identities.2.2.2

#print axioms Pollenomics.CompositionMoments.five_taxon_no_finite_witness
