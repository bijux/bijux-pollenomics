import Pollenomics.Statistics.PairwiseCovariance

open Pollenomics.PairwiseCovariance

example (rows : List Draw) (d : Int)
    (valid : ∀ r ∈ rows, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ d)
    (zero : sumX rows+sumY rows = 0) :
    sumX rows = 0 ∧ sumY rows = 0 ∧ sumXY rows = 0 :=
  zero_mean_joint rows d valid zero

#print axioms Pollenomics.PairwiseCovariance.zero_mean_joint
