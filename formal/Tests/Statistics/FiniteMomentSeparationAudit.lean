import Pollenomics.Statistics.FiniteMomentSeparation

open Pollenomics.FiniteMomentSeparation

example (rows : List (Int × Int)) (target : Int)
    (valid : ∀ row ∈ rows, 0 ≤ row.1 ∧ 0 ≤ row.2)
    (matching : dualPairing rows = target) (negative : target < 0) : False :=
  negative_target_excludes_witness rows target valid matching negative

example (left right cross : Int)
    (matching : left * (1 * 0) + right * (0 * 1) = cross)
    (positive : 0 < cross) : False :=
  two_vertex_positive_cross_excluded left right cross matching positive

#print axioms Pollenomics.FiniteMomentSeparation.negative_target_excludes_witness
#print axioms Pollenomics.FiniteMomentSeparation.two_vertex_positive_cross_excluded
