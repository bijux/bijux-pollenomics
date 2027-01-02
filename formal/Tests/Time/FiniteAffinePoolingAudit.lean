import Pollenomics.Time.FiniteAffinePooling

open Pollenomics.FiniteAffinePooling

example : weightedAffine 3 2 [(1, 0), (1, 1)] =
    3 * weightedInput [(1, 0), (1, 1)] + 2 * weights [(1, 0), (1, 1)] := by
  exact weighted_affine 3 2 [(1, 0), (1, 1)]

#print axioms Pollenomics.FiniteAffinePooling.weighted_affine
