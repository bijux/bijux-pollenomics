import Pollenomics.Statistics.PairwiseCovariance

open Pollenomics.PairwiseCovariance

example (a b d : Int) (ha : 0 ≤ a) (hb : 0 ≤ b) (h : a+b ≤ d) :
    ∀ r ∈ upperLaw a b d, 0 ≤ r.weight ∧ 0 ≤ r.x ∧ 0 ≤ r.y ∧ r.x+r.y ≤ a+b :=
  upper_admissible a b d ha hb h

#print axioms Pollenomics.PairwiseCovariance.upper_admissible
